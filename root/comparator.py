from pathlib import Path

import yaml


def load_yaml_files(path1, path2):
    """Load and validate the two KDE YAML files."""
    documents = []

    for filename in (path1, path2):
        path = Path(filename)

        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")

        if path.suffix.lower() not in {".yaml", ".yml"}:
            raise ValueError(f"Expected a YAML file: {path}")

        try:
            with path.open(encoding="utf-8") as file:
                data = yaml.safe_load(file)
        except yaml.YAMLError as exc:
            raise ValueError(f"Invalid YAML: {path}") from exc

        if not isinstance(data, dict):
            raise ValueError(f"Expected a KDE dictionary: {path}")

        for key, element in data.items():
            if not isinstance(element, dict):
                raise ValueError(f"Invalid element {key} in {path}")

            name = element.get("name")
            requirements = element.get("requirements")

            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"Invalid name for {key} in {path}")

            if not isinstance(requirements, list):
                raise ValueError(f"Requirements must be a list: {key}")

            if any(
                not isinstance(req, str) or not req.strip()
                for req in requirements
            ):
                raise ValueError(f"Invalid requirement for {key} in {path}")

        documents.append(data)

    return documents[0], documents[1]


def compare_element_names(
    kdes1, kdes2, out_path="outputs/name-differences.txt"
):
    """Write names that appear in only one of the documents."""
    names1 = {element["name"] for element in kdes1.values()}
    names2 = {element["name"] for element in kdes2.values()}
    differences = sorted(names1.symmetric_difference(names2))

    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    content = (
        "\n".join(differences)
        if differences
        else "NO DIFFERENCES IN REGARDS TO ELEMENT NAMES"
    )
    output.write_text(content + "\n", encoding="utf-8")
    return output


def compare_element_requirements(
    kdes1, kdes2, out_path="outputs/requirement-differences.txt"
):
    """Write (name, requirement) pairs present in only one document."""
    pairs1 = {
        (element["name"], requirement)
        for element in kdes1.values()
        for requirement in element["requirements"]
    }
    pairs2 = {
        (element["name"], requirement)
        for element in kdes2.values()
        for requirement in element["requirements"]
    }
    differences = sorted(pairs1.symmetric_difference(pairs2))

    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    content = (
        "\n".join(repr(pair) for pair in differences)
        if differences
        else "NO DIFFERENCES IN REGARDS TO ELEMENT REQUIREMENTS"
    )
    output.write_text(content + "\n", encoding="utf-8")
    return output