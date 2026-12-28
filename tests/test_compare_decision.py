"""Margin verdicts through the comparison service, report and local gate (US-15, US-37)."""

from pathlib import Path

import pytest

from evalid.adapters.markdown_report import MarkdownReportWriter
from evalid.adapters.promptfoo_json import PromptfooJsonReader
from evalid.application.compare_runs import ComparisonService
from evalid.cli import main
from evalid.statistics.analyzer import StatisticalComparisonAnalyzer
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, outcome_rows, write_export

# 40 cases. Baseline passes 32; candidate passes 31, a one-case decline.
BASELINE = [True] * 32 + [False] * 8
SAME_WITH_ONE_FLIP = [True] * 31 + [False] * 9
# Candidate fails 14 of the baseline's 32 passes.
CLEAR_DROP = [True] * 18 + [False] * 22


def _service() -> ComparisonService:
    return ComparisonService(
        PromptfooJsonReader(), StatisticalComparisonAnalyzer(), MarkdownReportWriter()
    )


def _exports(tmp_path: Path, baseline: list[bool], candidate: list[bool]) -> tuple[Path, Path]:
    return (
        write_export(tmp_path / "baseline.json", outcome_rows(baseline)),
        write_export(tmp_path / "candidate.json", outcome_rows(candidate)),
    )


def test_comparison_uses_newcombe_interval_for_the_pass_rate_difference(tmp_path: Path) -> None:
    baseline, candidate = _exports(tmp_path, BASELINE, SAME_WITH_ONE_FLIP)

    result = _service().compare(baseline, candidate, bootstrap_iterations=50)

    assert result.pass_rate_difference_interval.estimate == pytest.approx(-1 / 40)
    assert "Newcombe" in result.pass_rate_difference_interval.method


def test_regression_beyond_margin_is_reported_as_regressed(tmp_path: Path) -> None:
    baseline, candidate = _exports(tmp_path, BASELINE, CLEAR_DROP)
    report_path = tmp_path / "report.md"

    result = _service().compare(baseline, candidate, bootstrap_iterations=50, margin=0.05)
    _service().write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert result.decision.verdict == "regressed"
    assert "## Decision" in report
    assert "Regressed" in report
    assert "5.0 percentage points" in report
    assert PRIVATE_PROMPT not in report
    assert PRIVATE_RESPONSE not in report


def test_report_states_the_margin_was_not_declared(tmp_path: Path) -> None:
    baseline, candidate = _exports(tmp_path, BASELINE, SAME_WITH_ONE_FLIP)
    report_path = tmp_path / "report.md"

    result = _service().compare(baseline, candidate, bootstrap_iterations=50)
    _service().write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert result.decision.verdict == "inconclusive"
    assert "Margin: not declared" in report
    assert "Inconclusive" in report


def test_large_sample_with_one_flip_is_non_inferior_at_a_generous_margin(tmp_path: Path) -> None:
    baseline_passes = [True] * 380 + [False] * 20
    candidate_passes = [True] * 379 + [False] * 21
    baseline, candidate = _exports(tmp_path, baseline_passes, candidate_passes)

    result = _service().compare(baseline, candidate, bootstrap_iterations=50, margin=0.05)

    assert result.decision.verdict == "non_inferior"


@pytest.mark.parametrize(
    ("candidate_passes", "extra_args", "expected_exit"),
    [
        (CLEAR_DROP, ["--margin", "0.05", "--gate"], 1),
        (SAME_WITH_ONE_FLIP, ["--margin", "0.05", "--gate"], 1),
        ([True] * 40, ["--margin", "0.05", "--gate"], 0),
        (CLEAR_DROP, ["--margin", "0.05"], 0),
    ],
)
def test_cli_gate_exits_nonzero_unless_the_candidate_is_shown_safe(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    candidate_passes: list[bool],
    extra_args: list[str],
    expected_exit: int,
) -> None:
    baseline, candidate = _exports(tmp_path, BASELINE, candidate_passes)

    exit_code = main(
        [
            "compare",
            "--baseline",
            str(baseline),
            "--candidate",
            str(candidate),
            "--output",
            str(tmp_path / "report.md"),
            "--bootstrap-iterations",
            "50",
            *extra_args,
        ]
    )

    assert exit_code == expected_exit
    assert "Verdict:" in capsys.readouterr().out
