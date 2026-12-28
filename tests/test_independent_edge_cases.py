"""Edge cases for the independent-groups pass-rate comparison that tests on the main paths
missed: faults found by mutation testing (DR-0041)."""

from fractions import Fraction
from math import inf, sqrt

import pytest

from evalid.statistics.independent import (
    fisher_exact_two_sided,
    newcombe_independent_difference,
    score_ratio_interval,
    score_ratio_statistic,
)
from oracles import normal_quantile, score_ratio_test_statistic, wilson_bounds


@pytest.mark.parametrize(
    ("x1", "n1", "x2", "n2"), [(0, 1, 1, 1), (1, 1, 0, 1), (0, 1, 2, 3), (1, 5, 4, 5), (3, 3, 3, 3)]
)
def test_fisher_p_value_is_a_probability_despite_rounding(
    x1: int, n1: int, x2: int, n2: int
) -> None:
    # The unclamped sum of table probabilities rounds to just over 1 for the first four.
    assert fisher_exact_two_sided(x1, n1, x2, n2) <= 1.0


def test_fisher_p_value_is_exactly_one_when_every_table_is_as_likely() -> None:
    assert fisher_exact_two_sided(0, 1, 1, 1) == pytest.approx(1.0, abs=1e-15)


@pytest.mark.parametrize("confidence_level", [0.8, 0.9, 0.99])
@pytest.mark.parametrize(
    ("x1", "n1", "x2", "n2"), [(12, 40, 25, 45), (56, 70, 48, 80), (0, 10, 7, 12)]
)
def test_newcombe_difference_honours_the_confidence_level(
    x1: int, n1: int, x2: int, n2: int, confidence_level: float
) -> None:
    """Newcombe (1998) method 10 for independent samples, from the two Wilson intervals."""
    low1, high1 = wilson_bounds(x1, n1, confidence_level)
    low2, high2 = wilson_bounds(x2, n2, confidence_level)
    p1, p2 = x1 / n1, x2 / n2
    expected = (
        p1 - p2 - sqrt((p1 - low1) ** 2 + (high2 - p2) ** 2),
        p1 - p2 + sqrt((high1 - p1) ** 2 + (p2 - low2) ** 2),
    )

    interval = newcombe_independent_difference(x1, n1, x2, n2, confidence_level)

    assert (interval.lower, interval.upper) == pytest.approx(expected, abs=1e-9)
    assert interval.confidence_level == confidence_level


def test_newcombe_difference_labels_its_method_and_default_level() -> None:
    interval = newcombe_independent_difference(12, 40, 25, 45)

    assert interval.confidence_level == 0.95
    assert interval.method == "Newcombe hybrid score (independent groups)"


@pytest.mark.parametrize("confidence_level", [0.8, 0.9, 0.99])
@pytest.mark.parametrize(("x1", "n1", "x2", "n2"), [(12, 40, 25, 45), (5, 5, 3, 9), (0, 10, 7, 12)])
def test_score_ratio_bounds_honour_the_confidence_level(
    x1: int, n1: int, x2: int, n2: int, confidence_level: float
) -> None:
    interval = score_ratio_interval(x1, n1, x2, n2, confidence_level)
    critical = normal_quantile(0.5 + confidence_level / 2)

    assert interval is not None
    assert interval.confidence_level == confidence_level
    assert interval.method == "Miettinen-Nurminen score"
    # Each bound solves the score equation, checked with statsmodels' statistic.
    if x1:
        assert score_ratio_test_statistic(x1, n1, x2, n2, interval.lower) == pytest.approx(critical)
    assert score_ratio_test_statistic(x1, n1, x2, n2, interval.upper) == pytest.approx(-critical)


def test_score_ratio_interval_reaches_a_very_large_upper_bound() -> None:
    """One pass against a rare reference: the upper limit lies far beyond the estimate."""
    interval = score_ratio_interval(30, 30, 1, 1000, 0.95)

    assert interval is not None
    assert interval.estimate == pytest.approx(1000.0)
    assert interval.upper > 1000 * 5
    assert score_ratio_test_statistic(30, 30, 1, 1000, interval.upper) == pytest.approx(
        -normal_quantile(0.975)
    )


def _exact_score_statistic(x1: int, n1: int, x2: int, n2: int, ratio: float) -> float:
    """The Miettinen-Nurminen statistic with the restricted rates found in rational arithmetic
    (the square root alone is taken in floating point)."""
    r, everyone = Fraction(ratio), n1 + n2
    a, b, c = everyone * r, -(n1 * r + x1 + n2 + x2 * r), Fraction(x1 + x2)
    discriminant = max(b * b - 4 * a * c, Fraction(0))
    rate2 = (-b - Fraction(sqrt(discriminant))) / (2 * a)
    rate1 = r * rate2
    variance = (
        (rate1 * (1 - rate1) / n1 + r**2 * rate2 * (1 - rate2) / n2) * everyone / (everyone - 1)
    )
    return float((x1 / n1 - ratio * x2 / n2) / sqrt(variance))


@pytest.mark.parametrize(
    ("x1", "n1", "x2", "n2", "ratio"),
    [(1, 1, 9, 10, 1.1), (5, 5, 5, 6, 1.1), (2, 2, 8, 9, 1.1), (8, 8, 2, 3, 1.1)],
)
def test_score_statistic_is_right_where_the_restricted_rates_have_a_double_root(
    x1: int, n1: int, x2: int, n2: int, ratio: float
) -> None:
    """One group passes every case and the ratio sits where the quadratic has equal roots, so
    float rounding can push its discriminant just below zero (statsmodels returns nan here);
    the statistic must still be the one found with exact arithmetic."""
    assert score_ratio_statistic(x1, n1, x2, n2, ratio) == pytest.approx(
        _exact_score_statistic(x1, n1, x2, n2, ratio), rel=1e-6
    )


def test_score_statistic_at_ratio_zero_is_infinite_when_the_first_group_passes() -> None:
    assert score_ratio_statistic(3, 10, 4, 10, 0.0) == inf
    assert score_ratio_statistic(10, 10, 4, 10, 0.0) == inf


def test_score_statistic_at_ratio_zero_is_zero_when_the_first_group_never_passes() -> None:
    assert score_ratio_statistic(0, 10, 4, 10, 0.0) == 0.0


def test_score_statistic_at_an_enormous_ratio_is_minus_infinity() -> None:
    assert score_ratio_statistic(3, 10, 4, 10, 1e154) == -inf


def test_score_statistic_is_zero_when_both_groups_pass_everything_at_ratio_one() -> None:
    assert score_ratio_statistic(10, 10, 10, 10, 1.0) == 0.0
