"""The interaction example's numbers (DR-0036)."""

from pathlib import Path

import pytest

from evalid.adapters.results_csv import CsvResultsReader
from evalid.domain.interaction import EffectTest
from evalid.domain.results_table import RepeatedSetup
from evalid.statistics.interaction import analyze_interaction

SCORES = Path(__file__).parents[1] / "examples" / "interaction" / "scores.csv"


def test_the_skill_helps_less_on_the_new_model() -> None:
    table = CsvResultsReader().read(SCORES, ("model", "asset"), "number", "rubric score")

    result = analyze_interaction(table, RepeatedSetup(("model", "asset"), None))

    interaction = result.effects[2]
    assert isinstance(interaction, EffectTest)
    assert (interaction.statistic, interaction.p_value) == pytest.approx((6.834, 0.0103), abs=5e-4)
    assert result.interaction_detected
    contrast = result.contrast
    assert contrast is not None
    assert (contrast.estimate, contrast.lower, contrast.upper) == pytest.approx(
        (-0.03765, -0.06623, -0.00907), abs=5e-5
    )
    on_old, on_new = result.simple_effects
    assert (on_old.difference, on_old.lower, on_old.upper) == pytest.approx(
        (0.06927, 0.05229, 0.08625), abs=5e-5
    )
    assert (on_new.difference, on_new.adjusted_p) == pytest.approx((0.03162, 0.00622), abs=5e-5)
    assert [value for row in result.means for value in row] == pytest.approx(
        [0.6724, 0.7417, 0.6935, 0.7251], abs=5e-5
    )
