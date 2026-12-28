"""US-73, DR-0055: what the gate blocks, what it warns about, and what it says."""

import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from evalid.adapters.gate_outputs import annotation
from evalid.adapters.share_outputs import VERDICT_COLORS
from evalid.cli import main
from evalid.domain.evaluation import CaseResult, EvaluationRun, ResultStatus
from evalid.domain.gate import count_gaps_as_failures
from promptfoo_fixtures import row, write_export
from workflow_yaml import mapping

Rows = list[dict[str, object]]


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


def _rows(outcomes: str, critical: str = "", tag: str = "allergy") -> Rows:
    """One row per character: p pass, f fail, e error. `critical` rows carry the tag."""
    plain = [
        row(f"case-{i}", passed=mark == "p", error=mark == "e") for i, mark in enumerate(outcomes)
    ]
    tagged = [
        row(f"critical-{i}", passed=mark == "p", error=mark == "e", tags=[tag])
        for i, mark in enumerate(critical)
    ]
    return plain + tagged


def _gate(
    root: Path, baseline: Rows, candidate: Rows, settings: str = "", name: str = "policy"
) -> int:
    write_export(root / "baseline.json", baseline)
    write_export(root / "candidate.json", candidate)
    (root / "eval-gate.toml").write_text(
        f'name = "{name}"\n[gate]\nbaseline = "baseline.json"\ncandidate = "candidate.json"\n'
        'report = "out/report.md"\nsummary = "out/summary.json"\nmargin = 0.05\n'
        "bootstrap_iterations = 50\n" + settings,
        encoding="utf-8",
    )
    argv = ["gate", "--config", str(root / "eval-gate.toml"), "--json", str(root / "gate.json")]
    return main(argv)


def _summary(root: Path) -> dict[str, Any]:
    return json.loads((root / "out" / "summary.json").read_text(encoding="utf-8"))


NOISY = ("p" * 27 + "fff", "fff" + "p" * 27)  # three cases flip each way
STRICT = 'block_on = "not_shown_safe"\n'
CRITICAL = 'critical_tags = ["allergy"]\n'


def test_inconclusive_passes_with_a_warning_that_says_what_is_not_ruled_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _gate(tmp_path, _rows(NOISY[0]), _rows(NOISY[1])) == 0
    summary = _summary(tmp_path)
    assert summary["verdict"] == "inconclusive"
    assert summary["status"] == "warning"
    assert summary["passed"] is True
    lower = -summary["difference"]["lower"] * 100
    assert (
        f"The 95% interval over the 30 evaluated cases can't rule out a decline of up to "
        f"{lower:.1f} points" in summary["reasons"][1]
    )
    assert "not been shown safe" in summary["reasons"][0]
    assert "warning" in capsys.readouterr().err.lower()


def test_strict_mode_blocks_inconclusive(tmp_path: Path) -> None:
    assert _gate(tmp_path, _rows(NOISY[0]), _rows(NOISY[1]), STRICT) == 1
    assert _summary(tmp_path)["status"] == "blocked"


@pytest.mark.parametrize("settings", ["", STRICT])
def test_regression_blocks_and_improvement_passes_in_both_modes(
    tmp_path: Path, settings: str
) -> None:
    good, bad = _rows("p" * 40), _rows("p" * 20 + "f" * 20)
    assert _gate(tmp_path, good, bad, settings) == 1
    assert _summary(tmp_path)["status"] == "blocked"
    assert _gate(tmp_path, bad, good, settings) == 0
    assert _summary(tmp_path)["status"] == "passed"
    assert _summary(tmp_path)["reasons"] == []


@pytest.mark.parametrize("outcome", ["f", "e"])
def test_one_critical_failure_or_error_blocks_an_improvement(tmp_path: Path, outcome: str) -> None:
    baseline = _rows("p" * 20 + "f" * 20, "pppp")
    candidate = _rows("p" * 40, "ppp" + outcome)

    assert _gate(tmp_path, baseline, candidate, CRITICAL) == 1

    summary = _summary(tmp_path)
    assert summary["verdict"] == "improved"
    assert summary["status"] == "blocked"
    assert summary["critical"] == {
        "tags": ["allergy"],
        "cases": 4,
        "failed": int(outcome == "f"),
        "errored": int(outcome == "e"),
        "cases_missing_runs": 0,
        "removed": 0,
        "edited": 0,
        "not_checked_for_edits": 0,
        "baseline_failed_or_errored": 0,
    }
    report = (tmp_path / "out" / "report.md").read_text(encoding="utf-8")
    assert "critical-3" in report.split("## Decision")[0]


