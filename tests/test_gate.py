"""The gate command: a consumer's committed config decides ship or block (DR-0007, US-22)."""

import io
import json
import sys
from pathlib import Path

import pytest

from evalid.adapters.gate_outputs import GitHubActionsPublisher
from evalid.cli import main
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, outcome_rows, row, write_export

BASELINE = [True] * 32 + [False] * 8
SAFE = [True] * 40
BROKEN = [True] * 18 + [False] * 22


def _consumer(
    root: Path,
    candidate: list[bool],
    *,
    settings: str = "margin = 0.05\nbootstrap_iterations = 200\n",
    name: str = "synthetic-consumer",
    report: str = "out/gate-report.md",
    summary: str = "out/gate-summary.json",
) -> Path:
    (root / "evals").mkdir(parents=True, exist_ok=True)
    write_export(root / "evals" / "baseline.json", outcome_rows(BASELINE))
    write_export(root / "evals" / "candidate.json", outcome_rows(candidate))
    config = root / "eval-gate.toml"
    config.write_text(
        f"name = {_toml(name)}\n\n[gate]\n"
        'baseline = "evals/baseline.json"\n'
        'candidate = "evals/candidate.json"\n'
        f"report = {_toml(report)}\n"
        f"summary = {_toml(summary)}\n" + settings,
        encoding="utf-8",
    )
    return config


def _toml(value: str) -> str:
    return json.dumps(value)  # a JSON string literal is a valid TOML basic string


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def test_safe_candidate_passes_and_writes_report_and_summary(tmp_path: Path) -> None:
    config = _consumer(tmp_path, SAFE)

    exit_code = main(["gate", "--config", str(config)])

    assert exit_code == 0
    summary = json.loads((tmp_path / "out" / "gate-summary.json").read_text(encoding="utf-8"))
    assert summary["consumer"] == "synthetic-consumer"
    assert summary["verdict"] == "improved"
    assert summary["passed"] is True
    assert summary["settings"]["margin"] == 0.05
    assert summary["paired_cases"] == 40
    report = (tmp_path / "out" / "gate-report.md").read_text(encoding="utf-8")
    assert "## Gate settings" in report
    assert "synthetic-consumer" in report
    assert "## Decision" in report


def test_regressed_candidate_is_blocked_with_exit_code_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _consumer(tmp_path, BROKEN)

    exit_code = main(["gate", "--config", str(config)])

    assert exit_code == 1
    summary = json.loads((tmp_path / "out" / "gate-summary.json").read_text(encoding="utf-8"))
    assert summary["verdict"] == "regressed"
    assert summary["passed"] is False
    assert "blocked" in capsys.readouterr().err.lower()


def test_paths_resolve_relative_to_the_config_not_the_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _consumer(tmp_path / "consumer", SAFE)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    assert main(["gate", "--config", str(config)]) == 0
    assert (tmp_path / "consumer" / "out" / "gate-report.md").exists()


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ("bootstrap_iterations = 200\n", "margin"),
        ("margin = 0.05\nmargni = 0.1\n", "unknown"),
        ("margin = 5\n", "margin"),
        ('margin = "0.05"\n', "margin"),
        ('margin = 0.05\nrepeated = "yes"\n', "repeated"),
    ],
)
def test_invalid_config_exits_two_with_an_actionable_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], settings: str, message: str
) -> None:
    config = _consumer(tmp_path, SAFE, settings=settings)

    exit_code = main(["gate", "--config", str(config)])

    assert exit_code == 2
    assert message in capsys.readouterr().err.lower()
    assert not (tmp_path / "out").exists()


def test_missing_results_fail_without_writing_a_partial_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _consumer(tmp_path, SAFE)
    (tmp_path / "evals" / "candidate.json").unlink()

    exit_code = main(["gate", "--config", str(config)])

    assert exit_code == 2
    assert "candidate" in capsys.readouterr().err.lower()
    assert not (tmp_path / "out").exists()


def test_malformed_results_fail_without_writing_a_partial_report(tmp_path: Path) -> None:
    config = _consumer(tmp_path, SAFE)
    (tmp_path / "evals" / "candidate.json").write_text("{not json", encoding="utf-8")

    assert main(["gate", "--config", str(config)]) == 2
    assert not (tmp_path / "out").exists()


def test_missing_config_exits_two(tmp_path: Path) -> None:
    assert main(["gate", "--config", str(tmp_path / "absent.toml")]) == 2


def test_github_outputs_and_step_summary_are_written_when_running_in_actions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _consumer(tmp_path, BROKEN)
    output_file = tmp_path / "github-output.txt"
    summary_file = tmp_path / "step-summary.md"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output_file))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_file))

    main(["gate", "--config", str(config)])

    outputs = output_file.read_text(encoding="utf-8").splitlines()
    assert "verdict=regressed" in outputs
    assert "passed=false" in outputs
    assert f"report={(tmp_path / 'out' / 'gate-report.md').resolve().as_posix()}" in outputs
    step_summary = summary_file.read_text(encoding="utf-8")
    assert "## Decision" in step_summary
    assert "## What changed" not in step_summary  # case IDs stay in the uploaded report
    assert "case-" not in step_summary


