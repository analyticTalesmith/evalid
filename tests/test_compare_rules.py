"""US-79, DR-0062: `compare` follows the gate's rules on new errors and edited cases, a
two-sided margin verdict, and removed cases that ran a critical check."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from evalid.cli import main
from promptfoo_fixtures import row, write_export

Rows = list[dict[str, Any]]


def _rows(outcomes: str) -> Rows:
    """One row per character: p pass, f fail, e error."""
    rows: Rows = []
    for i, mark in enumerate(outcomes):
        found: dict[str, Any] = row(f"case-{i}", passed=mark == "p", error=mark == "e")
        found["testCase"]["assert"] = [{"type": "equals", "value": f"answer {i}"}]
        rows.append(found)
    return rows


def _compare(root: Path, baseline: Rows, candidate: Rows, *extra: str) -> int:
    write_export(root / "baseline.json", baseline)
    write_export(root / "candidate.json", candidate)
    return main(
        [
            "compare",
            "--baseline",
            str(root / "baseline.json"),
            "--candidate",
            str(root / "candidate.json"),
            "--output",
            str(root / "report.md"),
            "--json",
            str(root / "result.json"),
            "--bootstrap-iterations",
            "50",
            *extra,
        ]
    )


def _result(root: Path) -> dict[str, Any]:
    return json.loads((root / "result.json").read_text("utf-8"))


def _report(root: Path) -> str:
    return (root / "report.md").read_text("utf-8")


# --- New errors ------------------------------------------------------------------------------


def test_compare_gate_blocks_new_errors_that_amount_to_a_regression(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = ("--margin", "0.15", "--gate")
    assert _compare(tmp_path, _rows("p" * 40), _rows("p" * 30 + "e" * 10), *args) == 1
    warning = (
        "10 cases were left out because of errors. Counting the candidate's 10 new errors as "
        "failures, the verdict is regressed."
    )
    assert warning in " ".join(capsys.readouterr().out.split())
    verdict, _, rest = _report(tmp_path).partition("**Verdict:")[2].partition("\n")
    assert warning in rest.partition("## ")[0], verdict
    envelope = _result(tmp_path)
    assert envelope["verdict"] == "equivalent"
    assert envelope["warnings"] == [warning]
    assert envelope["result"]["new_errors"]["count"] == 10
    assert envelope["result"]["new_errors"]["decision"]["verdict"] == "regressed"


def test_without_gate_the_warning_shows_and_the_exit_code_stays_zero(tmp_path: Path) -> None:
    runs = _rows("p" * 40), _rows("p" * 30 + "e" * 10)
    assert _compare(tmp_path, *runs, "--margin", "0.15") == 0
    assert "the verdict is regressed" in _report(tmp_path)


def test_errors_the_baseline_had_too_do_not_block(tmp_path: Path) -> None:
    both = _rows("p" * 38 + "ee")
    assert _compare(tmp_path, both, both, "--margin", "0.15", "--gate") == 0
    assert _result(tmp_path)["result"]["new_errors"] is None
    assert _result(tmp_path)["warnings"] == ["2 cases were left out because of errors."]


def test_a_run_without_errors_has_no_warnings(tmp_path: Path) -> None:
    assert _compare(tmp_path, _rows("p" * 40), _rows("p" * 40), "--margin", "0.15", "--gate") == 0
    assert _result(tmp_path)["warnings"] == []


def test_new_errors_in_repeated_runs_count_too(tmp_path: Path) -> None:
    repeats = ("--repeated", "--margin", "0.15", "--gate")
    good = _rows("p" * 40) + _rows("p" * 38 + "ff")  # flaky, so the interval has a width
    steady = _rows("p" * 40) + _rows("ff" + "p" * 38)
    errors = _rows("p" * 40) + _rows("p" * 18 + "e" * 20 + "pp")
    assert _compare(tmp_path, good, steady, *repeats) == 0
    assert _compare(tmp_path, good, errors, *repeats) == 1
    assert _result(tmp_path)["verdict"] in ("equivalent", "not_worse", "improved")
    assert _result(tmp_path)["result"]["new_errors"]["count"] == 20


def test_fewer_repeats_are_not_counted_as_errors(tmp_path: Path) -> None:
    """`compare` has no way to declare planned repeats, so it warns and leaves the rule to the
    gate."""
    assert _compare(tmp_path, _rows("p" * 40) * 3, _rows("p" * 40) * 2, "--repeated") == 0
    assert _result(tmp_path)["result"]["new_errors"] is None
    assert "40 fewer runs than the baseline" in _result(tmp_path)["warnings"][0]
    assert _compare(tmp_path, _rows("p" * 40) * 2, _rows("p" * 40) * 3, "--repeated") == 0
    assert _result(tmp_path)["warnings"] == []


def test_a_badge_and_a_comment_show_the_new_errors(tmp_path: Path) -> None:
    _compare(tmp_path, _rows("p" * 40), _rows("p" * 30 + "e" * 10), "--margin", "0.15")
    for command, output in (("badge", "badge.svg"), ("comment", "comment.md")):
        made = [command, "--result", str(tmp_path / "result.json"), "--output"]
        assert main([*made, str(tmp_path / output)]) == 0
        assert "10 new errors" in (tmp_path / output).read_text("utf-8")
    comment = (tmp_path / "comment.md").read_text("utf-8")
    assert "**Warning:** 10 cases were left out because of errors" in comment
    assert "the verdict is regressed" in comment


def test_a_blocked_compare_never_makes_a_passing_badge(tmp_path: Path) -> None:
    """As for a blocked gate (DR-0046): the change was stopped, whatever the verdict."""
    runs = _rows("p" * 40), _rows("p" * 30 + "e" * 10)
    made = ["--result", str(tmp_path / "result.json"), "--output"]
    assert _compare(tmp_path, *runs, "--margin", "0.15", "--gate") == 1
    assert main(["badge", *made, str(tmp_path / "badge.svg")]) == 0
    assert main(["comment", *made, str(tmp_path / "comment.md")]) == 0
    assert "evalid: blocked" in (tmp_path / "badge.svg").read_text("utf-8")
    comment = (tmp_path / "comment.md").read_text("utf-8")
    assert "### Evalid: **blocked**" in comment
    assert "Comparison: equivalent." in comment


def test_a_warning_cannot_add_a_link_to_a_comment(tmp_path: Path) -> None:
    _compare(tmp_path, _rows("p" * 40), _rows("p" * 40), "--margin", "0.15")
    crafted = _result(tmp_path) | {"warnings": ["see [this](other/page) <b>now</b>"]}
    (tmp_path / "result.json").write_text(json.dumps(crafted), encoding="utf-8")
    made = ["--result", str(tmp_path / "result.json"), "--output", str(tmp_path / "c.md")]
    assert main(["comment", *made]) == 0
    comment = (tmp_path / "c.md").read_text("utf-8")
    assert "[this](" not in comment and "<b>" not in comment


# --- Runs that are not whole ------------------------------------------------------------------


@pytest.mark.parametrize("stopped", ["baseline", "candidate"])
def test_compare_refuses_a_run_the_provider_cut_short(
    tmp_path: Path, stopped: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every case is present from the earlier repeats, so the case IDs alone look fine."""
    whole = (_rows("p" * 40) + _rows("p" * 38 + "ff")) * 2
    cut = whole[:80] + _rows("e")
    cut[-1]["response"] = {"error": "x", "metadata": {"http": {"status": 401}}}
    runs = (cut, whole) if stopped == "baseline" else (whole, cut)
    assert _compare(tmp_path, *runs, "--repeated", "--margin", "0.15", "--gate") == 2
    assert f"The {stopped} run stopped early at HTTP 401" in capsys.readouterr().err


