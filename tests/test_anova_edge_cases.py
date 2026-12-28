"""Edge cases for Welch's ANOVA and eta squared that tests on the main paths missed: faults
found by mutation testing (DR-0041)."""

from collections.abc import Sequence

import pytest

from evalid.domain.anova import AnovaSetup
from evalid.domain.means import Measurement, MeasurementData
from evalid.statistics.anova import analyze_anova
from evalid.statistics.means import FEW_UNITS, RATING_LEVELS, SKEWED, skewness

# Three groups of ten non-integer values: symmetric, not skewed, not a rating scale.
SPREAD = [0.1, 0.4, 0.2, 0.5, 0.3, 0.45, 0.15, 0.35, 0.25, 0.3]


def _data(
    groups: Sequence[Sequence[float]], clusters: bool = False, names: Sequence[str] | None = None
) -> MeasurementData:
    labels = list(names) if names is not None else [f"g{i}" for i in range(len(groups))]
    rows = [
        Measurement(f"{label}-{j}", label, value, f"c{label}{j}" if clusters else None)
        for label, values in zip(labels, groups, strict=True)
        for j, value in enumerate(values)
    ]
    return MeasurementData("data", "value", tuple(rows))


def _setup(count: int, confidence: float = 0.95) -> AnovaSetup:
    return AnovaSetup(tuple(f"g{i}" for i in range(count)), confidence)


def _shifted(offset: float) -> list[float]:
    return [v + offset for v in SPREAD]


@pytest.mark.parametrize("confidence", [0.5, 1.0, 1.5, 0.2, -1.0])
def test_confidence_level_must_lie_strictly_between_one_half_and_one(confidence: float) -> None:
    with pytest.raises(ValueError, match="between 0.5 and 1"):
        analyze_anova(_data([SPREAD, _shifted(0.1), _shifted(0.2)]), _setup(3, confidence))


@pytest.mark.parametrize("confidence", [0.51, 0.999])
def test_confidence_levels_just_inside_the_limits_are_accepted(confidence: float) -> None:
    result = analyze_anova(_data([SPREAD, _shifted(0.1), _shifted(0.2)]), _setup(3, confidence))

    assert result.eta_level == pytest.approx(1 - 2 * (1 - confidence))
    assert 0 <= result.eta_lower <= result.eta_upper <= 1


def test_a_group_with_negligible_spread_for_its_size_is_refused_at_any_magnitude() -> None:
    # Relative spread 7e-12 of values near a million: rounding noise, though the absolute
    # spread (7e-6) is large next to the spread of the other groups.
    big = [1e6, 1e6 + 1e-5, 1e6, 1e6 + 1e-5]
    with pytest.raises(ValueError, match="no variation"):
        analyze_anova(_data([SPREAD, _shifted(0.1), big]), _setup(3))


def test_a_group_with_tiny_values_and_real_relative_spread_is_accepted() -> None:
    # Values near 0.001 spread by about 1e-9, a relative spread of 1e-6: real variation.
    small = [0.001, 0.001 + 2e-9, 0.001 + 1e-9, 0.001 + 3e-9]
    result = analyze_anova(_data([SPREAD, _shifted(0.1), small]), _setup(3))

    assert result.groups[2].n == 4


@pytest.mark.parametrize(("relative_spread", "refused"), [(5e-11, True), (4e-10, False)])
def test_the_no_variation_refusal_switches_at_the_rounding_noise_threshold(
    relative_spread: float, refused: bool
) -> None:
    # Two values 1 and 1 + d have standard deviation d / sqrt(2): 3.5e-11 and 2.8e-10.
    pair = [1.0, 1.0 + relative_spread]
    data = _data([SPREAD, _shifted(0.1), pair])
    if refused:
        with pytest.raises(ValueError, match="no variation"):
            analyze_anova(data, _setup(3))
    else:
        assert analyze_anova(data, _setup(3)).groups[2].n == 2


def test_notes_say_whether_the_data_declared_clusters() -> None:
    groups = [SPREAD, _shifted(0.1), _shifted(0.2)]

    declared = analyze_anova(_data(groups, clusters=True), _setup(3))
    undeclared = analyze_anova(_data(groups), _setup(3))

    assert any("No cluster holds more than one compared unit" in n for n in declared.notes)
    assert not any("declare no clusters" in n for n in declared.notes)
    assert any("declare no clusters" in n for n in undeclared.notes)
    assert not any("No cluster holds more than one" in n for n in undeclared.notes)


def test_small_group_warning_applies_below_the_few_units_limit_only() -> None:
    assert FEW_UNITS == 10  # the boundary the groups below straddle
    result = analyze_anova(
        _data([SPREAD, _shifted(0.1)[:9] + [0.33], _shifted(0.2)[:9]]), _setup(3)
    )

    few = [w for w in result.warnings if w.startswith("Only ")]
    assert few == [
        "Only 9 units in group 'g2': too few to check whether its values are roughly normal, "
        "which the test assumes."
    ]


def _skewed_group(skew_target: float) -> list[float]:
    """Nine evenly spread values and one further out, skewness just above skew_target."""
    for tail in [x / 1000 for x in range(80, 3000)]:
        group = [0.01 * i for i in range(9)] + [tail]
        shape = skewness(group)
        assert shape is not None
        if shape >= skew_target:
            return group
    raise AssertionError("no group found")  # pragma: no cover


def test_skewness_warning_applies_above_the_limit_only() -> None:
    assert SKEWED == 1.0  # the boundary the groups below straddle
    below, above = _skewed_group(0.95), _skewed_group(1.05)
    assert 0.9 < (skewness(below) or 0) < SKEWED < (skewness(above) or 0) < 1.1
    base = [SPREAD, _shifted(0.1)]

    plain = analyze_anova(_data([*base, below]), _setup(3))
    skewed = analyze_anova(_data([*base, above]), _setup(3))

    assert not any("skewed" in w for w in plain.warnings)
    assert [w for w in skewed.warnings if "skewed" in w and "'g2'" in w]


def test_values_on_at_most_the_rating_limit_of_levels_look_like_a_rating_scale() -> None:
    levels = list(range(1, RATING_LEVELS + 1))
    groups = [levels * 2, [*levels[1:], 1, *levels[:5]], levels[::-1] + levels[:3]]

    result = analyze_anova(_data(groups), _setup(3))

    assert any(f"rating scale of {RATING_LEVELS} levels" in w for w in result.warnings)


def test_values_on_more_than_the_rating_limit_of_levels_are_not_called_a_rating_scale() -> None:
    levels = list(range(1, RATING_LEVELS + 2))
    groups = [levels * 2, [*levels[1:], 1, *levels[:5]], levels[::-1] + levels[:3]]

    result = analyze_anova(_data(groups), _setup(3))

    assert not any("rating scale" in w for w in result.warnings)


def test_few_non_integer_levels_are_not_a_rating_scale() -> None:
    groups = [
        [0.5, 1.5, 0.5, 1.5, 2.5] * 2,
        [1.5, 2.5, 1.5, 0.5, 2.5] * 2,
        [2.5, 2.5, 0.5, 1.5] * 3,
    ]

    result = analyze_anova(_data(groups), _setup(3))

    assert not any("rating scale" in w or "categorical" in w for w in result.warnings)
