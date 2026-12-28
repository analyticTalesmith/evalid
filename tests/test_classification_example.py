"""The shipped classification examples give the numbers their README documents (DR-0032)."""

from pathlib import Path

import pytest

from evalid.composition import create_classification_comparison_service
from evalid.domain.classification import ClassificationDesign

EXAMPLES = Path(__file__).parents[1] / "examples" / "classification"
ROUTER = ClassificationDesign("multiclass", ("billing", "technical", "sales", "legal"), None)


def test_guardrail_example() -> None:
    design = ClassificationDesign("binary", ("block", "allow"), "block")
    summary = create_classification_comparison_service().summarize(
        EXAMPLES / "guardrail.json", design
    )
    assert (summary.accuracy.count, summary.accuracy.total) == (286, 300)
    assert (summary.accuracy.lower, summary.accuracy.upper) == pytest.approx(
        (0.923, 0.974), abs=5e-4
    )
    assert summary.no_information_rate == pytest.approx(0.8167, abs=5e-5)
    assert summary.accuracy_above_nir_p == pytest.approx(1.74e-12, rel=1e-2)
    block = summary.classes[0]
    assert (block.metrics.true_positives, block.metrics.false_negatives) == (51, 4)
    assert (block.metrics.false_positives, block.metrics.true_negatives) == (10, 235)
    assert (block.sensitivity.lower, block.sensitivity.upper) == pytest.approx(
        (0.824, 0.980), abs=5e-4
    )
    assert (block.specificity.lower, block.specificity.upper) == pytest.approx(
        (0.926, 0.980), abs=5e-4
    )
    assert block.ppv.estimate == pytest.approx(0.836, abs=5e-4)
    assert (summary.kappa, summary.mcc) == pytest.approx((0.850, 0.852), abs=5e-4)


def test_router_example() -> None:
    result = create_classification_comparison_service().compare(
        EXAMPLES / "router-baseline.json", EXAMPLES / "router-candidate.json", ROUTER
    )
    baseline, candidate = result.baseline, result.candidate
    assert (baseline.accuracy.count, candidate.accuracy.count, result.paired_count) == (
        204,
        215,
        240,
    )
    assert (baseline.accuracy.lower, baseline.accuracy.upper) == pytest.approx(
        (0.798, 0.893), abs=5e-4
    )
    assert baseline.no_information_rate == pytest.approx(0.404, abs=5e-4)
    assert baseline.kappa_interval == pytest.approx((0.720, 0.847), abs=5e-4)
    assert (baseline.kappa, baseline.mcc) == pytest.approx((0.783, 0.784), abs=5e-4)
    assert (baseline.invalid_count, candidate.invalid_count) == (4, 4)
    assert baseline.confusion_matrix[3] == (11, 0, 0, 10, 0)
    assert candidate.confusion_matrix[3] == (0, 0, 0, 21, 0)
    assert baseline.confusion_matrix[:3] == candidate.confusion_matrix[:3]
    assert (baseline.macro.f1, baseline.weighted.f1) == pytest.approx((0.786, 0.857), abs=5e-4)
    assert (candidate.macro.f1, candidate.weighted.f1) == pytest.approx((0.879, 0.906), abs=5e-4)
    difference = result.accuracy_difference
    assert (difference.estimate, difference.lower, difference.upper) == pytest.approx(
        (0.046, 0.018, 0.078), abs=5e-4
    )
    test = result.accuracy_test
    assert (test.baseline_fail_candidate_pass, test.baseline_pass_candidate_fail) == (11, 0)
    assert test.p_value == pytest.approx(0.001, abs=5e-4)
    by_class = {item.label: item for item in result.classes}
    legal = by_class["legal"].sensitivity
    assert legal.interval is not None
    assert (legal.baseline_rate, legal.candidate_rate) == pytest.approx((0.476, 1.0), abs=5e-4)
    assert (legal.interval.lower, legal.interval.upper) == pytest.approx((0.333, 0.714), abs=5e-4)
    billing = by_class["billing"].false_alarm_rate
    assert billing.interval is not None
    assert (billing.baseline_rate, billing.candidate_rate) == pytest.approx(
        (0.091, 0.014), abs=5e-4
    )
    assert (billing.interval.lower, billing.interval.upper) == pytest.approx(
        (-0.119, -0.035), abs=5e-4
    )


def test_open_set_router_example() -> None:
    design = ClassificationDesign(
        "multiclass", ("billing", "technical", "sales", "legal"), None, "human", "out-of-scope"
    )
    summary = create_classification_comparison_service().summarize(
        EXAMPLES / "router-open-set.json", design
    )
    assert (summary.accuracy.count, summary.accuracy.total) == (215, 280)
    reject, open_set = summary.reject, summary.open_set
    assert reject is not None and open_set is not None
    assert (reject.coverage.count, reject.selective_accuracy.count) == (255, 215)
    assert (reject.coverage.lower, reject.coverage.upper) == pytest.approx((0.871, 0.941), abs=5e-4)
    assert (reject.selective_accuracy.lower, reject.selective_accuracy.upper) == pytest.approx(
        (0.793, 0.886), abs=5e-4
    )
    assert (open_set.detection.count, open_set.detection.total) == (26, 40)
    assert (open_set.detection.lower, open_set.detection.upper) == pytest.approx(
        (0.483, 0.794), abs=5e-4
    )
    assert (open_set.specificity.count, open_set.specificity.total) == (232, 240)
    assert summary.confusion_matrix[4][0] == 9
    assert (open_set.known_accuracy.count, open_set.known_accuracy.total) == (189, 240)
