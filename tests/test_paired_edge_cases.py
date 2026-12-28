"""Edge cases for the paired tests and bootstrap, found by mutation testing (DR-0041)."""

import pytest

from evalid.statistics.paired import exact_mcnemar, paired_bootstrap_interval, percentile
from oracles import exact_mcnemar_p_value


def test_mcnemar_difference_is_candidate_pass_rate_minus_baseline_pass_rate() -> None:
    baseline = (True, True, False, False, False)
    candidate = (True, False, True, True, False)

    result = exact_mcnemar(baseline, candidate)

    assert result.pass_rate_difference == pytest.approx(3 / 5 - 2 / 5)
    assert result.baseline_pass_candidate_fail == 1
    assert result.baseline_fail_candidate_pass == 2
    assert result.discordant_count == 3
    assert result.p_value == pytest.approx(exact_mcnemar_p_value([[1, 2], [1, 1]]), abs=1e-12)


def test_mcnemar_difference_is_not_the_discordant_share() -> None:
    # Two flips in opposite directions leave the pass rates equal.
    result = exact_mcnemar((True, False, True, True), (False, True, True, True))

    assert result.pass_rate_difference == 0


@pytest.mark.parametrize("iterations", [0, -3])
def test_bootstrap_needs_at_least_one_iteration(iterations: int) -> None:
    with pytest.raises(ValueError, match="iterations"):
        paired_bootstrap_interval((0.1, 0.2), (0.3, 0.1), iterations=iterations)


def test_bootstrap_accepts_a_single_iteration() -> None:
    interval = paired_bootstrap_interval((0.1, 0.2), (0.3, 0.1), iterations=1)

    assert interval.iterations == 1
    assert interval.lower == interval.upper


@pytest.mark.parametrize("confidence_level", [0.0, 1.0, 1.5, -0.1])
def test_bootstrap_confidence_level_must_lie_strictly_between_zero_and_one(
    confidence_level: float,
) -> None:
    with pytest.raises(ValueError, match="Confidence level"):
        paired_bootstrap_interval((0.1, 0.2), (0.3, 0.1), confidence_level=confidence_level)


def test_bootstrap_records_its_seed_and_is_reproducible_from_it() -> None:
    baseline = (0.1, 0.4, 0.2, 0.9, 0.5, 0.3)
    candidate = (0.3, 0.2, 0.6, 0.9, 0.8, 0.7)

    first = paired_bootstrap_interval(baseline, candidate, iterations=300, seed=11)
    again = paired_bootstrap_interval(baseline, candidate, iterations=300, seed=11)
    other = paired_bootstrap_interval(baseline, candidate, iterations=300, seed=12)

    assert first.seed == 11
    assert first == again
    assert (first.lower, first.upper) != (other.lower, other.upper)
    assert first.mean_difference == pytest.approx(
        sum(new - old for old, new in zip(baseline, candidate, strict=True)) / 6
    )


def test_percentile_interpolates_and_reaches_the_largest_value() -> None:
    assert percentile([0.0, 1.0], 0.5) == 0.5
    assert percentile([1.0, 2.0, 4.0], 0.0) == 1.0
    assert percentile([1.0, 2.0, 4.0], 0.75) == 3.0
    assert percentile([1.0, 2.0, 4.0], 1.0) == 4.0
    assert percentile([7.0], 0.4) == 7.0


@pytest.mark.parametrize("level", [0.95, 0.9875, 0.995833])
@pytest.mark.parametrize("seed", range(6))
def test_paired_t_interval_matches_scipy(level: float, seed: int) -> None:
    """The paired t interval on per-case differences equals SciPy's one-sample t interval
    on those differences (n - 1 degrees of freedom)."""
    import random

    from evalid.statistics.paired import paired_t_interval
    from oracles import paired_test

    draw = random.Random(seed)
    n = draw.randint(20, 80)
    baseline = tuple(draw.randint(0, 4) / 4 for _ in range(n))
    candidate = tuple(draw.randint(0, 4) / 4 for _ in range(n))
    differences = [new - old for old, new in zip(baseline, candidate, strict=True)]
    *_, low, high = paired_test(list(candidate), list(baseline), level)
    interval = paired_t_interval(baseline, candidate, level)
    assert interval.estimate == pytest.approx(sum(differences) / n, abs=1e-12)
    assert interval.lower == pytest.approx(low, abs=1e-9)
    assert interval.upper == pytest.approx(high, abs=1e-9)
    assert interval.confidence_level == level
    assert "paired t interval" in interval.method


def test_paired_t_interval_has_no_width_when_every_case_changed_alike() -> None:
    from evalid.statistics.paired import paired_t_interval

    interval = paired_t_interval((0.0, 0.5, 1.0), (0.25, 0.75, 1.25), 0.95)
    assert interval.lower == interval.upper == pytest.approx(0.25)


def test_paired_t_interval_needs_two_aligned_cases() -> None:
    from evalid.statistics.paired import paired_t_interval

    with pytest.raises(ValueError, match="two aligned"):
        paired_t_interval((1.0,), (0.0,), 0.95)


@pytest.mark.parametrize("seed", range(5))
def test_paired_t_interval_widens_as_confidence_rises(seed: int) -> None:
    """Holm and the graphical procedure need a claim rejected at one level to be rejected at
    every lower level, so the interval must widen with the level."""
    import random

    from evalid.statistics.paired import paired_t_interval

    draw = random.Random(seed)
    baseline = tuple(draw.randint(0, 3) / 3 for _ in range(25))
    candidate = tuple(draw.randint(0, 3) / 3 for _ in range(25))
    levels = [0.5, 0.8, 0.9, 0.95, 0.975, 0.99, 0.995833, 0.999, 0.9999]
    intervals = [paired_t_interval(baseline, candidate, level) for level in levels]
    for narrow, wide in zip(intervals, intervals[1:], strict=False):
        assert wide.lower <= narrow.lower
        assert wide.upper >= narrow.upper
