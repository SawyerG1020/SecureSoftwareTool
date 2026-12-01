import ast

import pytest
import yaml

from root.comparator import (
    load_yaml_files,
    compare_element_names,
    compare_element_requirements,
)


def test_load_yaml_files(tmp_path):
    data = {
        "element1": {
            "name": "Docker daemon",
            "requirements": ["Ensure TLS authentication is configured"],
        }
    }
    first = tmp_path / "first.yaml"
    second = tmp_path / "second.yaml"

    for path in (first, second):
        path.write_text(yaml.safe_dump(data), encoding="utf-8")

    assert load_yaml_files(first, second) == (data, data)

    with pytest.raises(FileNotFoundError):
        load_yaml_files(tmp_path / "missing.yaml", second)

    invalid_inputs = [
        ("wrong.txt", yaml.safe_dump(data)),
        ("broken.yaml", "element1: ["),
        ("empty.yaml", ""),
        ("list.yaml", "- item"),
        ("element.yaml", "element1: invalid"),
        ("name.yaml", "element1: {name: '', requirements: []}"),
        (
            "requirements.yaml",
            "element1: {name: Docker, requirements: invalid}",
        ),
        (
            "requirement.yaml",
            "element1: {name: Docker, requirements: [42]}",
        ),
    ]

    for filename, content in invalid_inputs:
        invalid = tmp_path / filename
        invalid.write_text(content, encoding="utf-8")

        with pytest.raises(ValueError):
            load_yaml_files(invalid, second)

        with pytest.raises(ValueError):
            load_yaml_files(first, invalid)


def test_compare_element_names(tmp_path):
    first = {
        "element1": {"name": "Docker daemon", "requirements": []},
        "element2": {"name": "Container images", "requirements": []},
    }
    second = {
        "element9": {"name": "Docker daemon", "requirements": []},
        "element3": {"name": "Dockerfile", "requirements": []},
    }
    destination = tmp_path / "results" / "names.txt"

    result = compare_element_names(first, second, destination)

    assert result == destination
    assert result.read_text(encoding="utf-8").splitlines() == [
        "Container images",
        "Dockerfile",
    ]

    # Different element numbers do not change the actual names.
    same_names = {
        "element8": first["element1"],
        "element7": first["element2"],
    }
    compare_element_names(first, same_names, destination)

    assert destination.read_text(encoding="utf-8").strip() == (
        "NO DIFFERENCES IN REGARDS TO ELEMENT NAMES"
    )


def test_compare_element_requirements(tmp_path):
    name = "Dockerfile, application's image"
    first = {
        "element1": {
            "name": name,
            "requirements": ["Ensure A", "Ensure B", "Ensure B"],
        }
    }
    second = {
        "element9": {
            "name": name,
            "requirements": ["Ensure A", "Ensure C"],
        }
    }
    destination = tmp_path / "results" / "requirements.txt"

    result = compare_element_requirements(first, second, destination)

    assert result == destination
    lines = destination.read_text(encoding="utf-8").splitlines()
    assert [ast.literal_eval(line) for line in lines] == [
        (name, "Ensure B"),
        (name, "Ensure C"),
    ]

    # Order, duplicate requirements, and element numbers do not matter.
    same_requirements = {
        "element5": {
            "name": name,
            "requirements": ["Ensure B", "Ensure A"],
        }
    }
    compare_element_requirements(first, same_requirements, destination)

    assert destination.read_text(encoding="utf-8").strip() == (
        "NO DIFFERENCES IN REGARDS TO ELEMENT REQUIREMENTS"
    )