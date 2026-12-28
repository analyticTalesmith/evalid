"""Edge cases for the mean comparison that mutation testing (DR-0041) showed no other test
pins: bracket expansion in the noncentrality solver, the refusal boundaries, the thresholds
that raise warnings, and the bookkeeping around clusters and averaged repeats."""

from collections.abc import Sequence
from math import sqrt
from statistics import stdev

import pytest

from evalid.domain.means import MeanResult, MeanSetup, Measurement, MeasurementData
from evalid.statistics.means import analyze_means, noncentrality_interval, skewness
from oracles import noncentrality_interval as scipy_noncentrality_interval
from oracles import t_quantile as scipy_t_quantile

NAMES = ("old", "new")
# Varied, unskewed, non-integer values: no warning applies to them at 10 or more units.
SPREAD = [0.52, 1.31, 0.87, 1.64, 1.12, 0.71, 1.48, 0.95, 1.23, 0.64, 1.39, 1.01]


def _paired(first: Sequence[float], second: Sequence[float]) -> MeasurementData:
    rows = [Measurement(f"u{i}", NAMES[0], v) for i, v in enumerate(first)]
    rows += [Measurement(f"u{i}", NAMES[1], v) for i, v in enumerate(second)]
    return MeasurementData("data", "value", tuple(rows))


def _independent(first: Sequence[float], second: Sequence[float]) -> MeasurementData:
    rows = [Measurement(f"a{i}", NAMES[0], v) for i, v in enumerate(first)]
    rows += [Measurement(f"b{i}", NAMES[1], v) for i, v in enumerate(second)]
    return MeasurementData("data", "value", tuple(rows))


def _run_paired(first: Sequence[float], second: Sequence[float]) -> MeanResult:
    return analyze_means(_paired(first, second), MeanSetup(NAMES, "paired"))


def _run_independent(
    first: Sequence[float], second: Sequence[float], confidence: float = 0.95
) -> MeanResult:
    return analyze_means(_independent(first, second), MeanSetup(NAMES, "independent", confidence))


def _shifted(values: Sequence[float], by: float) -> list[float]:
    return [v + by for v in values]


def _mentions(result: MeanResult, text: str) -> list[str]:
    return [w for w in result.warnings if text in w]


# Noncentrality solver ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("t", "df", "confidence"),
    [
        (-100.0, 1, 0.9999),  # the first guess for the lower point is too high
        (100.0, 1, 0.9999),  # the first guess for the upper point is too low
        (-5.0, 1, 0.999999),
        (5.0, 1, 0.999999),
    ],
)
def test_noncentrality_interval_widens_its_search_for_heavy_tails(
    t: float, df: float, confidence: float
) -> None:
    mine = noncentrality_interval(t, df, confidence)
    assert mine == pytest.approx(scipy_noncentrality_interval(t, df, confidence), abs=1e-6)


def test_noncentrality_interval_at_t_zero_is_symmetric() -> None:
    low, high = noncentrality_interval(0.0, 5, 0.95)
    assert (low, high) == pytest.approx(scipy_noncentrality_interval(0.0, 5, 0.95), abs=1e-8)
    assert low == pytest.approx(-high, abs=1e-8)


def test_no_difference_between_the_means_gives_a_symmetric_effect_interval() -> None:
    result = _run_paired([0.0] * 6, [1.0, -1.0, 2.0, -2.0, 3.0, -3.0])
    assert result.difference == 0.0 and result.statistic == 0.0
    assert result.hedges_g == 0.0
    assert result.g_lower < 0 < result.g_upper
    assert result.g_lower == pytest.approx(-result.g_upper, abs=1e-8)
    assert result.lower == pytest.approx(-result.upper)


# Skewness -----------------------------------------------------------------------------------


def test_skewness_is_defined_from_three_values() -> None:
    assert skewness([0.0, 0.0, 3.0]) == pytest.approx(sqrt(3))
    assert skewness([0.0, 0.0, 0.0, 4.0]) == pytest.approx(2.0)
    assert skewness([0.0, 3.0]) is None
    assert skewness([5.0, 5.0, 5.0, 5.0]) is None


