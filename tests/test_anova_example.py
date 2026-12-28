"""The shipped multi-group mean comparison example gives the numbers its README documents
(DR-0030)."""

from pathlib import Path

import pytest

from evalid.composition import create_anova_service
from evalid.domain.anova import AnovaSetup

EXAMPLES = Path(__file__).parents[1] / "examples" / "anova"


def test_scores_example_detects_a_difference_without_naming_a_group() -> None:
    setup = AnovaSetup(("baseline", "friendly", "structured", "terse"))
    result = create_anova_service().analyze_file(EXAMPLES / "scores.csv", "quality score", setup)
    assert result.units == 200
    assert dict(result.left_out) == {"rows in other groups": 12}
    assert (result.statistic, result.df_within) == pytest.approx((8.242, 104.20), abs=5e-3)
    assert result.p_value == pytest.approx(5.67e-5, abs=5e-7)
    assert (result.eta_squared, result.eta_lower, result.eta_upper) == pytest.approx(
        (0.1918, 0.0773, 0.2902), abs=5e-4
    )
    assert [round(g.mean, 3) for g in result.groups] == [0.732, 0.764, 0.756, 0.648]
    assert [round(g.sd, 3) for g in result.groups] == [0.116, 0.116, 0.069, 0.146]
    assert [round(g.median, 3) for g in result.groups] == [0.730, 0.775, 0.756, 0.634]
    assert result.warnings == ()


def test_pilot_example_detects_nothing_and_says_how_large_it_could_be() -> None:
    setup = AnovaSetup(("round-robin", "skills-based", "load-aware"))
    result = create_anova_service().analyze_file(
        EXAMPLES / "pilot.csv", "minutes to resolution", setup
    )
    assert result.units == 24
    assert (result.statistic, result.df_within) == pytest.approx((3.183, 13.38), abs=5e-3)
    assert result.p_value == pytest.approx(0.0740, abs=5e-5)
    assert result.eta_squared == pytest.approx(0.322, abs=5e-4)
    assert result.eta_lower == 0.0
    assert result.eta_upper == pytest.approx(0.564, abs=5e-4)
    skills = result.groups[1]
    assert (round(skills.mean, 1), round(skills.median, 1)) == (55.0, 47.2)
    assert sum("Only 8 units" in w for w in result.warnings) == 3
    assert any("skills-based" in w and "+1.67" in w for w in result.warnings)