def test_a_critical_failure_the_baseline_shares_still_blocks(tmp_path: Path) -> None:
    assert _gate(tmp_path, _rows("p" * 40, "pppf"), _rows("p" * 40, "pppf"), CRITICAL) == 1
    summary = _summary(tmp_path)
    assert summary["critical"]["baseline_failed_or_errored"] == 1
    assert "also failed or had an error in the baseline" in summary["reasons"][0]


def test_a_baseline_error_is_not_reported_as_a_baseline_failure(tmp_path: Path) -> None:
    baseline = _rows("p" * 40, "pppe")
    assert _gate(tmp_path, baseline, _rows("p" * 40, "pppf"), CRITICAL) == 1
    assert "failed or had an error in the baseline" in _summary(tmp_path)["reasons"][0]


def test_critical_cases_that_pass_do_not_block(tmp_path: Path) -> None:
    baseline, candidate = _rows("p" * 20 + "f" * 20, "pppf"), _rows("p" * 40, "pppp")
    assert _gate(tmp_path, baseline, candidate, CRITICAL) == 0
    assert _summary(tmp_path)["status"] == "passed"


def test_dropping_the_tag_from_the_candidate_does_not_escape_the_check(tmp_path: Path) -> None:
    baseline = _rows("p" * 20 + "f" * 20, "pppp")
    candidate = _rows("p" * 40, "pppf", tag="renamed")
    assert _gate(tmp_path, baseline, candidate, CRITICAL) == 1


def test_one_failed_repeat_of_a_critical_case_blocks(tmp_path: Path) -> None:
    baseline = _rows("p" * 20 + "f" * 20, "pp") * 3
    candidate = _rows("p" * 40, "pp") * 2 + _rows("p" * 40, "pf")
    assert _gate(tmp_path, baseline, candidate, CRITICAL + "repeated = true\n") == 1
    assert _summary(tmp_path)["critical"]["failed"] == 1


def test_a_critical_tag_no_case_carries_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = _rows("p" * 40, "pp")
    assert _gate(tmp_path, rows, rows, 'critical_tags = ["allergy", "alergy"]\n') == 2
    assert "alergy" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize(
    "settings",
    [
        'block_on = "inconclusive"\n',
        "block_on = true\n",
        'critical_tags = "allergy"\n',
        "critical_tags = []\n",
        'critical_tags = [" "]\n',
        "critical_tags = [1]\n",
        'critical_tags = ["allergy", "allergy"]\n',
    ],
)
def test_invalid_policy_settings_are_refused(tmp_path: Path, settings: str) -> None:
    rows = _rows("p" * 40, "pp")
    assert _gate(tmp_path, rows, rows, settings) == 2


@pytest.mark.parametrize("settings", ["", STRICT])
def test_a_candidate_that_mostly_errors_is_blocked(tmp_path: Path, settings: str) -> None:
    assert _gate(tmp_path, _rows("p" * 40), _rows("pp" + "e" * 38), settings) == 1
    assert "38 new errors" in " ".join(_summary(tmp_path)["reasons"])


def test_errors_the_baseline_shares_do_not_block(tmp_path: Path) -> None:
    rows = _rows("p" * 100 + "e" * 40)
    assert _gate(tmp_path, rows, rows) == 0


def test_errors_cannot_hide_a_decline_behind_a_passing_verdict(tmp_path: Path) -> None:
    """The evaluated cases alone read as non-inferior; the errors make it worse."""
    assert _gate(tmp_path, _rows("p" * 200), _rows("p" * 150 + "e" * 50)) == 1
    assert _summary(tmp_path)["verdict"] == "non_inferior"