def test_three_pairs_with_one_outlying_difference_are_called_skewed() -> None:
    result = _run_paired([2.0, 4.0, 6.0], [2.0, 4.0, 9.0])
    assert len(_mentions(result, "The differences are skewed")) == 1
    assert len(_mentions(result, "Only 3 pairs")) == 1


def test_a_group_with_no_spread_is_not_checked_for_skew() -> None:
    constant = [5.0, 5.0, 5.0, 5.0]
    varied = [1.5, 2.5, 3.5, 4.5]
    assert _run_independent(constant, varied).method == "Welch's t-test"
    assert _run_paired(constant, varied).method == "paired t-test"
    assert _mentions(_run_independent(constant, varied), "skewed") == []


def test_skew_warnings_name_what_is_skewed_on_either_side_of_the_threshold() -> None:
    tail = [1.0, 1.2, 1.1, 1.3, 1.2, 1.1, 1.0, 1.3, 1.2, 1.1, 1.2, 6.0]
    mild = [1.0, 1.2, 1.1, 1.3, 1.2, 1.1, 1.0, 1.3, 1.2, 1.1, 1.2, 1.5]
    mild_skew, tail_skew = skewness(mild), skewness(tail)
    assert mild_skew is not None and 0.5 < mild_skew < 1.0
    assert tail_skew is not None and tail_skew > 1.0
    steady = [1.0 + 0.1 * (i % 5) for i in range(12)]

    skewed = _run_independent(tail, steady)
    assert len(_mentions(skewed, "skewed")) == 1
    assert len(_mentions(skewed, "Group 'old' is skewed")) == 1
    assert _mentions(skewed, "Group 'new' is skewed") == []
    assert _mentions(_run_independent(mild, steady), "skewed") == []

    paired = _run_paired(steady, _shifted(tail, 0.5))
    assert len(_mentions(paired, "The differences are skewed")) == 1
    assert len(_mentions(paired, "Group 'new' is skewed")) == 1
    assert _mentions(paired, "Group 'old' is skewed") == []
    calm = _run_paired(steady, _shifted(mild, 0.5))
    assert _mentions(calm, "skewed") == []


# Refusals -----------------------------------------------------------------------------------


@pytest.mark.parametrize("confidence", [0.0, 1.0, 1.5, -0.1])
def test_a_confidence_level_outside_zero_to_one_is_refused(confidence: float) -> None:
    with pytest.raises(ValueError, match="The confidence level must be between 0 and 1"):
        _run_independent(SPREAD[:6], SPREAD[6:], confidence)


def test_identical_values_in_both_paired_groups_are_refused_not_divided_by() -> None:
    with pytest.raises(ValueError, match="no variation"):
        _run_paired(SPREAD[:6], SPREAD[:6])


def test_a_constant_paired_difference_is_refused() -> None:
    with pytest.raises(ValueError, match="no variation"):
        _run_paired(SPREAD[:6], _shifted(SPREAD[:6], 2.0))


def test_paired_differences_that_vary_only_by_rounding_noise_are_refused() -> None:
    noise = [0.0, 1e-5, -1e-5, 2e-5, -2e-5, 1e-5]
    shift = 1e6
    second = [v + shift + e for v, e in zip(SPREAD[:6], noise, strict=True)]
    with pytest.raises(ValueError, match="no variation"):
        _run_paired(SPREAD[:6], second)


def test_all_zero_independent_groups_are_refused_not_divided_by() -> None:
    with pytest.raises(ValueError, match="no variation"):
        _run_independent([0.0] * 4, [0.0] * 4)


def test_independent_groups_that_vary_only_by_rounding_noise_are_refused() -> None:
    noise = [0.0, 1e-5, -1e-5, 2e-5, -2e-5]
    first = [1e6 + e for e in noise]
    second = [2e6 + e for e in noise]
    with pytest.raises(ValueError, match="no variation"):
        _run_independent(first, second)


