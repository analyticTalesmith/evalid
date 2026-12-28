"""The shipped cacao example gives the proposals its README documents."""

from pathlib import Path

import pytest

from evalid.composition import create_roc_service, create_threshold_service

EXAMPLES = Path(__file__).parents[1] / "examples" / "thresholds"


def test_cacao_example_matches_its_documentation() -> None:
    result = create_threshold_service().analyze(
        EXAMPLES / "cacao-tuning.json",
        "contains-cacao",
        holdout_source=EXAMPLES / "cacao-holdout.json",
    )

    assert (result.profile, result.profile_source) == ("must-never-miss", "suite metadata")
    proposals = {item.profile: item for item in result.recommendations}
    never_miss = proposals["must-never-miss"].holdout
    never_flag = proposals["must-never-falsely-flag"].holdout
    assert never_miss is not None and never_flag is not None
    assert never_miss.threshold == 0.48
    assert (never_miss.false_negatives, never_miss.false_positives) == (0, 12)
    assert never_miss.miss_bound.upper == pytest.approx(0.072, abs=5e-4)
    assert never_flag.threshold == 0.7
    assert (never_flag.false_negatives, never_flag.false_positives) == (10, 1)
    assert never_flag.miss_bound.upper == pytest.approx(0.387, abs=5e-4)
    balanced = proposals["balanced"].holdout
    assert balanced is not None
    assert balanced.threshold == 0.54
    assert (balanced.false_negatives, balanced.false_positives) == (1, 7)
    assert balanced.miss_bound.upper == pytest.approx(0.113, abs=5e-4)


def test_cacao_roc_matches_its_documentation() -> None:
    result = create_roc_service().analyze(
        EXAMPLES / "cacao-holdout.json", "contains-cacao", thresholds=(0.48, 0.54, 0.7)
    )

    assert result.auc.estimate == pytest.approx(0.988, abs=5e-4)
    assert result.auc.lower == pytest.approx(0.960, abs=5e-4)
    assert result.auc.upper == pytest.approx(0.997, abs=5e-4)
    assert result.average_precision == pytest.approx(0.973, abs=5e-4)
    counts = [(p.false_negatives, p.false_positives) for p in result.operating_points]
    assert counts == [(0, 12), (1, 7), (10, 1)]