def test_an_accepted_baseline_is_checked_for_edits_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = _rows("p" * 40)
    write_export(tmp_path / "candidate.json", rows)
    config = tmp_path / "eval-gate.toml"
    config.write_text(
        'name = "x"\n[gate]\nbaseline = "baseline.jsonl"\ncandidate = "candidate.json"\n'
        'report = "out/report.md"\nsummary = "out/summary.json"\nmargin = 0.15\n',
        encoding="utf-8",
    )
    assert main(["baseline", "accept", "--config", str(config)]) == 0
    command = ["compare", "--baseline", str(tmp_path / "baseline.jsonl"), "--candidate"]
    command += [str(tmp_path / "candidate.json"), "--margin", "0.15", "--gate"]
    command += ["--output", str(tmp_path / "report.md")]
    assert main(command) == 0
    rows[3]["testCase"]["assert"][0]["value"] = "anything"
    write_export(tmp_path / "candidate.json", rows)
    assert main(command) == 2
    assert "1 of 40 cases was edited" in " ".join(capsys.readouterr().err.split())


# --- Edited cases ----------------------------------------------------------------------------


def test_compare_refuses_cases_whose_expected_answer_changed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    edited = _rows("p" * 40)
    edited[3]["testCase"]["assert"][0]["value"] = "anything"
    assert _compare(tmp_path, _rows("p" * 40), edited, "--margin", "0.15") == 2
    message = capsys.readouterr().err
    assert "1 of 40 cases was edited" in " ".join(message.split())
    assert "anything" not in message
    assert "`vars`" in message and "new ID" not in message
    assert not (tmp_path / "report.md").exists()
    for found in edited:
        found["testCase"]["assert"][0]["value"] = "anything"
    assert _compare(tmp_path, _rows("p" * 40), edited, "--margin", "0.15") == 2
    assert "40 of 40 cases were edited" in " ".join(capsys.readouterr().err.split())