def test_a_uniform_collapse_in_repeated_runs_is_blocked(tmp_path: Path) -> None:
    """Every case changes by the same amount, so no interval exists (DR-0054)."""
    repeated = "repeated = true\n"
    assert _gate(tmp_path, _rows("p" * 30) * 3, _rows("f" * 30) * 3, repeated) == 1
    assert _summary(tmp_path)["verdict"] == "inconclusive"


def test_too_few_repeated_cases_block_only_on_a_decline_of_the_margin(tmp_path: Path) -> None:
    repeated = "repeated = true\n"
    good, worse = _rows("p" * 10) * 3, _rows("p" * 5 + "f" * 5) * 3
    assert _gate(tmp_path, good, worse, repeated) == 1
    assert _gate(tmp_path, worse, good, repeated) == 0
    assert _summary(tmp_path)["status"] == "warning"
    slightly_worse = good[:20] + _rows("p" * 9 + "f")  # 1 of 30 runs: -3.3 points
    assert _gate(tmp_path, good, slightly_worse, repeated) == 0
    assert _summary(tmp_path)["status"] == "warning"
    assert _gate(tmp_path, good, slightly_worse, repeated + STRICT) == 1


@pytest.mark.parametrize(
    ("settings", "code", "status"), [("", 0, "warning"), (STRICT, 1, "blocked")]
)
def test_new_errors_that_unsettle_a_passing_verdict_are_never_a_clean_pass(
    tmp_path: Path, settings: str, code: int, status: str
) -> None:
    assert _gate(tmp_path, _rows("p" * 100), _rows("p" * 97 + "e" * 3), settings) == code
    summary = _summary(tmp_path)
    assert (summary["verdict"], summary["status"]) == ("non_inferior", status)
    assert "3 new errors" in " ".join(summary["reasons"])


def test_a_repeated_run_with_errors_does_not_block_against_itself(tmp_path: Path) -> None:
    rows = _rows("p" * 30) * 2 + _rows("e" * 30)
    assert _gate(tmp_path, rows, rows, "repeated = true\n") == 0
    assert "new error" not in " ".join(_summary(tmp_path)["reasons"])


def test_the_job_summary_counts_cases_left_out_because_of_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    step = tmp_path / "step.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(step))
    _gate(tmp_path, _rows("p" * 100 + "e" * 7), _rows("p" * 100 + "f" * 7))
    assert "Cases left out because of errors: 7" in step.read_text(encoding="utf-8")


def test_ci_outputs_show_the_status_and_reasons_without_case_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    outputs, step = tmp_path / "outputs.txt", tmp_path / "step.md"
    monkeypatch.setenv("GITHUB_OUTPUT", str(outputs))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(step))
    baseline = _rows("p" * 20 + "f" * 20, "pppp")

    _gate(tmp_path, baseline, _rows("p" * 40, "pppf"), CRITICAL)

    assert "status=blocked" in outputs.read_text(encoding="utf-8").splitlines()
    text = step.read_text(encoding="utf-8")
    assert "Gate result: blocked" in text
    assert "1 of 4 critical cases" in text
    assert "critical-3" not in text
    assert "allergy" not in text  # tags stay in the full report (DR-0007)
    assert "critical-3" not in (tmp_path / "out" / "summary.json").read_text(encoding="utf-8")


def _share(root: Path, kind: str) -> str:
    target = root / f"{kind}.txt"
    argv = [kind, "--result", str(root / "gate.json"), "--output", str(target)]
    assert main(argv + (["--format", "text"] if kind == "badge" else [])) == 0
    return target.read_text(encoding="utf-8")


def test_a_blocked_gate_never_leads_with_improved(tmp_path: Path) -> None:
    baseline = _rows("p" * 20 + "f" * 20, "pppp")
    _gate(tmp_path, baseline, _rows("p" * 40, "pppf"), CRITICAL)
    comment = _share(tmp_path, "comment")
    assert "### Evalid: **blocked**" in comment
    assert "1 of 4 critical cases" in comment
    assert "critical-3" not in comment
    assert _share(tmp_path, "badge").startswith("evalid  blocked")
    svg = tmp_path / "badge.svg"
    assert main(["badge", "--result", str(tmp_path / "gate.json"), "--output", str(svg)]) == 0
    assert VERDICT_COLORS["worse"] in svg.read_text(encoding="utf-8")
    assert VERDICT_COLORS["improved"] not in svg.read_text(encoding="utf-8")


