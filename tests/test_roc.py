"""US-07: ROC and precision-recall evidence for a scored classifier (DR-0011)."""

import math
import random
from statistics import NormalDist

import pytest

from evalid.domain.thresholds import ScoredCase, ScoredRun
from evalid.statistics.roc import (
    analyze_roc,
    average_precision,
    delong_auc,
    random_average_precision,
    roc_point,
)
from oracles import mann_whitney_auc, normal_quantile

# Hanley & McNeil (1982), Radiology 143:29-36, Table 1: CT ratings 1-5.
HM_NEGATIVES = [r + 1 for r, c in enumerate([33, 6, 6, 11, 2]) for _ in range(c)]
HM_POSITIVES = [r + 1 for r, c in enumerate([3, 2, 2, 11, 33]) for _ in range(c)]


def _run(
    positives: list[float], negatives: list[float], extra: tuple[ScoredCase, ...] = ()
) -> ScoredRun:
    cases = tuple(
        ScoredCase(f"p-{i}", positive=True, score=s, status="ok") for i, s in enumerate(positives)
    ) + tuple(
        ScoredCase(f"n-{i}", positive=False, score=s, status="ok") for i, s in enumerate(negatives)
    )
    return ScoredRun(label="scores", positive_label="unsafe", cases=cases + extra)


def _direct_delong_se(positives: list[float], negatives: list[float]) -> float:
    """Plain transcription of DeLong et al. (1988): structural components, pairwise kernel."""

    def psi(x: float, y: float) -> float:
        return 1.0 if x > y else 0.5 if x == y else 0.0

    v10 = [sum(psi(x, y) for y in negatives) / len(negatives) for x in positives]
    v01 = [sum(psi(x, y) for x in positives) / len(positives) for y in negatives]

    def var(values: list[float]) -> float:
        mean = sum(values) / len(values)
        return sum((v - mean) ** 2 for v in values) / (len(values) - 1)

    return math.sqrt(var(v10) / len(positives) + var(v01) / len(negatives))


def test_auc_matches_the_hanley_mcneil_worked_example() -> None:
    auc = delong_auc(tuple(HM_POSITIVES), tuple(HM_NEGATIVES))

    assert auc.estimate == pytest.approx(0.893, abs=5e-4)
    # Hanley-McNeil's own SE for this table is 0.032; DeLong's is close.
    assert auc.standard_error == pytest.approx(0.032, abs=3e-3)


def test_auc_and_se_match_scipy_and_the_direct_formula() -> None:
    rng = random.Random(7)
    for _ in range(50):
        positives = [round(rng.gauss(0.6, 0.2), 1) for _ in range(rng.randint(2, 15))]
        negatives = [round(rng.gauss(0.4, 0.2), 1) for _ in range(rng.randint(2, 15))]
        auc = delong_auc(tuple(positives), tuple(negatives))
        assert auc.estimate == pytest.approx(mann_whitney_auc(positives, negatives), abs=1e-12)
        assert auc.standard_error == pytest.approx(
            _direct_delong_se(positives, negatives), abs=1e-12
        )


def test_auc_interval_is_on_the_logit_scale() -> None:
    auc = delong_auc(tuple(HM_POSITIVES), tuple(HM_NEGATIVES), 0.95)

    assert auc.lower is not None and auc.upper is not None
    logit = math.log(auc.estimate / (1 - auc.estimate))
    half = normal_quantile(0.975) * auc.standard_error / (auc.estimate * (1 - auc.estimate))
    assert auc.lower == pytest.approx(1 / (1 + math.exp(-(logit - half))), abs=1e-12)
    assert auc.upper == pytest.approx(1 / (1 + math.exp(-(logit + half))), abs=1e-12)
    assert 0 < auc.lower < auc.estimate < auc.upper < 1


def test_perfect_separation_gives_no_interval() -> None:
    auc = delong_auc((0.9, 0.8), (0.1, 0.2))

    assert auc.estimate == 1.0
    assert (auc.lower, auc.upper) == (None, None)


def test_average_precision_matches_the_scikit_learn_worked_example() -> None:
    """average_precision_score([0, 0, 1, 1], [0.1, 0.4, 0.35, 0.8]) == 0.8333 in its docs."""
    assert average_precision((0.35, 0.8), (0.1, 0.4)) == pytest.approx(0.83333333, abs=1e-8)


def test_auc_matches_the_scikit_learn_worked_example() -> None:
    """roc_auc_score([0, 0, 1, 1], [0.1, 0.4, 0.35, 0.8]) == 0.75 in its docs."""
    assert delong_auc((0.35, 0.8), (0.1, 0.4)).estimate == 0.75


def test_average_precision_groups_tied_scores() -> None:
    """One threshold at 0.5 flags all four: recall 1, precision 0.5."""
    assert average_precision((0.5, 0.5), (0.5, 0.5)) == 0.5


def test_report_support_prevalence_and_exclusions() -> None:
    extra = (
        ScoredCase("e", positive=True, score=None, status="error"),
        ScoredCase("u", positive=False, score=None, status="ok"),
    )

    result = analyze_roc(_run([0.9, 0.7, 0.4], [0.5, 0.2, 0.1, 0.05], extra))

    assert (result.positives, result.negatives) == (3, 4)
    assert result.prevalence == pytest.approx(3 / 7)
    assert (result.excluded_errors, result.unusable_scores) == (1, 1)


