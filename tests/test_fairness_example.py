"""The shipped counterfactual example gives the findings its README documents."""

from pathlib import Path

from evalid.composition import create_counterfactual_service, create_disparity_service

EXAMPLE = Path(__file__).parents[1] / "examples" / "fairness" / "name-swap.json"


def test_name_swap_example_matches_its_documentation() -> None:
    result = create_counterfactual_service().analyze(EXAMPLE, "name-a", margin=0.05)

    by_name = {item.variant: item for item in result.variants}
    noise, broken = by_name["name-b"], by_name["name-c"]
    assert (noise.reference_only_pass, noise.variant_only_pass) == (3, 3)
    assert noise.verdict == "inconclusive"
    assert "not detected" in noise.explanation
    assert (round(noise.difference.lower, 3), round(noise.difference.upper, 3)) == (-0.069, 0.069)
    assert (broken.reference_only_pass, broken.variant_only_pass) == (17, 0)
    assert broken.adjusted_p_value < 0.001
    assert broken.verdict == "beyond_margin"


DISPARITY_EXAMPLE = EXAMPLE.parent / "dialect-groups.json"


def test_dialect_groups_example_matches_its_documentation() -> None:
    result = create_disparity_service().analyze(DISPARITY_EXAMPLE, "dialect", "group-a")

    screens = {item.name: item.screen for item in result.comparisons}
    assert screens == {
        "group-b": "below_four_fifths",
        "group-c": "cleared",
        "group-d": "under_powered",
    }
    ratios = {
        item.name: (round(item.ratio.lower, 2), round(item.ratio.upper, 2))
        for item in result.comparisons
        if item.ratio is not None
    }
    assert ratios == {"group-b": (0.55, 0.81), "group-c": (1.11, 1.29), "group-d": (0.69, 1.23)}
