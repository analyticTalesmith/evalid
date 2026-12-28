"""US-43: subgroup outcome rates, gaps and ratios against a declared reference group."""

import pytest

from evalid.domain.disparity import SubgroupCase, SubgroupRun
from evalid.domain.evaluation import ResultStatus
from evalid.statistics.disparity import analyze_disparity
from oracles import fisher_exact_p_value, holm_adjusted, wilson_bounds


def _run(groups: dict[str | None, tuple[int, int]], errors: int = 0) -> SubgroupRun:
    """groups maps subgroup -> (passes, cases)."""
    cases: list[SubgroupCase] = []
    for name, (passes, total) in groups.items():
        for index in range(total):
            status: ResultStatus = "pass" if index < passes else "fail"
            cases.append(SubgroupCase(f"{name}-{index}", name, status))
    cases += [SubgroupCase(f"error-{index}", "north", "error") for index in range(errors)]
    return SubgroupRun(label="disparity", attribute="region", cases=tuple(cases))


GROUPS: dict[str | None, tuple[int, int]] = {
    "north": (160, 200),  # reference, 80%
    "south": (27, 50),  # 54%: well below four-fifths
    "east": (190, 200),  # 95%: cleared
    "west": (9, 12),  # 75% of a small group: under-powered, not cleared
}


def test_a_small_group_with_a_high_rate_is_not_cleared() -> None:
    """10/12 = 83% against 80%: the estimate clears 0.8 but the interval does not."""
    result = analyze_disparity(_run({"north": (160, 200), "small": (10, 12)}), reference="north")

    assert result.comparisons[0].screen == "under_powered"


def test_each_subgroup_has_count_rate_and_wilson_interval() -> None:
    result = analyze_disparity(_run(GROUPS), reference="north")

    assert result.reference.name == "north"
    south = next(item for item in result.comparisons if item.name == "south")
    assert south.summary.pass_rate.trials == 50
    assert south.summary.pass_rate.successes == 27
    lower, upper = wilson_bounds(27, 50, 0.95)
    assert (south.summary.pass_rate.lower, south.summary.pass_rate.upper) == pytest.approx(
        (lower, upper), abs=1e-9
    )


def test_gap_and_ratio_against_the_reference() -> None:
    result = analyze_disparity(_run(GROUPS), reference="north")

    south = next(item for item in result.comparisons if item.name == "south")
    assert south.difference.estimate == pytest.approx(0.54 - 0.80)
    assert south.ratio is not None
    assert south.ratio.estimate == pytest.approx(0.54 / 0.80)
    assert south.ratio.lower < south.ratio.estimate < south.ratio.upper


def test_p_values_are_fisher_exact_and_holm_adjusted_across_subgroups() -> None:
    result = analyze_disparity(_run(GROUPS), reference="north")

    raw = [item.p_value for item in result.comparisons]
    for item in result.comparisons:
        passes, total = GROUPS[item.name]
        assert item.p_value == pytest.approx(
            fisher_exact_p_value([[passes, total - passes], [160, 40]]), rel=1e-9
        )
    assert [item.adjusted_p_value for item in result.comparisons] == pytest.approx(
        holm_adjusted(raw)
    )
    assert result.adjustment == "Holm"


def test_four_fifths_screen_flags_clears_and_marks_small_groups_under_powered() -> None:
    result = analyze_disparity(_run(GROUPS), reference="north")

    screens = {item.name: item.screen for item in result.comparisons}
    assert screens == {
        "south": "below_four_fifths",
        "east": "cleared",
        "west": "under_powered",
    }
    west = next(item for item in result.comparisons if item.name == "west")
    assert "under-powered" in west.explanation
    south = next(item for item in result.comparisons if item.name == "south")
    assert "screening heuristic" in south.explanation
    assert "not a legal or statistical determination" in south.explanation


def test_cleared_is_not_described_as_no_disparity() -> None:
    result = analyze_disparity(_run(GROUPS), reference="north")

    east = next(item for item in result.comparisons if item.name == "east")
    assert "This is not evidence of no disparity." in east.explanation
    assert "other outcomes" not in east.explanation


def test_cleared_with_a_significant_gap_says_a_gap_exists() -> None:
    result = analyze_disparity(_run({"ref": (9500, 10000), "big": (8000, 10000)}), reference="ref")

    (big,) = result.comparisons
    assert big.screen == "cleared"
    assert "a real gap exists" in big.explanation


def test_large_group_just_above_the_threshold_is_not_cleared_not_under_powered() -> None:
    result = analyze_disparity(_run({"ref": (900, 1000), "big": (730, 1000)}), reference="ref")

    (big,) = result.comparisons
    assert big.screen == "not_cleared"
    assert "under-powered" not in big.explanation


def test_ratio_exactly_at_four_fifths_counts_as_at_or_above() -> None:
    result = analyze_disparity(_run({"ref": (100, 100), "g": (80, 100)}), reference="ref")

    (group,) = result.comparisons
    assert group.ratio_estimate == pytest.approx(0.8)
    assert group.screen != "below_four_fifths"


def test_tiny_flagged_group_notes_its_interval_reaches_the_threshold() -> None:
    result = analyze_disparity(_run({"ref": (160, 200), "tiny": (1, 2)}), reference="ref")

    (tiny,) = result.comparisons
    assert tiny.screen == "below_four_fifths"
    assert "do not confirm that the ratio is below four-fifths" in tiny.explanation


def test_zero_passes_is_flagged_with_an_interval_from_zero() -> None:
    result = analyze_disparity(_run({"north": (40, 50), "south": (0, 8)}), reference="north")

    (south,) = result.comparisons
    assert south.ratio is not None
    assert south.ratio.lower == 0.0
    assert south.ratio_estimate == 0.0
    assert south.screen == "below_four_fifths"


def test_reference_with_no_passes_cannot_screen() -> None:
    result = analyze_disparity(_run({"north": (0, 20), "south": (5, 20)}), reference="north")

    (south,) = result.comparisons
    assert south.ratio_estimate is None
    assert south.screen == "not_applicable"
    assert "undefined" in south.explanation


def test_unlabelled_cases_and_errors_are_excluded_and_counted() -> None:
    groups = dict(GROUPS)
    groups[None] = (3, 5)
    result = analyze_disparity(_run(groups, errors=4), reference="north")

    assert result.unlabelled_cases == 5
    assert result.reference.errors == 4
    assert result.reference.pass_rate.trials == 200


def test_unknown_reference_lists_the_subgroups() -> None:
    with pytest.raises(ValueError, match="'east', 'north', 'south', 'west'"):
        analyze_disparity(_run(GROUPS), reference="central")


def test_one_subgroup_cannot_be_compared() -> None:
    with pytest.raises(ValueError, match="at least two subgroups"):
        analyze_disparity(_run({"north": (5, 10)}), reference="north")


def test_a_subgroup_with_only_errors_is_rejected() -> None:
    run = _run({"north": (5, 10)})
    run = SubgroupRun(
        label=run.label,
        attribute=run.attribute,
        cases=(*run.cases, SubgroupCase("s-0", "south", "error")),
    )

    with pytest.raises(ValueError, match="'south' has no cases"):
        analyze_disparity(run, reference="north")
