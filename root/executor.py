import ast
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

def load_difference_files(path1, path2):
    """Load and validate the two difference files from Task 2."""
    documents = []

    for filename in (path1, path2):
        path = Path(filename)

        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        if path.suffix.lower() != ".txt":
            raise ValueError(f"Expected a TXT file: {path}")

        content = path.read_text(encoding="utf-8").strip()

        if not content:
            raise ValueError(f"Empty difference file: {path}")

        documents.append(content)

    # Process element name differences.
    if documents[0] == "NO DIFFERENCES IN REGARDS TO ELEMENT NAMES":
        names = []
    else:
        names = documents[0].splitlines()

    # Process element requirement differences.
    requirements = []

    if documents[1] != "NO DIFFERENCES IN REGARDS TO ELEMENT REQUIREMENTS":
        for line in documents[1].splitlines():
            try:
                pair = ast.literal_eval(line)
            except (ValueError, SyntaxError) as exc:
                raise ValueError(f"Invalid requirement: {line}") from exc

            if (
                not isinstance(pair, tuple)
                or len(pair) != 2
                or not all(isinstance(item, str) for item in pair)
            ):
                raise ValueError(f"Invalid requirement tuple: {line}")

            requirements.append(pair)

    return names, requirements


# Map CIS requirement topics to relevant Hadolint rules.
CIS_RULE_MAP = {
    "a user for the container has been created": ["DL3002"],
    "container user": ["DL3002"],
    "non-root container user": ["DL3002"],
    "unnecessary packages": ["DL3015"],
    "copy instead of add": ["DL3020"],
    "update instructions are not used alone": ["DL3009"],
    "sshd is not run within containers": ["DL3001"],
}


def map_hadolint_rules(
    names, requirements, out_path="outputs/mapped-rules.txt"
):
    """Map changed CIS requirements to relevant Hadolint rules."""
    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    if not names and not requirements:
        content = "NO DIFFERENCES FOUND"

    else:
        matched_rules = set()

        # Collect changed element names and requirement titles.
        differences = list(names)

        for name, requirement in requirements:
            differences.append(requirement)

        # Match each difference against known CIS topics.
        for difference in differences:
            difference = difference.lower()

            for phrase, rules in CIS_RULE_MAP.items():
                if phrase in difference:
                    matched_rules.update(rules)

        if matched_rules:
            content = "\n".join(sorted(matched_rules))
        else:
            content = "NO MAPPING FOUND"

    output.write_text(content + "\n", encoding="utf-8")

    return output



def execute_hadolint(
    rules_path,
    zip_path="data/dockerfiles.zip",
    batch_size=1000,
    max_files=None,
    hadolint="hadolint",
    error_log="outputs/scan-errors.txt",
):
    """Execute Hadolint on Dockerfiles in batches."""
    rules_file = Path(rules_path)
    archive_path = Path(zip_path)

    if not rules_file.is_file():
        raise FileNotFoundError(f"File not found: {rules_file}")

    if not archive_path.is_file():
        raise FileNotFoundError(f"File not found: {archive_path}")

    if not zipfile.is_zipfile(archive_path):
        raise ValueError(f"Invalid ZIP file: {archive_path}")

    content = rules_file.read_text(encoding="utf-8").strip()

    if not content:
        raise ValueError("Mapped rules file is empty")

    if batch_size <= 0:
        raise ValueError("Batch size must be positive")

    if content in ("NO DIFFERENCES FOUND", "NO MAPPING FOUND"):
        selected_rules = None
    else:
        selected_rules = set(content.splitlines())

    results = []

    with zipfile.ZipFile(archive_path, "r") as archive:

        # Ignore macOS metadata and directory entries.
        dockerfiles = [
            entry for entry in archive.infolist()
            if not entry.is_dir()
            and "__MACOSX" not in entry.filename.split("/")
            and not Path(entry.filename).name.startswith("._")
            and "dockerfile" in Path(entry.filename).name.lower()
        ]

        if not dockerfiles:
            raise ValueError("No Dockerfiles found in ZIP")

        if max_files is not None:
            dockerfiles = dockerfiles[:max_files]

        total = len(dockerfiles)

        print(f"Scanning {total:,} Dockerfiles...", flush=True)

        for start in range(0, total, batch_size):
            batch = dockerfiles[start:start + batch_size]

            with tempfile.TemporaryDirectory() as temp_dir:
                paths = []
                path_map = {}

                # Extract only the current batch.
                for i, entry in enumerate(batch):
                    destination = Path(temp_dir) / f"{i}.Dockerfile"
                    destination.write_bytes(archive.read(entry))

                    paths.append(destination.name)
                    path_map[destination.name] = entry.filename

                command = [
                    hadolint,
                    "--format", "json",
                    "--no-fail",
                    "--disable-ignore-pragma"
                ]

                if selected_rules is not None:
                    known_rules = {"DL1001", "DL1000"}

                    known_rules.update(
                        f"DL{i}" for i in range(3000, 3070)
                    )

                    for rule in sorted(known_rules - selected_rules):
                        command.extend(["--ignore", rule])

                command.extend(paths)

                def scan_batch(batch_paths):
                    try:
                        process = subprocess.run(
                            command[:-len(paths)] + batch_paths,
                            cwd=temp_dir,
                            capture_output=True,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                            check=False
                        )
                    except FileNotFoundError as exc:
                        raise RuntimeError(
                            f"Hadolint executable not found: {hadolint}. "
                            "Install it from https://github.com/hadolint/hadolint "
                            "and add it to PATH (or pass --hadolint)."
                        ) from exc

                    if process.returncode == 0:
                        return json.loads(process.stdout)

                    # Divide failed batches into smaller groups.
                    if len(batch_paths) > 1:
                        midpoint = len(batch_paths) // 2

                        return (
                        scan_batch(batch_paths[:midpoint])
                        + scan_batch(batch_paths[midpoint:])
                        )

                    # Record individual Dockerfiles that crash Hadolint.
                    failed_file = path_map[batch_paths[0]]

                    print(f"Hadolint failed on: {failed_file}", flush=True)

                    log_path = Path(error_log)
                    log_path.parent.mkdir(parents=True, exist_ok=True)

                    with log_path.open("a", encoding="utf-8") as log:
                        log.write(f"File: {failed_file}\n")
                        log.write(f"Exit code: {process.returncode}\n")
                        log.write(process.stderr + "\n")

                    return []


                findings = scan_batch(paths)

                for finding in findings:
                    rule = finding["code"]

                    if selected_rules is None or rule in selected_rules:
                        filename = Path(finding["file"]).name

                        results.append({
                            "FilePath": path_map[filename],
                            "DefaultSeverity": finding["level"],
                            "RULEID": rule,
                        })

            completed = min(start + batch_size, total)

            print(
                f"Scanned {completed:,}/{total:,} Dockerfiles",
                flush=True
            )

    return pd.DataFrame(
        results,
        columns=["FilePath", "DefaultSeverity", "RULEID"]
    )



def generate_csv(df, out_path="outputs/scan-results.csv"):
    """Aggregate Hadolint findings and export them to a CSV file."""
    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    columns = ["FilePath", "DefaultSeverity", "RULEID"]

    if not all(column in df.columns for column in columns):
        raise ValueError("DataFrame is missing required columns")

    summary = (
        df.groupby(columns)
        .size()
        .reset_index(name="COUNT")
    )

    summary.to_csv(output, index=False)

    return output