def test_a_warning_is_visible_in_the_comment(tmp_path: Path) -> None:
    _gate(tmp_path, _rows(NOISY[0]), _rows(NOISY[1]))
    comment = _share(tmp_path, "comment")
    assert "### Evalid: **warning**" in comment
    assert "a decline of up to" in comment
    assert _share(tmp_path, "badge").startswith("evalid  inconclusive")


REPEATED = "repeated = true\n"


@pytest.mark.parametrize("settings", ["", STRICT])
def test_a_critical_case_with_a_missing_run_blocks(tmp_path: Path, settings: str) -> None:
    baseline = _rows("p" * 20 + "f" * 20, "pp") * 3
    candidate = _rows("p" * 40, "pp") * 2 + _rows("p" * 40, "p")  # critical-1 ran twice

    assert _gate(tmp_path, baseline, candidate, CRITICAL + REPEATED + settings) == 1

    summary = _summary(tmp_path)
    assert summary["critical"]["cases_missing_runs"] == 1
    assert summary["missing_candidate_runs"] == 1
    assert "1 of 2 critical cases had a missing run" in summary["reasons"][0]
    report = (tmp_path / "out" / "report.md").read_text(encoding="utf-8")
    assert "| critical-1 | missing run |" in report


def test_missing_runs_count_like_new_errors(tmp_path: Path) -> None:
    """Half the cases lost two of three runs; the runs that were saved all passed."""
    baseline = _rows("p" * 20 + "f" * 20) * 3
    baseline_better = _rows("p" * 39 + "f") * 3
    candidate = _rows("p" * 39 + "f") + _rows("p" * 20) * 2
    assert _gate(tmp_path, baseline_better, candidate, REPEATED) == 1
    assert "40 missing runs" in " ".join(_summary(tmp_path)["reasons"])
    assert _gate(tmp_path, baseline, baseline, REPEATED) == 0


def test_fewer_repeats_are_missing_unless_the_config_declares_them(tmp_path: Path) -> None:
    baseline, candidate = _rows("p" * 40, "pp") * 5, _rows("p" * 40, "pp") * 3
    declared = CRITICAL + REPEATED + "candidate_repeats = 3\n"
    assert _gate(tmp_path, baseline, candidate, declared) == 0
    assert _summary(tmp_path)["missing_candidate_runs"] == 0
    assert _gate(tmp_path, baseline, candidate, CRITICAL + REPEATED) == 1
    assert _summary(tmp_path)["missing_candidate_runs"] == 84
    assert _gate(tmp_path, baseline, candidate[:-1], declared) == 1  # a critical run is gone


def test_a_critical_case_repeated_more_than_the_others_still_shows_missing_runs(
    tmp_path: Path,
) -> None:
    ordinary, critical = _rows("p" * 40), _rows("", "p")
    assert _gate(tmp_path, ordinary + critical * 5, ordinary + critical * 2, CRITICAL + REPEATED)
    assert _summary(tmp_path)["missing_candidate_runs"] == 3


def test_an_extra_candidate_run_does_not_make_other_cases_look_short(tmp_path: Path) -> None:
    baseline, extra = _rows("p" * 40) * 5, _rows("p")
    settings = REPEATED + "candidate_repeats = 3\n"
    assert _gate(tmp_path, baseline, _rows("p" * 40) * 3 + extra, settings) == 0
    assert _summary(tmp_path)["missing_candidate_runs"] == 0


@pytest.mark.parametrize(
    ("baseline", "candidate", "counted"),
    [
        ("ppe", "pp", 0),  # the missing run stands in for the error the baseline also had
        ("ppe", "p", 1),
        ("eee", "e", 0),  # the baseline never evaluated the case
        ("ppe", "ppppee", 0),  # the same error rate over twice the runs
        ("eep", "ee", 1),  # two errors are as expected, and one run is missing
        ("eep", "eee", 1),  # never evaluated, though the baseline managed it once
    ],
)
def test_only_errors_and_gaps_beyond_the_baselines_are_new(
    baseline: str, candidate: str, counted: int
) -> None:
    def run(outcomes: str) -> EvaluationRun:
        words: dict[str, ResultStatus] = {"p": "pass", "e": "error"}
        cases = tuple(CaseResult("a", words[mark], None) for mark in outcomes)
        return EvaluationRun("run", None, cases)

    recount = count_gaps_as_failures(run(baseline), run(candidate), None)
    assert recount.new_errors + recount.missing_runs == counted
    # Declaring the candidate's own run count leaves no gaps, so only new errors remain.
    declared = count_gaps_as_failures(run(baseline), run(candidate), len(candidate))
    assert declared.missing_runs == 0


