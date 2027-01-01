"""The repeated-measures example's numbers (DR-0034, DR-0035)."""

from pathlib import Path

import pytest

from evalid.composition import create_repeated_measures_service
from evalid.domain.results_table import RepeatedSetup

EXAMPLE = Path(__file__).parents[1] / "examples" / "repeated-measures"
MODELS = ("opus-5-5", "opus-5-6", "vendor-x", "llama-local")


def test_pass_fail_from_four_exports() -> None:
    result = create_repeated_measures_service().analyze_promptfoo(
        tuple((model, EXAMPLE / f"{model}.json") for model in MODELS),
        "model",
        "pass-fail",
        None,
        RepeatedSetup(("model",), "opus-5-5"),
    )

    assert len(result.cells.cases) == 118
    assert dict(result.cells.left_out) == {"error rows": 2, "cases missing a condition": 2}
    assert result.cochran is not None
    assert result.cochran.statistic == pytest.approx(50.6286, abs=1e-4)
    rows = {pair.second: pair for pair in result.pairwise}
    assert (rows["opus-5-6"].difference, rows["opus-5-6"].adjusted_p) == pytest.approx(
        (0.0593, 0.496), abs=5e-4
    )
    assert (rows["opus-5-6"].lower, rows["opus-5-6"].upper) == pytest.approx(
        (-0.0284, 0.1466), abs=5e-4
    )
    assert rows["vendor-x"].adjusted_p == pytest.approx(0.711, abs=5e-4)
    assert (rows["llama-local"].lower, rows["llama-local"].upper) == pytest.approx(
        (-0.3602, -0.1737), abs=5e-4
    )


def test_an_about_the_same_reading_carries_the_several_pairs_caution(tmp_path: Path) -> None:
    service = create_repeated_measures_service()
    setup = RepeatedSetup(("model",), "opus-5-5", better="higher", margin=0.05)
    result = service.analyze_csv(EXAMPLE / "quality.csv", "number", "rubric score", setup)
    service.write_report(result, tmp_path / "report.md")

    report = (tmp_path / "report.md").read_text("utf-8")
    assert "About the same: opus-5-6 and opus-5-5" in report
    assert "'Not worse' and 'about the same' readings use each pair's unadjusted" in report


def test_rubric_score_from_the_csv() -> None:
    result = create_repeated_measures_service().analyze_csv(
        EXAMPLE / "quality.csv", "number", "rubric score", RepeatedSetup(("model",), "opus-5-5")
    )

    anova = result.anova
    assert anova is not None and result.friedman is not None
    assert (anova.statistic, anova.df_denominator) == pytest.approx((58.3348, 357), abs=1e-4)
    assert anova.gg_epsilon == pytest.approx(0.979, abs=5e-4)
    assert anova.generalized_eta_squared == pytest.approx(0.102, abs=5e-4)
    assert result.friedman.kendall_w == pytest.approx(0.274, abs=5e-4)
    rows = {pair.second: pair for pair in result.pairwise}
    assert (rows["opus-5-6"].lower, rows["opus-5-6"].upper) == pytest.approx(
        (-0.0107, 0.0289), abs=5e-4
    )
    assert rows["opus-5-6"].adjusted_p == pytest.approx(0.365, abs=5e-4)
    assert rows["vendor-x"].adjusted_p == pytest.approx(0.0377, abs=5e-4)
    assert rows["llama-local"].difference == pytest.approx(-0.1118, abs=5e-4)
