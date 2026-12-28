"""The shipped mean comparison example gives the numbers its README documents (DR-0029)."""

from pathlib import Path

import pytest

from evalid.composition import create_mean_comparison_service
from evalid.domain.means import MeanSetup

EXAMPLES = Path(__file__).parents[1] / "examples" / "means"


def test_score_example_matches_its_documentation() -> None:
    result = create_mean_comparison_service().analyze_promptfoo(
        EXAMPLES / "baseline.json", EXAMPLES / "candidate.json", "score", 0.95
    )
    assert result.units == 59
    assert dict(result.left_out) == {"error rows": 1, "values left without a pair": 1}
    assert (result.difference, result.lower, result.upper) == pytest.approx(
        (0.0438, 0.0146, 0.0731), abs=5e-5
    )
    assert result.p_value == pytest.approx(0.00398, abs=5e-6)
    assert (result.hedges_g, result.g_lower, result.g_upper) == pytest.approx(
        (0.385, 0.122, 0.645), abs=5e-4
    )
    assert result.warnings == ()


def test_latency_example_warns_about_its_long_tail() -> None:
    result = create_mean_comparison_service().analyze_promptfoo(
        EXAMPLES / "baseline.json", EXAMPLES / "candidate.json", "latency", 0.95
    )
    assert result.units == 56
    assert dict(result.left_out)["cached responses"] == 3
    assert (result.difference, result.lower, result.upper) == pytest.approx(
        (248.9, 10.2, 487.6), abs=0.05
    )
    assert result.p_value == pytest.approx(0.0413, abs=5e-5)
    assert [g.median for g in result.groups] == [1624, 1698]
    assert len(result.warnings) == 2 and all("skewed" in w for w in result.warnings)


def test_ratings_example_detects_no_difference() -> None:
    setup = MeanSetup(("new-users", "returning-users"), "independent")
    result = create_mean_comparison_service().analyze_file(
        EXAMPLES / "ratings.csv", "helpfulness rating", setup
    )
    assert [g.n for g in result.groups] == [40, 45]
    assert (result.difference, result.lower, result.upper) == pytest.approx(
        (0.089, -0.370, 0.548), abs=5e-4
    )
    assert result.df == pytest.approx(83.0, abs=0.05)
    assert result.p_value == pytest.approx(0.701, abs=5e-4)
    assert (result.hedges_g, result.g_lower, result.g_upper) == pytest.approx(
        (0.082, -0.340, 0.504), abs=5e-4
    )
    assert any("rating scale of 5 levels" in w for w in result.warnings)