def test_a_case_that_only_errors_is_new_even_when_the_baseline_mostly_errored() -> None:
    baseline = _rows("p" * 40 + "e" * 20) * 2 + _rows("p" * 60)
    candidate = _rows("p" * 40 + "e" * 20) * 2
    counted = count_gaps_as_failures(_run(baseline), _run(candidate), 2)
    assert (counted.new_errors, counted.missing_runs) == (20, 0)


def _run(rows: Rows) -> EvaluationRun:
    cases: list[CaseResult] = []
    for item in rows:
        metadata = mapping(mapping(item["testCase"])["metadata"])
        status: ResultStatus = (
            "error" if "failureReason" in item else "pass" if item["success"] else "fail"
        )
        cases.append(CaseResult(str(metadata["case_id"]), status, None))
    return EvaluationRun("run", None, tuple(cases))


@pytest.mark.parametrize(
    "settings",
    [
        "candidate_repeats = 3\n",
        REPEATED + "candidate_repeats = 0\n",
        REPEATED + "candidate_repeats = true\n",
        REPEATED + "candidate_repeats = 2.5\n",
    ],
)
def test_invalid_candidate_repeats_are_refused(tmp_path: Path, settings: str) -> None:
    rows = _rows("p" * 40) * 3 if REPEATED in settings else _rows("p" * 40)
    assert _gate(tmp_path, rows, rows, settings) == 2


def test_cases_repeated_unequally_in_both_runs_are_not_missing_runs(tmp_path: Path) -> None:
    rows = _rows("p" * 40, "pp") * 2 + _rows("p" * 40)  # critical cases ran twice, others thrice
    assert _gate(tmp_path, rows, rows, CRITICAL + REPEATED) == 0
    assert _summary(tmp_path)["missing_candidate_runs"] == 0


def test_the_job_summary_counts_missing_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    step = tmp_path / "step.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(step))
    baseline = _rows("p" * 39 + "f") * 3
    _gate(tmp_path, baseline, baseline[:-1], REPEATED)
    assert "Candidate runs missing: 1" in step.read_text(encoding="utf-8")


def test_a_warning_becomes_a_github_annotation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _gate(tmp_path, _rows(NOISY[0]), _rows(NOISY[1]))
    captured = capsys.readouterr()
    lines = [line for line in captured.err.splitlines() if line.startswith("::")]
    assert len(lines) == 1
    assert lines[0].startswith("::warning title=Evalid gate policy::The change has not been")
    # An unescaped percent sign would be read as the start of an escape.
    assert "The 95%25 interval" in lines[0]
    assert "::warning" not in captured.out  # keeps `--json -` clean


def test_only_a_warning_in_github_actions_is_annotated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _gate(tmp_path, _rows(NOISY[0]), _rows(NOISY[1]))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    _gate(tmp_path, _rows("p" * 40), _rows("f" * 40))
    _gate(tmp_path, _rows("f" * 40), _rows("p" * 40))
    assert "::warning" not in capsys.readouterr().err


def test_annotation_text_cannot_end_the_title_or_start_a_command() -> None:
    line = annotation("warning", "a:b,c%\n::error::x", "50%\r\n::error::y")
    assert line == ("::warning title=a%3Ab%2Cc%25%0A%3A%3Aerror%3A%3Ax::50%25%0D%0A::error::y")


def test_an_annotation_never_fails_on_a_legacy_console(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(raw, encoding="cp1252"))
    assert _gate(tmp_path, _rows(NOISY[0]), _rows(NOISY[1]), name="dîner 料理") == 0
    sys.stderr.flush()
    assert b"::warning title=Evalid gate d\xeener \\u6599" in raw.getvalue()
