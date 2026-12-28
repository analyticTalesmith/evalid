"""Repeated runs per case: cluster-level uncertainty and flakiness (US-13)."""

from pathlib import Path

import pytest

from evalid.adapters.markdown_report import MarkdownReportWriter
from evalid.adapters.promptfoo_json import PromptfooJsonReader
from evalid.application.compare_runs import ComparisonService
from evalid.cli import main
from evalid.statistics.analyzer import StatisticalComparisonAnalyzer
from evalid.statistics.decision import newcombe_paired_difference
from promptfoo_fixtures import PRIVATE_PROMPT, row, write_export


def _service() -> ComparisonService:
    return ComparisonService(
        PromptfooJsonReader(), StatisticalComparisonAnalyzer(), MarkdownReportWriter()
    )


def _repeated_rows(outcomes: dict[str, list[bool]]) -> list[dict[str, object]]:
    return [row(case_id, passed=passed) for case_id, runs in outcomes.items() for passed in runs]


def test_reader_keeps_repeated_rows_from_the_same_prompt_and_provider(tmp_path: Path) -> None:
    source = write_export(
        tmp_path / "repeats.json", _repeated_rows({"a": [True, False, True], "b": [True] * 3})
    )

    run = PromptfooJsonReader().read(source)

    assert len(run.cases) == 6
    assert {case.case_id for case in run.cases} == {"a", "b"}


def test_reader_rejects_duplicate_ids_across_different_prompts(tmp_path: Path) -> None:
    source = write_export(
        tmp_path / "two-prompts.json",
        [row("a", passed=True, prompt_index=0), row("a", passed=True, prompt_index=1)],
    )

    with pytest.raises(ValueError, match="prompt or provider"):
        PromptfooJsonReader().read(source)


def test_comparison_declines_repeats_unless_the_design_is_declared(tmp_path: Path) -> None:
    rows = _repeated_rows({"a": [True, True], "b": [False, True]})
    baseline = write_export(tmp_path / "b.json", rows)
    candidate = write_export(tmp_path / "c.json", rows)

    with pytest.raises(ValueError, match="--repeated"):
        _service().compare(baseline, candidate, bootstrap_iterations=50)


def test_repeated_comparison_averages_cases_and_reports_units(tmp_path: Path) -> None:
    baseline = write_export(
        tmp_path / "b.json",
        _repeated_rows({f"c{i}": [i % 2 == 0] * 3 for i in range(20)}),
    )
    candidate = write_export(
        tmp_path / "c.json",
        _repeated_rows({f"c{i}": [i % 3 != 0] * 3 for i in range(20)}),
    )
    report_path = tmp_path / "report.md"

    result = _service().compare(
        baseline, candidate, bootstrap_iterations=500, repeated=True, margin=0.05
    )
    _service().write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert result.repeats is not None
    assert result.repeats.case_count == 20
    assert result.repeats.baseline_observations == 60
    assert result.mcnemar is None
    assert "paired t interval" in result.pass_rate_difference_interval.method
    assert "20 cases" in report
    assert "60 observations" in report
    assert "McNemar does not apply" in report
    assert PRIVATE_PROMPT not in report


def test_cluster_interval_is_wider_than_treating_correlated_repeats_as_independent(
    tmp_path: Path,
) -> None:
    """Five identical repeats per case carry the information of one case, not five."""
    baseline_cases = {f"c{i}": [i < 12] * 5 for i in range(20)}
    candidate_cases = {f"c{i}": [i < 15] * 5 for i in range(20)}
    baseline = write_export(tmp_path / "b.json", _repeated_rows(baseline_cases))
    candidate = write_export(tmp_path / "c.json", _repeated_rows(candidate_cases))

    result = _service().compare(baseline, candidate, bootstrap_iterations=2_000, repeated=True)
    naive = newcombe_paired_difference(
        tuple(passed for runs in baseline_cases.values() for passed in runs),
        tuple(passed for runs in candidate_cases.values() for passed in runs),
        0.95,
    )

    cluster = result.pass_rate_difference_interval
    assert (cluster.upper - cluster.lower) > 1.5 * (naive.upper - naive.lower)


def test_flaky_cases_are_counted_and_named(tmp_path: Path) -> None:
    outcomes = {"steady": [True] * 4, "flaky-1": [True, False, True, True], "down": [False] * 4}
    outcomes["flaky-2"] = [False, True, False, False]
    baseline = write_export(tmp_path / "b.json", _repeated_rows(outcomes))
    candidate = write_export(tmp_path / "c.json", _repeated_rows(outcomes))
    report_path = tmp_path / "report.md"

    result = _service().compare(baseline, candidate, bootstrap_iterations=50, repeated=True)
    _service().write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert result.repeats is not None
    assert result.repeats.baseline_flaky_case_ids == ("flaky-1", "flaky-2")
    assert result.repeats.baseline_flaky_rate == pytest.approx(0.5)
    assert "## Flakiness" in report
    assert "flaky-1" in report


def test_cli_accepts_the_repeated_design(tmp_path: Path) -> None:
    rows = _repeated_rows({f"c{i}": [True, i % 2 == 0] for i in range(22)})
    baseline = write_export(tmp_path / "b.json", rows)
    candidate = write_export(tmp_path / "c.json", rows)

    exit_code = main(
        [
            "compare",
            "--baseline",
            str(baseline),
            "--candidate",
            str(candidate),
            "--output",
            str(tmp_path / "r.md"),
            "--bootstrap-iterations",
            "50",
            "--repeated",
        ]
    )

    assert exit_code == 0


def test_repeated_verdict_needs_enough_cases(tmp_path: Path) -> None:
    rows = _repeated_rows({"a": [True] * 3, "b": [True] * 3})
    baseline = write_export(tmp_path / "b.json", rows)
    candidate = write_export(tmp_path / "c.json", rows)

    result = _service().compare(
        baseline, candidate, bootstrap_iterations=50, repeated=True, margin=0.05
    )

    assert result.decision.verdict == "inconclusive"
    assert "20 cases" in result.decision.explanation


def test_repeated_verdict_is_inconclusive_when_the_interval_has_no_width(tmp_path: Path) -> None:
    rows = _repeated_rows({f"c{i}": [True] * 3 for i in range(25)})
    baseline = write_export(tmp_path / "b.json", rows)
    candidate = write_export(tmp_path / "c.json", rows)

    result = _service().compare(
        baseline, candidate, bootstrap_iterations=50, repeated=True, margin=0.05
    )

    assert result.decision.verdict == "inconclusive"
    assert "no variation" in result.decision.explanation


def test_repeated_flag_without_repeats_is_declined(tmp_path: Path) -> None:
    rows = _repeated_rows({f"c{i}": [True] for i in range(10)})
    baseline = write_export(tmp_path / "b.json", rows)
    candidate = write_export(tmp_path / "c.json", rows)

    with pytest.raises(ValueError, match="no case ran more than once"):
        _service().compare(baseline, candidate, bootstrap_iterations=50, repeated=True)
