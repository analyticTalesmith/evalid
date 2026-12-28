"""Upper bounds on failure and miss rates from finite samples (US-40)."""

from pathlib import Path

import pytest

from evalid.adapters.markdown_classification_report import (
    MarkdownClassificationReportWriter,
)
from evalid.adapters.markdown_report import MarkdownReportWriter
from evalid.adapters.promptfoo_json import (
    PromptfooClassificationReader,
    PromptfooJsonReader,
)
from evalid.application.compare_classifications import ClassificationComparisonService
from evalid.application.compare_runs import ComparisonService
from evalid.domain.classification import ClassificationDesign
from evalid.statistics.analyzer import StatisticalComparisonAnalyzer
from evalid.statistics.bounds import failure_rate_upper_bound
from evalid.statistics.classification import StatisticalClassificationAnalyzer
from oracles import clopper_pearson_upper
from promptfoo_fixtures import outcome_rows, write_export


@pytest.mark.parametrize("confidence_level", [0.90, 0.95, 0.99])
@pytest.mark.parametrize(
    ("failures", "trials"), [(0, 1), (0, 10), (0, 50), (0, 300), (1, 20), (3, 40), (7, 7)]
)
def test_upper_bound_matches_scipy_clopper_pearson(
    failures: int, trials: int, confidence_level: float
) -> None:
    bound = failure_rate_upper_bound(failures, trials, confidence_level)

    assert bound.upper == pytest.approx(
        clopper_pearson_upper(failures, trials, confidence_level), abs=1e-9
    )


def test_zero_failures_report_rule_of_three_alongside_exact_bound() -> None:
    bound = failure_rate_upper_bound(0, 50, 0.95)

    assert bound.rule_of_three == pytest.approx(0.06)
    assert bound.upper == pytest.approx(1 - 0.05 ** (1 / 50))


def test_rule_of_three_is_omitted_when_failures_were_observed() -> None:
    assert failure_rate_upper_bound(2, 50, 0.95).rule_of_three is None


@pytest.mark.parametrize(("failures", "trials"), [(-1, 10), (11, 10), (0, 0)])
def test_bound_rejects_impossible_counts(failures: int, trials: int) -> None:
    with pytest.raises(ValueError):
        failure_rate_upper_bound(failures, trials, 0.95)


def test_comparison_report_bounds_the_candidate_failure_rate(tmp_path: Path) -> None:
    baseline = write_export(tmp_path / "b.json", outcome_rows([True] * 45 + [False] * 5))
    candidate = write_export(tmp_path / "c.json", outcome_rows([True] * 50))
    report_path = tmp_path / "report.md"
    service = ComparisonService(
        PromptfooJsonReader(), StatisticalComparisonAnalyzer(), MarkdownReportWriter()
    )

    result = service.compare(baseline, candidate, bootstrap_iterations=50)
    service.write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    assert result.candidate_failure_bound.failures == 0
    assert "## Failure-rate bound" in report
    assert "0 of 50" in report
    assert "5.8%" in report
    assert "do not establish zero risk" in report


def _classification_rows(predictions: list[tuple[str, str]]) -> list[dict[str, object]]:
    return [
        {
            "testCase": {"metadata": {"case_id": f"c{index}", "actual_label": actual}},
            "success": actual == predicted,
            "response": {"output": predicted},
        }
        for index, (actual, predicted) in enumerate(predictions)
    ]


def test_classification_report_bounds_miss_rate_for_classes_with_no_misses(
    tmp_path: Path,
) -> None:
    rows = _classification_rows(
        [("allergen", "allergen")] * 30 + [("safe", "safe")] * 25 + [("safe", "allergen")] * 5
    )
    baseline = write_export(tmp_path / "b.json", rows)
    candidate = write_export(tmp_path / "c.json", rows)
    report_path = tmp_path / "report.md"
    service = ClassificationComparisonService(
        PromptfooClassificationReader(),
        StatisticalClassificationAnalyzer(),
        MarkdownClassificationReportWriter(),
    )

    design = ClassificationDesign("binary", ("allergen", "safe"), "allergen")
    result = service.compare(baseline, candidate, design, bootstrap_iterations=50)
    service.write_report(result, report_path)
    report = report_path.read_text(encoding="utf-8")

    allergen = next(item for item in result.classes if item.label == "allergen")
    assert allergen.candidate_miss_bound is not None
    assert allergen.candidate_miss_bound.trials == 30
    assert "## Miss-rate bounds" in report
    assert "0 of 30" in report
    assert "do not establish zero risk" in report


@pytest.mark.parametrize(("failures", "trials"), [(600, 2000), (3000, 20000), (5, 5000)])
def test_upper_bound_stays_exact_for_large_suites(failures: int, trials: int) -> None:
    bound = failure_rate_upper_bound(failures, trials, 0.95)

    assert bound.upper == pytest.approx(clopper_pearson_upper(failures, trials, 0.95), abs=1e-7)
