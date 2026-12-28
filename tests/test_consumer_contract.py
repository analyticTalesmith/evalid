"""US-22: synthetic consumers reuse the gate contract with only configuration and cases."""

import json
import shutil
import socket
from pathlib import Path

import pytest

from evalid.cli import main

EXAMPLES = Path(__file__).parents[1] / "examples" / "consumers"


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _copy(name: str, tmp_path: Path) -> Path:
    destination = tmp_path / name
    shutil.copytree(EXAMPLES / name, destination, ignore=shutil.ignore_patterns("out"))
    return destination


@pytest.mark.parametrize(
    ("name", "verdict", "exit_code"),
    [("recipe-checks", "improved", 0), ("support-triage", "regressed", 1)],
)
def test_example_consumers_gate_as_documented(
    tmp_path: Path, name: str, verdict: str, exit_code: int
) -> None:
    consumer = _copy(name, tmp_path)

    assert main(["gate", "--config", str(consumer / "eval-gate.toml")]) == exit_code
    summary = json.loads((consumer / "out" / "gate-summary.json").read_text(encoding="utf-8"))
    assert summary["verdict"] == verdict


def test_consumers_hold_only_configuration_and_cases() -> None:
    for consumer in EXAMPLES.iterdir():
        if not consumer.is_dir():
            continue
        files = {
            path.relative_to(consumer).as_posix()
            for path in consumer.rglob("*")
            if path.is_file() and "out" not in path.relative_to(consumer).parts
        }
        assert not [path for path in files if path.endswith(".py")], consumer.name
        assert "eval-gate.toml" in files


def test_export_missing_case_ids_is_rejected_without_a_partial_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    consumer = _copy("recipe-checks", tmp_path)
    candidate = consumer / "evals" / "candidate.json"
    export = json.loads(candidate.read_text(encoding="utf-8"))
    del export["results"]["results"][3]["testCase"]["metadata"]["case_id"]
    candidate.write_text(json.dumps(export), encoding="utf-8")

    assert main(["gate", "--config", str(consumer / "eval-gate.toml")]) == 2
    assert "case_id" in capsys.readouterr().err
    assert not (consumer / "out").exists()


def test_gate_contacts_no_network_service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("the local gate attempted a network connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    consumer = _copy("support-triage", tmp_path)

    assert main(["gate", "--config", str(consumer / "eval-gate.toml")]) == 1