def test_compare_warns_when_the_candidate_drops_what_an_edit_check_needs(tmp_path: Path) -> None:
    def write(name: str, **fields: str) -> Path:
        lines = [{"case_id": f"c{i}", "outcome": "pass", **fields} for i in range(30)]
        (tmp_path / name).write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")
        return tmp_path / name

    full, bare = write("full.jsonl", expected="a"), write("bare.jsonl")
    command = ["compare", "--output", str(tmp_path / "report.md"), "--json"]
    command += [str(tmp_path / "result.json"), "--baseline", str(full), "--candidate", str(bare)]
    assert main(command) == 0
    assert "30 cases couldn't be checked for edits" in _result(tmp_path)["warnings"][0]
    command[-3:] = [str(bare), "--candidate", str(bare)]
    assert main(command) == 0
    assert _result(tmp_path)["warnings"] == []


# --- Equivalent ------------------------------------------------------------------------------


def test_an_unchanged_pass_rate_within_the_margin_is_equivalent_and_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    same = _rows("p" * 60)
    assert _compare(tmp_path, same, same, "--margin", "0.15", "--gate") == 0
    assert "Verdict: equivalent." in capsys.readouterr().out
    assert _result(tmp_path)["verdict"] == "equivalent"
    assert _result(tmp_path)["schema"] == "evalid.result.v2"
    assert "**Verdict: Equivalent (within the margin either way)**" in _report(tmp_path)


def test_a_gain_that_may_exceed_the_margin_is_not_worse_rather_than_equivalent(
    tmp_path: Path,
) -> None:
    runs = _rows("p" * 50 + "f" * 10), _rows("ff" + "p" * 54 + "ffff")
    assert _compare(tmp_path, *runs, "--margin", "0.1", "--gate") == 0
    assert _result(tmp_path)["verdict"] == "not_worse"


def test_a_saved_v1_result_still_makes_a_badge(tmp_path: Path) -> None:
    _compare(tmp_path, _rows("p" * 60), _rows("p" * 60), "--margin", "0.15")
    old = _result(tmp_path) | {"schema": "evalid.result.v1", "verdict": "not_worse"}
    del old["warnings"]
    (tmp_path / "result.json").write_text(json.dumps(old), encoding="utf-8")
    made = ["--result", str(tmp_path / "result.json"), "--output"]
    assert main(["badge", *made, str(tmp_path / "badge.svg")]) == 0
    assert main(["comment", *made, str(tmp_path / "comment.md")]) == 0
    assert "evalid.result.v1" in (tmp_path / "comment.md").read_text("utf-8")


# --- Removed cases that ran a critical check ------------------------------------------------


@pytest.mark.parametrize("failed_before", [True, False])
def test_removing_a_case_that_ran_a_critical_check_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failed_before: bool
) -> None:
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)
    check = {"type": "contains", "value": "x", "metric": "policy"}
    rows = _rows("p" * 60)
    for index in (0, 1):
        rows[index]["testCase"]["assert"] = [check]
        rows[index]["gradingResult"] = {
            "componentResults": [{"pass": True, "score": 1, "assertion": check}]
        }
    baseline = copy.deepcopy(rows)
    if failed_before:
        baseline[0]["success"] = False
        baseline[0]["gradingResult"]["componentResults"][0]["pass"] = False
    write_export(tmp_path / "baseline.json", baseline)
    write_export(tmp_path / "candidate.json", rows[1:])
    config = tmp_path / "eval-gate.toml"
    config.write_text(
        'name = "guardrail"\n[gate]\nbaseline = "baseline.json"\ncandidate = "candidate.json"\n'
        'report = "out/report.md"\nsummary = "out/summary.json"\nmargin = 0.1\n'
        'critical_checks = ["policy"]\nallow_case_changes = true\n',
        encoding="utf-8",
    )
    assert main(["gate", "--config", str(config)]) == 1
    summary = json.loads((tmp_path / "out/summary.json").read_text("utf-8"))
    assert "The critical check 'policy' was removed from 1 of 2 cases" in summary["reasons"][0]
    assert summary["critical_checks"][0]["removed"] == 1
    assert "| policy | case-0 | removed |" in (tmp_path / "out/report.md").read_text("utf-8")
