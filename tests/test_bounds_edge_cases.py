"""Edge cases for the failure-rate bounds and binomial tails that tests on the main paths
missed: faults found by mutation testing (DR-0041)."""

import pytest

from evalid.statistics.bounds import (
    binomial_upper_tail,
    clopper_pearson_interval,
    failure_rate_upper_bound,
)
from oracles import clopper_pearson


@pytest.mark.parametrize("confidence_level", [0.0, 1.0, 1.5, -0.2])
def test_bound_refuses_a_confidence_level_outside_zero_and_one(confidence_level: float) -> None:
    with pytest.raises(ValueError, match="[Cc]onfidence level"):
        failure_rate_upper_bound(2, 20, confidence_level)


@pytest.mark.parametrize("confidence_level", [0.001, 0.999])
def test_bound_accepts_confidence_levels_just_inside_zero_and_one(confidence_level: float) -> None:
    bound = failure_rate_upper_bound(2, 20, confidence_level)

    assert 2 / 20 <= bound.upper <= 1.0


def test_bound_at_almost_certain_confidence_is_finite_and_at_most_one() -> None:
    bound = failure_rate_upper_bound(1, 2, 1 - 2**-52)

    assert bound.upper == pytest.approx(1.0, abs=1e-12)
    assert bound.upper <= 1.0


@pytest.mark.parametrize("confidence_level", [0.8, 0.9, 0.95, 0.99])
@pytest.mark.parametrize(
    ("successes", "trials"), [(0, 5), (1, 5), (1, 40), (4, 5), (5, 5), (7, 20), (19, 20)]
)
def test_two_sided_interval_matches_the_exact_beta_interval(
    successes: int, trials: int, confidence_level: float
) -> None:
    lower, upper = clopper_pearson_interval(successes, trials, confidence_level)

    expected = clopper_pearson(successes, trials, confidence_level)
    assert (lower, upper) == pytest.approx(expected, abs=1e-9)


def test_two_sided_interval_is_closed_at_the_extremes() -> None:
    assert clopper_pearson_interval(0, 12, 0.95)[0] == 0.0
    assert clopper_pearson_interval(12, 12, 0.95)[1] == 1.0
    assert clopper_pearson_interval(1, 12, 0.95)[0] > 0.0


@pytest.mark.parametrize(
    ("successes", "trials", "probability"),
    [(0, 10, 0.0), (0, 10, 0.3), (0, 10, 1.0), (-2, 10, 0.5), (0, 0, 0.5)],
)
def test_upper_tail_of_zero_or_fewer_successes_is_certain(
    successes: int, trials: int, probability: float
) -> None:
    assert binomial_upper_tail(successes, trials, probability) == 1.0


def test_upper_tail_counts_the_observed_count_itself() -> None:
    # P(X >= 1) = 1 - 0.5**4, not P(X >= 2).
    assert binomial_upper_tail(1, 4, 0.5) == pytest.approx(1 - 0.5**4)
    assert binomial_upper_tail(4, 4, 0.5) == pytest.approx(0.5**4)


def test_upper_tail_at_degenerate_probabilities() -> None:
    assert binomial_upper_tail(3, 10, 0.0) == 0.0
    assert binomial_upper_tail(3, 10, 1.0) == 1.0
    assert binomial_upper_tail(10, 10, 1.0) == 1.0


@pytest.mark.parametrize("successes", [1, 2, 5])
def test_upper_tail_never_exceeds_one_despite_rounding(successes: int) -> None:
    # The log-space sum of every term rounds to 1.0000000000000004 here before clamping.
    assert binomial_upper_tail(successes, 14, 0.99) <= 1.0
