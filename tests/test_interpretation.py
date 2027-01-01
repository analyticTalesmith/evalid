"""Plain-language interpretation of a comparison (US-37)."""

from pathlib import Path

import pytest

from evalid.cli import main
from evalid.domain.interpretation import (
    Better,
    Difference,
    PlainLanguage,
    interpret_difference,
    interpret_effect_change,
)


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _read(
    estimate: float,
    lower: float,
    upper: float,
    better: Better | None = "higher",
    margin: float | None = None,
    detected: bool | None = None,
    undefined: bool = False,
) -> PlainLanguage:
    return interpret_difference(
        Difference("candidate", "baseline", "score", estimate, lower, upper, 0.95),
        better=better,
        margin=margin,
        detected=detected,
        fmt=_fmt,
        undefined=undefined,
    )


def test_a_test_that_detects_while_the_interval_includes_zero_is_borderline() -> None:
    reading = _read(0.05, -0.01, 0.09, detected=True)

    assert reading.verdict == "borderline"
    assert "not detected" not in reading.headline
    assert "still includes no change" in reading.headline


def test_an_undefined_test_is_not_read_as_an_improvement() -> None:
    reading = _read(0.10, 0.10, 0.10, undefined=True)

    assert reading.verdict == "undefined"
    assert "Not tested" in reading.headline and "improvement" not in reading.headline


def test_not_worse_never_prints_a_negative_loss() -> None:
    reading = _read(0.05, 0.01, 0.09, margin=0.03, detected=False)

    assert reading.verdict == "non_inferior"
    assert "is no worse than" in reading.headline
    assert "-0.01 worse" not in reading.headline


def test_an_interaction_contrast_is_read_as_a_change_in_the_effect_not_a_loss() -> None:
    reading = interpret_effect_change(
        Difference("new", "old", "the effect of skill on mean score", -0.04, -0.07, -0.01, 0.95),
        detected=True,
        fmt=_fmt,
    )

    assert reading.verdict == "differs"
    assert reading.headline.startswith("The effect differs: the effect of skill on mean score is")
    assert "smaller on new than on old" in reading.headline
    assert "degradation" not in reading.headline and "worse" not in reading.headline


def test_an_interval_above_zero_is_an_improvement_when_higher_is_better() -> None:
    reading = _read(0.10, 0.04, 0.16)

    assert reading.verdict == "improved"
    assert "better" in reading.headline
    assert "0.04" in reading.headline and "0.16" in reading.headline


def test_lower_is_better_reverses_the_reading() -> None:
    assert _read(-30.0, -50.0, -10.0, better="lower").verdict == "improved"
    assert _read(30.0, 10.0, 50.0, better="lower").verdict == "regressed"


def test_an_interval_spanning_zero_is_inconclusive_and_never_no_effect() -> None:
    reading = _read(0.01, -0.03, 0.05)

    assert reading.verdict == "inconclusive"
    text = " ".join((reading.headline, reading.means, reading.does_not_mean)).lower()
    assert "not evidence of no" in text
    assert "0.03 worse" in text and "0.05 better" in text
    assert "no effect" not in text.replace("not evidence of no effect", "")
    assert "the same" not in text


def test_a_margin_allows_a_not_worse_reading() -> None:
    reading = _read(0.01, -0.02, 0.08, margin=0.05)

    assert reading.verdict == "non_inferior"
    assert "0.05" in reading.headline
    assert "not show" in reading.does_not_mean and "better" in reading.does_not_mean


def test_an_interval_inside_the_margin_both_ways_reads_as_equivalent() -> None:
    reading = _read(0.01, -0.02, 0.04, margin=0.05)

    assert reading.verdict == "equivalent"
    assert reading.headline.startswith("About the same")
    assert "0.05" in reading.headline
    assert "exactly the same" in reading.does_not_mean
    assert _read(0.01, -0.02, 0.05, margin=0.05).verdict == "non_inferior"
    assert _read(0.02, 0.01, 0.04, margin=0.05).verdict == "improved"
    assert _read(-0.02, -0.04, -0.01, margin=0.05).verdict == "equivalent"
    assert "there is a decline" in _read(-0.02, -0.04, -0.01, margin=0.05).headline


