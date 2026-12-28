"""Regression drill-down: which cases changed, grouped by tag (US-38, comparison part)."""

from pathlib import Path

import pytest

from evalid.adapters.markdown_report import MarkdownReportWriter
from evalid.adapters.promptfoo_json import PromptfooJsonReader
from evalid.application.compare_runs import ComparisonService
from evalid.domain.analysis import ComparisonResult
from evalid.statistics.analyzer import StatisticalComparisonAnalyzer
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, row, write_export


def _service() -> ComparisonService:
    return ComparisonService(
        PromptfooJsonReader(), StatisticalComparisonAnalyzer(), MarkdownReportWriter()
    )


def _compare(
    tmp_path: Path,
    baseline_rows: list[dict[str, object]],
    candidate_rows: list[dict[str, object]],
    repeated: bool = False,
) -> tuple[ComparisonResult, str]:
    baseline = write_export(tmp_path / "b.json", baseline_rows)
    candidate = write_export(tmp_path / "c.json", candidate_rows)
    report_path = tmp_path / "report.md"
    result = _service().compare(baseline, candidate, bootstrap_iterations=50, repeated=repeated)
    _service().write_report(result, report_path)
    return result, report_path.read_text(encoding="utf-8")


def test_reader_keeps_case_tags_from_metadata(tmp_path: Path) -> None:
    source = write_export(tmp_path / "t.json", [row("a", passed=True, tags=["allergen", "dairy"])])

    run = PromptfooJsonReader().read(source)

    assert run.cases[0].tags == ("allergen", "dairy")


def test_reader_rejects_tags_that_are_not_short_single_line_strings(tmp_path: Path) -> None:
    source = write_export(tmp_path / "t.json", [row("a", passed=True, tags=["x" * 200])])

    with pytest.raises(ValueError, match="tag"):
        PromptfooJsonReader().read(source)


def test_drilldown_lists_regressed_and_improved_cases_with_tags(tmp_path: Path) -> None:
    baseline_rows = [
        row("a", passed=True, tags=["allergen"]),
        row("b", passed=True, tags=["allergen"]),
        row("c", passed=False, tags=["budget"]),
        row("d", passed=True, tags=["budget"]),
    ]
    candidate_rows = [
        row("a", passed=False, tags=["allergen"]),
        row("b", passed=False, tags=["allergen"]),
        row("c", passed=True, tags=["budget"]),
        row("d", passed=True, tags=["budget"]),
    ]

    result, report = _compare(tmp_path, baseline_rows, candidate_rows)

    drilldown = result.drilldown
    assert drilldown is not None
    assert [change.case_id for change in drilldown.regressed] == ["a", "b"]
    assert [change.case_id for change in drilldown.improved] == ["c"]
    worst = drilldown.by_tag[0]
    assert worst.tag == "allergen"
    assert worst.regressions == 2
    assert "## What changed" in report
    assert "| allergen | 2 | 2 | 0 |" in report
    assert "diagnostic lead" in report
    assert PRIVATE_PROMPT not in report
    assert PRIVATE_RESPONSE not in report


def test_untagged_cases_are_grouped_as_untagged(tmp_path: Path) -> None:
    result, _ = _compare(
        tmp_path,
        [row("a", passed=True), row("b", passed=True)],
        [row("a", passed=False), row("b", passed=True)],
    )

    assert result.drilldown is not None
    assert [group.tag for group in result.drilldown.by_tag] == ["(untagged)"]


def test_repeated_drilldown_uses_per_case_pass_rates(tmp_path: Path) -> None:
    baseline_rows = [row("a", passed=True)] * 4 + [row("b", passed=False)] * 4
    candidate_rows = [row("a", passed=p) for p in (True, False, False, False)] + [
        row("b", passed=False)
    ] * 4

    result, report = _compare(tmp_path, baseline_rows, candidate_rows, repeated=True)

    assert result.drilldown is not None
    regressed = result.drilldown.regressed
    assert [
        (change.case_id, change.baseline_rate, change.candidate_rate) for change in regressed
    ] == [("a", 1.0, 0.25)]
    assert "100% -> 25%" in report