# Group summaries and counts -----------------------------------------------------------------


def test_group_summaries_have_the_t_interval_of_their_own_mean() -> None:
    first, second = SPREAD[:2], SPREAD[2:10]
    result = _run_independent(first, second, 0.9)
    for summary, values in zip(result.groups, (first, second), strict=True):
        n = len(values)
        centre = sum(values) / n
        sd = sqrt(sum((v - centre) ** 2 for v in values) / (n - 1))
        margin = scipy_t_quantile(0.95, n - 1) * sd / sqrt(n)
        assert summary.n == n
        assert summary.mean == pytest.approx(centre)
        assert summary.sd == pytest.approx(sd)
        assert summary.lower == pytest.approx(centre - margin, rel=1e-9)
        assert summary.upper == pytest.approx(centre + margin, rel=1e-9)


def test_units_counts_pairs_when_paired_and_every_unit_when_independent() -> None:
    assert _run_paired(SPREAD[:5], _shifted(SPREAD[:5], 0.3)[::-1]).units == 5
    assert _run_independent(SPREAD[:5], SPREAD[5:12]).units == 12


# Notes --------------------------------------------------------------------------------------


def test_the_design_note_says_which_design_was_run() -> None:
    paired = _run_paired(SPREAD[:6], _shifted(SPREAD[:6], 0.1)[::-1])
    independent = _run_independent(SPREAD[:6], SPREAD[6:])
    assert paired.notes[0].startswith("Paired design")
    assert independent.notes[0].startswith("Independent groups")


def _clustered(design_paired: bool, shared: bool) -> MeasurementData:
    first, second = SPREAD[:6], _shifted(SPREAD[:6], 0.1)[::-1]
    rows: list[Measurement] = []
    for i, (a, b) in enumerate(zip(first, second, strict=True)):
        cluster = f"c{i}"
        if design_paired:
            rows += [Measurement(f"u{i}", NAMES[0], a, cluster)]
            rows += [Measurement(f"u{i}", NAMES[1], b, cluster)]
        else:
            rows += [Measurement(f"a{i}", NAMES[0], a, cluster)]
            rows += [Measurement(f"b{i}", NAMES[1], b, cluster if shared else f"d{i}")]
    return MeasurementData("data", "value", tuple(rows))


@pytest.mark.parametrize("design", ["paired", "independent"])
def test_a_cluster_per_unit_is_accepted_and_the_clustering_note_says_so(design: str) -> None:
    paired = design == "paired"
    setup = MeanSetup(NAMES, "paired" if paired else "independent")
    clustered = analyze_means(_clustered(paired, shared=False), setup)
    assert "No cluster holds more than one compared unit." in clustered.notes
    assert not any("declare no clusters" in n for n in clustered.notes)


def test_without_clusters_the_note_says_none_were_declared() -> None:
    result = _run_independent(SPREAD[:6], SPREAD[6:])
    assert any("declare no clusters" in n for n in result.notes)
    assert "No cluster holds more than one compared unit." not in result.notes


def test_two_units_sharing_a_cluster_are_refused() -> None:
    with pytest.raises(ValueError, match="holds 2 compared units"):
        analyze_means(_clustered(False, shared=True), MeanSetup(NAMES, "independent"))


@pytest.mark.parametrize("repeated", [1, 2, 3])
def test_averaged_repeats_are_counted_and_noted(repeated: int) -> None:
    rows = [Measurement(f"a{i}", NAMES[0], v) for i, v in enumerate(SPREAD[:6])]
    rows += [Measurement(f"b{i}", NAMES[1], v) for i, v in enumerate(SPREAD[6:12])]
    rows += [Measurement(f"a{i}", NAMES[0], v + 0.2) for i, v in enumerate(SPREAD[:repeated])]
    result = analyze_means(
        MeasurementData("data", "value", tuple(rows)),
        MeanSetup(NAMES, "independent", average_repeats=True),
    )
    assert result.repeats_averaged == repeated
    assert any(f"{repeated} unit value(s) came from repeated runs" in n for n in result.notes)
    assert result.groups[0].mean == pytest.approx(
        sum(v + (0.1 if i < repeated else 0.0) for i, v in enumerate(SPREAD[:6])) / 6
    )