def test_gate_outputs_carry_no_private_case_content(tmp_path: Path) -> None:
    config = _consumer(tmp_path, BROKEN)

    main(["gate", "--config", str(config)])

    for produced in (tmp_path / "out").iterdir():
        text = produced.read_text(encoding="utf-8")
        assert PRIVATE_PROMPT not in text
        assert PRIVATE_RESPONSE not in text


def test_repeated_flag_from_the_config_is_declined_without_repeats(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _consumer(tmp_path, SAFE, settings="margin = 0.05\nrepeated = true\n")

    assert main(["gate", "--config", str(config)]) == 2
    assert "no case ran more than once" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_repeated_design_from_the_config_analyses_repeats(tmp_path: Path) -> None:
    config = _consumer(
        tmp_path, SAFE, settings="margin = 0.05\nrepeated = true\nbootstrap_iterations = 200\n"
    )
    cases = range(22)
    baseline = [row(f"case-{case:02d}", passed=case % 5 != 0) for case in cases for _ in "ab"]
    candidate = [row(f"case-{case:02d}", passed=True) for case in cases for _ in "ab"]
    write_export(tmp_path / "evals" / "baseline.json", baseline)
    write_export(tmp_path / "evals" / "candidate.json", candidate)

    assert main(["gate", "--config", str(config)]) == 0
    summary = json.loads((tmp_path / "out" / "gate-summary.json").read_text(encoding="utf-8"))
    assert "paired t interval" in summary["difference"]["method"]


@pytest.mark.parametrize(
    ("report", "summary", "message"),
    [
        # Outputs must also be .md and .json files (DR-0038), which refuses some collisions
        # before the overlap check reaches them.
        ("evals/baseline.json", "out/gate-summary.json", "must be a .md file"),
        ("out/gate-report.md", "evals/candidate.json", "overlap"),
        ("eval-gate.toml", "out/gate-summary.json", "must be a .md file"),
        ("out/same.md", "out/same.md", "must be a .json file"),
        ("out/same.json.md", "out/same.json.md/x.json", "overlap"),
        ("out/gate-report.md", "out", "must be a .json file"),
        ("evals/baseline.json/report.md", "out/gate-summary.json", "overlap"),
    ],
)
def test_outputs_that_collide_with_inputs_or_each_other_are_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], report: str, summary: str, message: str
) -> None:
    config = _consumer(tmp_path, SAFE, report=report, summary=summary)
    baseline_before = (tmp_path / "evals" / "baseline.json").read_bytes()

    assert main(["gate", "--config", str(config)]) == 2
    assert message in capsys.readouterr().err
    assert (tmp_path / "evals" / "baseline.json").read_bytes() == baseline_before
    assert not (tmp_path / "out").exists()


def test_a_failed_output_write_leaves_no_partial_outputs(tmp_path: Path) -> None:
    config = _consumer(tmp_path, SAFE, summary="blocker/gate-summary.json")
    (tmp_path / "blocker").write_text("a file where a folder is needed", encoding="utf-8")

    assert main(["gate", "--config", str(config)]) == 2
    assert not (tmp_path / "out").exists()


def test_a_failed_run_removes_outputs_left_by_an_earlier_run(tmp_path: Path) -> None:
    config = _consumer(tmp_path, SAFE)
    assert main(["gate", "--config", str(config)]) == 0
    (tmp_path / "evals" / "candidate.json").unlink()

    assert main(["gate", "--config", str(config)]) == 2
    assert not (tmp_path / "out" / "gate-report.md").exists()
    assert not (tmp_path / "out" / "gate-summary.json").exists()


@pytest.mark.parametrize(
    ("name", "report"),
    [("bad\nname", "out/gate-report.md"), ("ok", "out/r\npassed=true.md"), ("ok", "out/r\t.md")],
)
def test_control_characters_in_names_or_paths_are_rejected(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, report: str
) -> None:
    config = _consumer(tmp_path, SAFE, name=name, report=report)

    assert main(["gate", "--config", str(config)]) == 2
    assert "control character" in capsys.readouterr().err


def test_github_output_refuses_values_with_line_breaks(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="line break"):
        GitHubActionsPublisher._line("report", "a\npassed=true")  # pyright: ignore[reportPrivateUsage]


def test_non_ascii_names_do_not_change_the_exit_code_on_a_legacy_console(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = _consumer(tmp_path, BROKEN, name="recettes \u2713 caf\u00e9")
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", console)
    monkeypatch.setattr(sys, "stderr", console)

    assert main(["gate", "--config", str(config)]) == 1


def test_config_with_a_byte_order_mark_is_read(tmp_path: Path) -> None:
    config = _consumer(tmp_path, SAFE)
    config.write_bytes(b"\xef\xbb\xbf" + config.read_bytes())

    assert main(["gate", "--config", str(config)]) == 0
