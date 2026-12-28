from math import isclose

import pytest

from evalid.domain.classification import (
    ClassificationCase,
    ClassificationDesign,
    ClassificationRun,
)
from evalid.statistics.classification import (
    classification_summary,
    compare_classification_runs,
)
from evalid.statistics.paired import exact_mcnemar, paired_bootstrap_interval
from evalid.statistics.pass_rate import wilson_interval

YES_NO = ClassificationDesign("binary", ("yes", "no"), "yes")


def test_wilson_interval_handles_zero_successes_with_nonzero_uncertainty() -> None:
    interval = wilson_interval(0, 10)

    assert interval.estimate == 0
    assert interval.lower == 0
    assert 0 < interval.upper < 0.5


def test_wilson_interval_is_centered_at_half_for_balanced_observations() -> None:
    interval = wilson_interval(5, 10)

    assert interval.estimate == 0.5
    assert isclose(interval.lower, 0.2365930905, abs_tol=1e-9)
    assert isclose(interval.upper, 0.7634069095, abs_tol=1e-9)


@pytest.mark.parametrize("successes,trials", [(-1, 10), (11, 10), (0, 0)])
def test_wilson_interval_rejects_invalid_counts(successes: int, trials: int) -> None:
    with pytest.raises(ValueError):
        wilson_interval(successes, trials)


def test_exact_mcnemar_reports_exact_tail_for_one_sided_discordance() -> None:
    result = exact_mcnemar((True,) * 10, (False,) * 10)

    assert result.baseline_pass_candidate_fail == 10
    assert result.baseline_fail_candidate_pass == 0
    assert result.p_value == pytest.approx(2 / 2**10)
    assert result.pass_rate_difference == -1


def test_exact_mcnemar_returns_one_when_there_are_no_discordant_pairs() -> None:
    result = exact_mcnemar((True, False), (True, False))

    assert result.discordant_count == 0
    assert result.p_value == 1


def test_mcnemar_rejects_unaligned_outcomes() -> None:
    with pytest.raises(ValueError, match="aligned"):
        exact_mcnemar((True,), ())


@pytest.mark.parametrize(
    ("baseline", "candidate"),
    [((True, False, True), (True, False)), ((True,), (True, False))],
)
def test_mcnemar_rejects_outcome_tuples_of_different_lengths(
    baseline: tuple[bool, ...], candidate: tuple[bool, ...]
) -> None:
    with pytest.raises(ValueError, match="aligned"):
        exact_mcnemar(baseline, candidate)


@pytest.mark.parametrize(
    ("baseline", "candidate"),
    [((0.0, 1.0, 1.0), (1.0, 2.0)), ((0.0, 1.0), (1.0, 2.0, 0.0))],
)
def test_paired_bootstrap_rejects_score_tuples_of_different_lengths(
    baseline: tuple[float, ...], candidate: tuple[float, ...]
) -> None:
    with pytest.raises(ValueError, match="aligned"):
        paired_bootstrap_interval(baseline, candidate, iterations=10)


def test_paired_bootstrap_is_repeatable_and_resamples_differences() -> None:
    interval = paired_bootstrap_interval((0, 1, 1), (1, 2, 0), iterations=200, seed=19)
    repeated = paired_bootstrap_interval((0, 1, 1), (1, 2, 0), iterations=200, seed=19)

    assert interval == repeated
    assert interval.pair_count == 3
    assert interval.mean_difference == pytest.approx(1 / 3)
    assert interval.lower <= interval.mean_difference <= interval.upper


def test_multiclass_summary_uses_one_vs_rest_counts_and_corrected_sdt() -> None:
    cases = (
        ClassificationCase("1", "cat", "cat", "ok"),
        ClassificationCase("2", "cat", "dog", "ok"),
        ClassificationCase("3", "dog", "cat", "ok"),
        ClassificationCase("4", "dog", "dog", "ok"),
        ClassificationCase("5", "bird", "bird", "ok"),
    )

    design = ClassificationDesign("multiclass", ("bird", "cat", "dog"), None)
    summary = classification_summary(ClassificationRun("baseline", None, cases), design, 0.95)

    assert summary.confusion_matrix == ((1, 0, 0, 0), (0, 1, 1, 0), (0, 1, 1, 0))
    cat = next(item.metrics for item in summary.classes if item.metrics.label == "cat")
    assert (cat.true_positives, cat.false_positives, cat.true_negatives, cat.false_negatives) == (
        1,
        1,
        2,
        1,
    )
    assert cat.sensitivity == pytest.approx(0.5)
    assert cat.false_alarm_rate == pytest.approx(1 / 3)
    assert cat.d_prime is not None
    assert cat.criterion_c is not None


def test_paired_classification_excludes_error_pairs_and_compares_aligned_cases() -> None:
    baseline = ClassificationRun(
        "baseline",
        None,
        (
            ClassificationCase("1", "yes", "yes", "ok"),
            ClassificationCase("2", "no", "yes", "ok"),
            ClassificationCase("3", "yes", None, "error"),
            ClassificationCase("4", "no", "no", "ok"),
        ),
    )
    candidate = ClassificationRun(
        "candidate",
        None,
        (
            ClassificationCase("1", "yes", "yes", "ok"),
            ClassificationCase("2", "no", "no", "ok"),
            ClassificationCase("3", "yes", "yes", "ok"),
            ClassificationCase("4", "no", None, "error"),
        ),
    )

    result = compare_classification_runs(baseline, candidate, YES_NO, 0.95, 100, 7)

    assert result.paired_count == 2
    assert result.excluded_error_pairs == 2
    assert result.baseline.evaluated_count == result.candidate.evaluated_count == 2
    yes = next(item for item in result.classes if item.label == "yes")
    assert yes.sensitivity.baseline_rate == pytest.approx(1)
    assert yes.sensitivity.candidate_rate == pytest.approx(1)


def test_paired_classification_rejects_different_reference_labels() -> None:
    baseline = ClassificationRun("baseline", None, (ClassificationCase("1", "yes", "yes", "ok"),))
    candidate = ClassificationRun("candidate", None, (ClassificationCase("1", "no", "no", "ok"),))

    with pytest.raises(ValueError, match="Reference labels differ"):
        compare_classification_runs(baseline, candidate, YES_NO, 0.95, 100, 7)
