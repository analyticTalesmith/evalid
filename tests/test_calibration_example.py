"""The shipped calibration example gives the numbers its README documents (DR-0027)."""

from pathlib import Path

import pytest

from evalid.composition import create_calibration_service

EXAMPLE = Path(__file__).parents[1] / "examples" / "calibration" / "judge-probabilities.json"


def test_calibration_example_matches_its_documentation() -> None:
    result = create_calibration_service().analyze(EXAMPLE, "correct", "probability", 10, 0.95)
    assert (result.cases, result.positives) == (400, 252)
    assert (result.errors, result.unusable, result.out_of_scale) == (2, 2, 1)
    assert result.brier.value == pytest.approx(0.2212, abs=5e-5)
    assert result.log_loss.value == pytest.approx(0.6562, abs=5e-5)
    assert result.brier_skill == pytest.approx(0.051, abs=5e-4)
    cox = result.cox
    assert cox is not None
    assert (cox.slope, cox.slope_lower, cox.slope_upper) == pytest.approx(
        (0.507, 0.350, 0.663), abs=5e-4
    )
    assert cox.large == pytest.approx(0.481, abs=5e-4)
    assert result.spiegelhalter_z == pytest.approx(5.21, abs=5e-3)
    assert result.auc.estimate == pytest.approx(0.710, abs=5e-4)
    assert (result.bins[0].count, result.bins[-1].count) == (22, 42)
    assert result.bins[0].observed == pytest.approx(0.409, abs=5e-4)
    assert result.bins[-1].observed == pytest.approx(0.833, abs=5e-4)