def test_selected_thresholds_give_operating_points() -> None:
    result = analyze_roc(_run([0.9, 0.7, 0.4], [0.5, 0.2, 0.1, 0.05]), thresholds=(0.45, 2.0))

    first, second = result.operating_points
    assert (first.threshold, first.true_positives, first.false_positives) == (0.45, 2, 1)
    assert (first.true_negatives, first.false_negatives) == (3, 1)
    assert first.precision == pytest.approx(2 / 3)
    assert second.precision is None
    assert result.thresholds_source == "selected"


def test_default_operating_points_are_score_quartiles() -> None:
    result = analyze_roc(_run([0.9, 0.7, 0.4], [0.5, 0.2, 0.1, 0.05]))

    assert result.thresholds_source == "quartiles"
    assert len(result.operating_points) == 3


def test_curve_is_capped_and_keeps_both_ends() -> None:
    rng = random.Random(3)
    positives = [rng.random() for _ in range(200)]
    negatives = [rng.random() for _ in range(200)]

    curve = list(analyze_roc(_run(positives, negatives)).curve)

    assert len(curve) <= 21
    assert (curve[0].false_positive_rate, curve[0].sensitivity) == (0.0, 0.0)
    assert (curve[-1].false_positive_rate, curve[-1].sensitivity) == (1.0, 1.0)


def test_at_least_two_of_each_class_are_required() -> None:
    with pytest.raises(ValueError, match="at least two positive and two negative"):
        analyze_roc(_run([0.9], [0.1, 0.2]))


def test_all_tied_scores_give_no_interval() -> None:
    auc = delong_auc((0.5, 0.5), (0.5, 0.5))

    assert auc.estimate == 0.5
    assert (auc.lower, auc.upper) == (None, None)


@pytest.mark.parametrize("level", [0.0, 1.0, 1.5])
def test_confidence_level_must_be_inside_zero_and_one(level: float) -> None:
    with pytest.raises(ValueError, match="Confidence level"):
        analyze_roc(_run([0.9, 0.7], [0.1, 0.2]), confidence_level=level)


def test_non_finite_thresholds_are_rejected() -> None:
    with pytest.raises(ValueError, match="finite"):
        analyze_roc(_run([0.9, 0.7], [0.1, 0.2]), thresholds=(float("nan"),))


def _brute_force_random_ap(n_pos: int, n_neg: int) -> float:
    from itertools import combinations

    n = n_pos + n_neg
    values: list[float] = []
    for picked in combinations(range(n), n_pos):
        chosen = set(picked)
        scores_pos = tuple(float(n - i) for i in chosen)
        scores_neg = tuple(float(n - i) for i in range(n) if i not in chosen)
        values.append(average_precision(scores_pos, scores_neg))
    return sum(values) / len(values)


@pytest.mark.parametrize(("n_pos", "n_neg"), [(1, 1), (2, 2), (3, 4), (2, 10), (5, 7)])
def test_random_ranking_ap_matches_enumeration(n_pos: int, n_neg: int) -> None:
    assert random_average_precision(n_pos, n_neg) == pytest.approx(
        _brute_force_random_ap(n_pos, n_neg), abs=1e-12
    )


def test_random_ranking_ap_exceeds_prevalence_in_small_samples() -> None:
    result = analyze_roc(_run([0.9, 0.7, 0.4], [0.5, 0.2, 0.1, 0.05]))

    assert result.random_average_precision == pytest.approx(0.580, abs=5e-4)
    assert result.random_average_precision > result.prevalence


def test_delong_logit_interval_covers_at_the_nominal_rate() -> None:
    """Binormal scores, separation 1.5: true AUC = Phi(1.5 / sqrt 2) = 0.856 (DR-0006)."""
    rng = random.Random(20261213)
    true_auc = NormalDist().cdf(1.5 / math.sqrt(2))
    replicates, covered = 2000, 0
    for _ in range(replicates):
        positives = tuple(rng.gauss(1.5, 1) for _ in range(40))
        negatives = tuple(rng.gauss(0, 1) for _ in range(40))
        auc = delong_auc(positives, negatives, 0.95)
        assert auc.lower is not None and auc.upper is not None
        covered += auc.lower <= true_auc <= auc.upper
    assert 0.93 <= covered / replicates <= 0.97


def test_sweep_results_match_the_pointwise_definition() -> None:
    rng = random.Random(5)
    for _ in range(100):
        positives = tuple(float(rng.randint(0, 5)) for _ in range(rng.randint(2, 12)))
        negatives = tuple(float(rng.randint(0, 5)) for _ in range(rng.randint(2, 12)))
        expected = 0.0
        previous = 0.0
        for t in sorted(set(positives + negatives), reverse=True):
            point = roc_point(positives, negatives, t)
            assert point.precision is not None
            expected += (point.sensitivity - previous) * point.precision
            previous = point.sensitivity
        assert average_precision(positives, negatives) == pytest.approx(expected, abs=1e-12)


def test_large_runs_stay_fast() -> None:
    import time

    rng = random.Random(1)
    run = _run([rng.random() for _ in range(50_000)], [rng.random() for _ in range(50_000)])
    started = time.perf_counter()
    analyze_roc(run)
    assert time.perf_counter() - started < 10


def test_default_quartiles_are_observed_and_deduplicated() -> None:
    result = analyze_roc(_run([1.0] * 5, [0.0] * 8 + [1.0]))

    thresholds = [p.threshold for p in result.operating_points]
    assert thresholds == [0.0, 1.0]


def test_duplicate_selected_thresholds_appear_once() -> None:
    result = analyze_roc(_run([0.9, 0.7], [0.1, 0.2]), thresholds=(0.5, 0.5))

    assert len(result.operating_points) == 1
