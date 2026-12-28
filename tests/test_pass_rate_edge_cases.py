"""Edge cases for the Wilson interval, found by mutation testing (DR-0041)."""

import pytest

from evalid.statistics.pass_rate import wilson_interval


@pytest.mark.parametrize(("successes", "trials"), [(-1, 10), (11, 10), (3, 2)])
def test_out_of_range_success_counts_are_refused_before_any_arithmetic(
    successes: int, trials: int
) -> None:
    with pytest.raises(ValueError, match="between zero and the trial count"):
        wilson_interval(successes, trials)


@pytest.mark.parametrize("confidence_level", [0.0, 1.0, 1.5, -0.2])
def test_confidence_level_must_lie_strictly_between_zero_and_one(confidence_level: float) -> None:
    with pytest.raises(ValueError, match="Confidence level must be greater than zero"):
        wilson_interval(5, 10, confidence_level)


def test_zero_successes_gives_a_lower_bound_of_exactly_zero() -> None:
    # The raw formula leaves 1.7e-18 here; a pass rate cannot be shown as above zero.
    interval = wilson_interval(0, 15, 0.5)

    assert interval.lower == 0.0
    assert 0 < interval.upper < 1


@pytest.mark.parametrize(("trials", "confidence_level"), [(3, 0.5), (5, 0.5), (10, 0.5)])
def test_all_successes_gives_an_upper_bound_of_exactly_one(
    trials: int, confidence_level: float
) -> None:
    # The raw formula lands a rounding error off 1.0 for these inputs.
    interval = wilson_interval(trials, trials, confidence_level)

    assert interval.upper == 1.0
    assert 0 < interval.lower < 1
