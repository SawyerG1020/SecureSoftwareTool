import argparse
import os
import shutil
import sys
from pathlib import Path

from root.comparator import (
    compare_element_names,
    compare_element_requirements,
    load_yaml_files,
)
from root.executor import (
    execute_hadolint,
    generate_csv,
    load_difference_files,
    map_hadolint_rules,
)
from root.extractor import load_documents, run_task1


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Detect changes between two CIS Docker benchmark PDFs "
        "and run Hadolint accordingly."
    )
    parser.add_argument("pdf1", help="First requirements document (PDF)")
    parser.add_argument("pdf2", help="Second requirements document (PDF)")
    parser.add_argument(
        "--zip", default="data/dockerfiles.zip",
        help="Dockerfile dataset to scan (default: data/dockerfiles.zip)",
    )
    parser.add_argument(
        "--out", default=None,
        help="Output directory (default: outputs/<pdf1>_vs_<pdf2>)",
    )
    parser.add_argument(
        "--hadolint", default=os.environ.get("HADOLINT", "hadolint"),
        help="Path to the hadolint executable (default: hadolint on PATH)",
    )
    parser.add_argument(
        "--max-chunks", type=int, default=None,
        help="Only send the first N recommendations to the LLM (quick runs)",
    )
    parser.add_argument(
        "--max-files", type=int, default=None,
        help="Only scan the first N Dockerfiles (quick runs)",
    )
    parser.add_argument(
        "--skip-scan", action="store_true",
        help="Stop after mapping rules (do not run Hadolint)",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    # Fail fast on bad inputs before spending minutes on the LLM.
    load_documents(args.pdf1, args.pdf2)
    if not args.skip_scan:
        if not Path(args.zip).is_file():
            sys.exit(f"ERROR: Dockerfile dataset not found: {args.zip}")
        if shutil.which(args.hadolint) is None:
            sys.exit(
                f"ERROR: hadolint not found ({args.hadolint}). Install it from "
                "https://github.com/hadolint/hadolint and add it to PATH, "
                "or pass --hadolint <path>."
            )

    out = Path(args.out or Path("outputs") / f"{Path(args.pdf1).stem}_vs_{Path(args.pdf2).stem}")
    out.mkdir(parents=True, exist_ok=True)
    print(f"Writing outputs to {out}", flush=True)

    # Task 1: Extractor
    print("\n=== Task 1: Extractor ===", flush=True)
    yaml1, yaml2 = run_task1(args.pdf1, args.pdf2, max_chunks=args.max_chunks, out_dir=str(out))
    print(f"KDEs: {yaml1}, {yaml2}")

    # Task 2: Comparator
    print("\n=== Task 2: Comparator ===", flush=True)
    kdes1, kdes2 = load_yaml_files(yaml1, yaml2)
    names_txt = compare_element_names(kdes1, kdes2, out / "name-differences.txt")
    reqs_txt = compare_element_requirements(kdes1, kdes2, out / "requirement-differences.txt")
    print(f"Differences: {names_txt}, {reqs_txt}")

    # Task 3: Executor
    print("\n=== Task 3: Executor ===", flush=True)
    names, requirements = load_difference_files(names_txt, reqs_txt)
    rules_txt = map_hadolint_rules(names, requirements, out / "mapped-rules.txt")
    print(f"Mapped rules: {rules_txt.read_text(encoding='utf-8').strip()}")

    if args.skip_scan:
        print("Skipping Hadolint scan (--skip-scan).")
        return 0

    df = execute_hadolint(
        rules_txt,
        zip_path=args.zip,
        max_files=args.max_files,
        hadolint=args.hadolint,
        error_log=out / "scan-errors.txt",
    )
    csv_path = generate_csv(df, out / "scan-results.csv")
    print(f"Scan results: {csv_path} ({len(df):,} findings)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
