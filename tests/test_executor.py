import json
import subprocess
import zipfile

import pandas as pd
import pytest

from root.executor import (
    load_difference_files,
    map_hadolint_rules,
    execute_hadolint,
    generate_csv,
)


def test_load_difference_files(tmp_path):
    names = tmp_path / "names.txt"
    requirements = tmp_path / "requirements.txt"

    names.write_text("Dockerfile\n", encoding="utf-8")
    requirements.write_text(
        "('Dockerfile', 'Ensure update instructions are not "
        "used alone in Dockerfiles')\n",
        encoding="utf-8"
    )

    n, r = load_difference_files(names, requirements)

    assert n == ["Dockerfile"]
    assert len(r) == 1
    assert r[0][0] == "Dockerfile"

    with pytest.raises(FileNotFoundError):
        load_difference_files(tmp_path / "missing.txt", requirements)


def test_map_hadolint_rules(tmp_path):
    output = tmp_path / "rules.txt"

    # Differences with a matching rule.
    result = map_hadolint_rules(
        ["Dockerfile"],
        [
            (
                "Dockerfile",
                "Ensure update instructions are not used alone in Dockerfiles"
            )
        ],
        output
    )

    assert result.read_text().strip() == "DL3009"

    # No differences.
    map_hadolint_rules([], [], output)

    assert output.read_text().strip() == "NO DIFFERENCES FOUND"

    # Differences without a matching rule.
    map_hadolint_rules(
        ["Docker Swarm"],
        [("Docker Swarm", "Ensure overlay networks are encrypted")],
        output
    )

    assert output.read_text().strip() == "NO MAPPING FOUND"


def test_execute_hadolint(tmp_path, monkeypatch):
    rules = tmp_path / "rules.txt"
    rules.write_text("DL3009\n", encoding="utf-8")

    archive = tmp_path / "dockerfiles.zip"

    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(
            "dockerfiles/test.Dockerfile",
            "FROM ubuntu:latest\nRUN apt-get update"
        )

    # Simulate Hadolint JSON output.
    findings = [
        {
            "file": "0.Dockerfile",
            "level": "info",
            "code": "DL3009"
        },
        {
            "file": "0.Dockerfile",
            "level": "warning",
            "code": "DL3007"
        }
    ]

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(
            args=args,
            returncode=0,
            stdout=json.dumps(findings),
            stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    df = execute_hadolint(rules, archive)

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 1
    assert df.iloc[0]["RULEID"] == "DL3009"
    assert df.iloc[0]["DefaultSeverity"] == "info"
    assert df.iloc[0]["FilePath"] == "dockerfiles/test.Dockerfile"

    # Verify both fallback cases scan all rules.
    for message in ("NO DIFFERENCES FOUND", "NO MAPPING FOUND"):
        rules.write_text(message, encoding="utf-8")
        df = execute_hadolint(rules, archive)
        assert len(df) == 2


def test_generate_csv(tmp_path):
    df = pd.DataFrame([
        {
            "FilePath": "test.Dockerfile",
            "DefaultSeverity": "info",
            "RULEID": "DL3009"
        },
        {
            "FilePath": "test.Dockerfile",
            "DefaultSeverity": "info",
            "RULEID": "DL3009"
        }
    ])

    output = tmp_path / "results.csv"

    result = generate_csv(df, output)
    saved = pd.read_csv(result)

    assert list(saved.columns) == [
        "FilePath",
        "DefaultSeverity",
        "RULEID",
        "COUNT"
    ]

    assert len(saved) == 1
    assert saved.iloc[0]["COUNT"] == 2