def test_no_repeats_means_no_averaging_note() -> None:
    result = _run_independent(SPREAD[:6], SPREAD[6:])
    assert result.repeats_averaged == 0
    assert not any("repeated runs" in n for n in result.notes)


# Warning thresholds -------------------------------------------------------------------------


@pytest.mark.parametrize(("pairs", "warned"), [(9, True), (10, False), (11, False)])
def test_few_pairs_warning_stops_at_ten_pairs(pairs: int, warned: bool) -> None:
    first = SPREAD[:pairs]
    second = _shifted(SPREAD[3 : 3 + pairs] + SPREAD[:3], 0.25)[:pairs]
    result = _run_paired(first, second)
    assert bool(_mentions(result, f"Only {pairs} pairs")) is warned
    if not warned:
        assert result.warnings == ()


@pytest.mark.parametrize(("size", "warned"), [(9, True), (10, False), (11, False)])
def test_few_units_warning_stops_at_ten_units_per_group(size: int, warned: bool) -> None:
    result = _run_independent(SPREAD[:size], _shifted(SPREAD[1 : size + 1], 0.25))
    assert bool(_mentions(result, f"Only {size} units in group")) is warned
    if not warned:
        assert result.warnings == ()


def test_few_units_warning_names_only_the_small_group() -> None:
    result = _run_independent(SPREAD[:12], _shifted(SPREAD[:9], 0.25))
    small = _mentions(result, "Only")
    assert len(small) == 1 and "Only 9 units in group 'new'" in small[0]


def _sds_differ(result: MeanResult) -> bool:
    return bool(_mentions(result, "SDs differ"))


def test_sd_warning_needs_a_ratio_above_two_at_any_scale() -> None:
    swing = [-1.0, 1.0] * 5
    # Powers of two scale the SD exactly, so this ratio is exactly 2.
    assert not _sds_differ(_run_independent(swing, [2 * v for v in swing]))
    assert _sds_differ(_run_independent(swing, [2.1 * v for v in swing]))
    assert _sds_differ(_run_independent([2.1 * v for v in swing], swing))
    # Equal SDs are never flagged, whatever their size.
    big = [100 * v for v in swing]
    assert not _sds_differ(_run_independent(big, _shifted(big, 7.0)))
    assert not _sds_differ(_run_independent(swing, _shifted(swing, 0.5)))
    # Small SDs three times apart are flagged.
    small = [0.1 * v for v in swing]
    assert _sds_differ(_run_independent(small, [3 * v for v in small]))


def test_sd_warning_quotes_both_sds_smaller_first() -> None:
    swing = [-1.0, 1.0] * 5
    sd = stdev(swing)
    found = _mentions(_run_independent([3 * v for v in swing], swing), "SDs differ")
    assert f"({sd:.3g} and {3 * sd:.3g})" in found[0]


def test_sd_warning_does_not_apply_to_paired_data() -> None:
    swing = [-1.0, 1.0] * 5
    result = _run_paired(swing, _shifted([3.0 * v for v in swing[::-1]], 1.0))
    assert not _sds_differ(result)


@pytest.mark.parametrize(("top", "warned"), [(7, True), (8, False)])
def test_rating_scale_warning_covers_up_to_seven_levels(top: int, warned: bool) -> None:
    levels = list(range(1, top + 1))
    first = levels + [3, 4, 5]
    second = levels[::-1] + [2, 4, 6]
    result = _run_independent([float(v) for v in first], [float(v) for v in second])
    found = _mentions(result, "rating scale")
    assert bool(found) is warned
    if warned:
        assert "rating scale of 7 levels" in found[0]