def test_a_margin_for_lower_is_better_bounds_the_increase() -> None:
    assert _read(5.0, -40.0, 20.0, better="lower", margin=30.0).verdict == "non_inferior"
    assert _read(5.0, -10.0, 20.0, better="lower", margin=30.0).verdict == "equivalent"
    assert _read(5.0, -10.0, 40.0, better="lower", margin=30.0).verdict == "inconclusive"


def test_an_adjusted_test_overrides_an_unadjusted_interval_that_excludes_zero() -> None:
    reading = _read(0.05, 0.01, 0.09, detected=False)

    assert reading.verdict == "inconclusive"
    assert "adjust" in reading.does_not_mean


def test_an_undeclared_direction_describes_higher_or_lower_without_judging() -> None:
    reading = _read(0.5, 0.2, 0.8, better=None)

    assert reading.verdict == "higher"
    assert "better" not in reading.headline and "worse" not in reading.headline
    assert "--better" in reading.does_not_mean


@pytest.mark.parametrize(
    ("estimate", "lower", "upper", "verdict"),
    [
        (0.1, 0.05, 0.15, "improved"),
        (-0.1, -0.15, -0.05, "regressed"),
        (0.0, -0.1, 0.1, "inconclusive"),
    ],
)
def test_every_reading_says_what_it_means_and_does_not_mean(
    estimate: float, lower: float, upper: float, verdict: str
) -> None:
    reading = _read(estimate, lower, upper)

    assert reading.verdict == verdict
    assert reading.means and reading.does_not_mean
    assert "these cases" in reading.does_not_mean or "cases like these" in reading.does_not_mean


# --- in the reports ------------------------------------------------------------------

EXAMPLES = Path(__file__).parents[1] / "examples"


def _report(tmp_path: Path, args: list[str]) -> str:
    output = tmp_path / "report.md"
    assert main([*args, "--output", str(output)]) == 0
    return output.read_text(encoding="utf-8")


def test_latency_reads_lower_as_better_in_the_means_report(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        ["means", "--baseline", str(EXAMPLES / "means" / "baseline.json"), "--candidate",
         str(EXAMPLES / "means" / "candidate.json"), "--metric", "latency"],
    )  # fmt: skip

    section = report.split("## In plain language", 1)[1].split("## Result", 1)[0]
    assert "Evidence of degradation: candidate is worse than baseline" in section
    assert "What it does not mean" in section and "About this method" in section


def test_a_csv_value_without_a_direction_is_not_judged(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        ["means", "--data", str(EXAMPLES / "means" / "ratings.csv"), "--group", "new-users",
         "--group", "returning-users", "--design", "independent"],
    )  # fmt: skip

    section = report.split("## In plain language", 1)[1].split("## Result", 1)[0]
    assert "--better" in section
    assert "better than" not in section and "worse than" not in section


def test_a_margin_gives_a_not_worse_reading_for_the_new_model(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        ["repeated-measures", "--data", str(EXAMPLES / "repeated-measures" / "quality.csv"),
         "--factor", "model", "--outcome", "number", "--metric", "rubric score",
         "--reference", "opus-5-5", "--better", "higher", "--margin", "0.02"],
    )  # fmt: skip

    section = report.split("## In plain language", 1)[1].split("## Result", 1)[0]
    assert "Not worse by more than the margin: opus-5-6" in section
    assert "Evidence of degradation: llama-local" in section


def test_the_interaction_report_reads_the_change_in_the_skills_effect(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        ["repeated-measures", "--data", str(EXAMPLES / "interaction" / "scores.csv"),
         "--factor", "model", "--factor", "asset", "--outcome", "number", "--metric",
         "rubric score", "--better", "higher"],
    )  # fmt: skip

    section = report.split("## In plain language", 1)[1].split("## Result", 1)[0]
    assert (
        "The effect differs: the effect of skill instead of no-skill on mean rubric score is "
        "0.03765 smaller on opus-5-6 than on opus-5-5"
    ) in section
    assert "degradation" not in section
    assert "not themselves a test that the effect differs" in section
    assert "Evidence of improvement: skill on opus-5-6" in section


def test_a_pass_rate_cannot_be_declared_lower_is_better(tmp_path: Path) -> None:
    code = main(
        ["repeated-measures", "--data", str(EXAMPLES / "repeated-measures" / "quality.csv"),
         "--factor", "model", "--outcome", "pass-fail", "--better", "lower"]
    )  # fmt: skip

    assert code == 2
