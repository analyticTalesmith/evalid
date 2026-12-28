"""Reference checks for the rung-1 core against independent implementations (DR-0006).

Oracles: statsmodels ``proportion_confint(method="wilson")`` for Wilson intervals and
statsmodels ``mcnemar(exact=True)`` for the exact McNemar test. The paired bootstrap has
no deterministic oracle with the same random stream, so it is checked against the normal
approximation it converges to.
"""

from math import sqrt
from statistics import NormalDist, mean, stdev

import pytest

from evalid.statistics.paired import exact_mcnemar, paired_bootstrap_interval
from evalid.statistics.pass_rate import wilson_interval
from oracles import exact_mcnemar_p_value, wilson_bounds

TOLERANCE = 1e-9


@pytest.mark.parametrize("confidence_level", [0.80, 0.90, 0.95, 0.99])
@pytest.mark.parametrize(
    ("successes", "trials"),
    [(0, 1), (1, 1), (0, 12), (8, 12), (12, 12), (1, 50), (25, 50), (49, 50), (137, 400)],
)
def test_wilson_matches_statsmodels(successes: int, trials: int, confidence_level: float) -> None:
    expected_lower, expected_upper = wilson_bounds(successes, trials, confidence_level)

    interval = wilson_interval(successes, trials, confidence_level)

    assert interval.lower == pytest.approx(expected_lower, abs=TOLERANCE)
    assert interval.upper == pytest.approx(expected_upper, abs=TOLERANCE)


def _paired_outcomes(
    both: int, baseline_only: int, candidate_only: int, neither: int
) -> tuple[tuple[bool, ...], tuple[bool, ...]]:
    baseline = (True,) * both + (True,) * baseline_only + (False,) * candidate_only
    candidate = (True,) * both + (False,) * baseline_only + (True,) * candidate_only
    return baseline + (False,) * neither, candidate + (False,) * neither


@pytest.mark.parametrize(
    ("baseline_only", "candidate_only"),
    [(0, 0), (1, 2), (0, 5), (3, 3), (2, 9), (10, 25), (40, 41)],
)
def test_exact_mcnemar_matches_statsmodels(baseline_only: int, candidate_only: int) -> None:
    baseline, candidate = _paired_outcomes(5, baseline_only, candidate_only, 4)
    expected_p_value = exact_mcnemar_p_value([[5, baseline_only], [candidate_only, 4]])

    result = exact_mcnemar(baseline, candidate)

    assert result.p_value == pytest.approx(expected_p_value, abs=TOLERANCE)
    assert result.baseline_pass_candidate_fail == baseline_only
    assert result.baseline_fail_candidate_pass == candidate_only


def test_paired_bootstrap_converges_to_normal_interval_for_large_samples() -> None:
    baseline = tuple(float(index % 7) for index in range(400))
    candidate = tuple(value + (0.5 if index % 3 else -0.25) for index, value in enumerate(baseline))
    differences = [new - old for old, new in zip(baseline, candidate, strict=True)]
    z_score = NormalDist().inv_cdf(0.975)
    half_width = z_score * stdev(differences) / sqrt(len(differences))

    interval = paired_bootstrap_interval(baseline, candidate, iterations=4_000, seed=7)

    assert interval.mean_difference == pytest.approx(mean(differences), abs=TOLERANCE)
    assert interval.lower == pytest.approx(mean(differences) - half_width, abs=half_width * 0.1)
    assert interval.upper == pytest.approx(mean(differences) + half_width, abs=half_width * 0.1)
