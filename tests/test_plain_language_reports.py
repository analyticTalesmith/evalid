"""Plain-language readings in the categorical, ANOVA and classification reports (US-37)."""

from pathlib import Path

import pytest

from evalid.adapters.markdown_categorical_report import (
    MarkdownCategoricalReportWriter,
)
from evalid.adapters.markdown_classification_report import (
    MarkdownClassificationReportWriter,
)
from evalid.cli import main
from evalid.domain.categorical import CategoricalSetup, Observation
from evalid.domain.classification import (
    ClassificationCase,
    ClassificationDesign,
    ClassificationRun,
)
from evalid.domain.interpretation import figure, interpret_omnibus, percent
from evalid.statistics.categorical import analyze_categorical
from evalid.statistics.classification import (
    classification_summary,
    compare_classification_runs,
)

EXAMPLES = Path(__file__).parents[1] / "examples"
CLASSES = "billing,technical,sales,legal"


def _section(tmp_path: Path, args: list[str]) -> str:
    output = tmp_path / "report.md"
    assert main([*args, "--output", str(output)]) == 0
    report = output.read_text(encoding="utf-8")
    assert report.count("## In plain language") == 1
    return report.split("## In plain language", 1)[1].split("\n## ", 1)[0]


def test_a_detected_omnibus_difference_says_groups_differ_but_not_which() -> None:
    reading = interpret_omnibus(
        groups="the three prompts",
        quantity="outcome shares",
        detected=True,
        effect="Cramér's V 0.12, 95% interval 0.08 to 0.17; p 0.0135",
        largest=None,
        detail="The cell furthest from no difference is terse × refused.",
    )

    assert reading.verdict == "differs"
    assert reading.headline.startswith("Evidence that the three prompts differ in outcome shares")
    assert "which" in reading.does_not_mean


def test_an_undetected_omnibus_difference_is_never_read_as_no_difference() -> None:
    reading = interpret_omnibus(
        groups="the two groups",
        quantity="outcome shares",
        detected=False,
        effect="p 1",
        largest="Cramér's V could still be as large as 0.35",
        detail="",
    )

    assert reading.verdict == "inconclusive"
    assert "not detected" in reading.headline
    assert "0.35" in reading.means
    assert "not evidence of no difference" in reading.does_not_mean


def test_categorical_report_names_the_cell_that_drives_the_difference(tmp_path: Path) -> None:
    section = _section(
        tmp_path,
        ["categorical", "--data", str(EXAMPLES / "categorical" / "tickets.csv"), "--group",
         "baseline", "--group", "terse", "--group", "friendly"],
    )  # fmt: skip

    assert "**Evidence that the groups differ in outcome shares" in section
    assert "terse gives refused more often (adjusted residual +3.80)" in section
    assert "departs most from what equal groups would give" in section
    assert "the same" not in section.lower()


def test_categorical_pilot_is_inconclusive_and_admits_the_floor(tmp_path: Path) -> None:
    section = _section(
        tmp_path,
        ["categorical", "--data", str(EXAMPLES / "categorical" / "pilot.csv"), "--group",
         "baseline", "--group", "terse"],
    )  # fmt: skip

    assert "**Inconclusive" in section
    assert "too few" in section
    assert "could still be as large" not in section


def test_anova_report_reads_the_omnibus_and_points_to_planned_pairs(tmp_path: Path) -> None:
    section = _section(
        tmp_path,
        ["anova", "--data", str(EXAMPLES / "anova" / "scores.csv"), "--group", "baseline",
         "--group", "friendly", "--group", "structured", "--group", "terse", "--metric",
         "quality score"],
    )  # fmt: skip

    assert "**Evidence that the groups differ in mean quality score" in section
    assert "highest" in section and "lowest" in section
    assert "the same" not in section.lower() and "do not differ" not in section


def test_classification_report_reads_accuracy_against_the_majority_baseline(
    tmp_path: Path,
) -> None:
    section = _section(
        tmp_path,
        ["classification", "report", "--run",
         str(EXAMPLES / "classification" / "router-baseline.json"), "--task", "multiclass",
         "--classes", CLASSES],
    )  # fmt: skip

    assert "Accuracy is 85.0%" in section
    assert "most common class" in section and "40.4%" in section
    assert "misses" in section
    assert "rare class" in section


def test_binary_classification_report_reads_sensitivity_and_specificity(tmp_path: Path) -> None:
    section = _section(
        tmp_path,
        ["classification", "report", "--run", str(EXAMPLES / "classification" / "guardrail.json"),
         "--task", "binary", "--classes", "block,allow", "--positive", "block"],
    )  # fmt: skip

    assert "of block cases" in section and "sensitivity" in section and "specificity" in section


def test_reject_and_open_set_appear_in_the_single_run_reading(tmp_path: Path) -> None:
    section = _section(
        tmp_path,
        ["classification", "report", "--run",
         str(EXAMPLES / "classification" / "router-open-set.json"), "--task", "multiclass",
         "--classes", CLASSES, "--reject-label", "human", "--unknown-label", "out-of-scope"],
    )  # fmt: skip

    assert "coverage" in section and "out-of-scope" in section


def test_classification_comparison_reads_the_accuracy_difference(tmp_path: Path) -> None:
    section = _section(
        tmp_path,
        ["classification", "compare", "--baseline",
         str(EXAMPLES / "classification" / "router-baseline.json"), "--candidate",
         str(EXAMPLES / "classification" / "router-candidate.json"), "--task", "multiclass",
         "--classes", CLASSES],
    )  # fmt: skip

    assert "**Evidence of improvement: candidate is better than baseline on accuracy" in section
    assert "unadjusted" in section


def _compare(tmp_path: Path, *extra: str) -> tuple[int, str]:
    output = tmp_path / "report.md"
    code = main(
        ["classification", "compare", "--baseline",
         str(EXAMPLES / "classification" / "router-candidate.json"), "--candidate",
         str(EXAMPLES / "classification" / "router-baseline.json"), "--task", "multiclass",
         "--classes", CLASSES, *extra, "--output", str(output)]
    )  # fmt: skip
    return code, output.read_text(encoding="utf-8") if code == 0 else ""


def test_without_a_margin_a_decline_is_a_degradation(tmp_path: Path) -> None:
    code, report = _compare(tmp_path)

    assert code == 0
    assert "**Evidence of degradation: candidate is worse than baseline on accuracy" in report


def test_a_margin_wider_than_the_worst_decline_reads_about_the_same(tmp_path: Path) -> None:
    code, report = _compare(tmp_path, "--margin", "0.10")

    assert code == 0
    assert (
        "**About the same: candidate and baseline differ on accuracy by less than the "
        "predeclared margin of 10.0 percentage points" in report
    )
    assert "there is a decline, but smaller than the margin" in report
    assert "**Margin:** 10.0 percentage points" in report


def test_a_margin_narrower_than_the_decline_is_still_a_degradation(tmp_path: Path) -> None:
    code, report = _compare(tmp_path, "--margin", "0.02")

    assert code == 0
    assert "**Evidence of degradation" in report


def test_the_margin_must_be_a_fraction(tmp_path: Path) -> None:
    code, _ = _compare(tmp_path, "--margin", "5")

    assert code == 2


def test_the_cli_prints_the_verdict(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _compare(tmp_path, "--margin", "0.10")

    assert "Verdict: equivalent." in capsys.readouterr().out


# --- review findings ------------------------------------------------------------------

WRITER = MarkdownClassificationReportWriter()


def _plain(report: str) -> str:
    return report.split("## In plain language", 1)[1].split("\n## ", 1)[0]


def _run(pairs: list[tuple[str, str]], label: str = "run") -> ClassificationRun:
    return ClassificationRun(
        label,
        None,
        tuple(ClassificationCase(f"c{i}", a, p, "ok") for i, (a, p) in enumerate(pairs)),
    )


def test_an_interval_the_exact_test_does_not_confirm_reads_borderline() -> None:
    # 5 cases only the candidate gets right, none the reverse: McNemar p = 0.0625, but the
    # Newcombe interval excludes zero.
    design = ClassificationDesign("binary", ("yes", "no"), "yes")
    right = [("yes", "yes")] * 40 + [("no", "no")] * 40
    baseline = _run(right + [("yes", "no")] * 5, "baseline")
    candidate = _run(right + [("yes", "yes")] * 5, "candidate")

    result = compare_classification_runs(baseline, candidate, design, 0.95, 50, 0)
    section = _plain(WRITER.render_comparison(result))

    assert result.accuracy_difference.lower > 0 and result.accuracy_test.p_value > 0.05
    assert "**Borderline:" in section and "does not detect" in section
    assert "Inconclusive" not in section and "adjusting" not in section


def _categorical(table: list[list[int]]) -> str:
    groups, outcomes = ["a", "b", "c"][: len(table)], ["x", "y", "z"][: len(table[0])]
    rows: list[Observation] = []
    for g, counts in zip(groups, table, strict=True):
        for o, count in zip(outcomes, counts, strict=True):
            rows.extend(Observation(f"{g}-{o}-{i}", g, o) for i in range(count))
    result = analyze_categorical("t", tuple(rows), CategoricalSetup(tuple(groups)))
    return _plain(MarkdownCategoricalReportWriter().render(result))


def test_v_interval_agrees_with_a_chi_square_verdict_between_025_and_05() -> None:
    # chi-square p = 0.040: a two-sided 95% interval for V would start at 0; at 90% each end
    # is a one-sided 95% bound, so the interval agrees with the test and is quoted.
    section = _categorical([[30, 70], [44, 56]])

    assert "**Evidence that the groups differ" in section
    assert "Cramér's V's 90% interval is 0.0" in section
    assert "interval is 0.00 to" not in section
    assert "does not agree with the test" not in section


def test_a_v_interval_that_contradicts_the_exact_test_is_not_quoted() -> None:
    # Exact test p = 0.107, not detected; the chi-square-based V interval starts above 0.
    section = _categorical([[0, 2], [5, 1]])

    assert "**Inconclusive" in section
    assert "V's 90% interval" not in section
    assert "could still be as large" not in section
    assert "too few to say how large" in section


def test_two_groups_describe_the_whole_column() -> None:
    section = _categorical([[30, 70], [44, 56]])

    assert "b gives it more often and a less often" in section


def test_the_floor_is_never_presented_as_an_upper_bound() -> None:
    section = _categorical([[4, 4], [4, 4]])

    assert "too few" in section
    assert "0.35" not in section


def test_tied_sensitivities_never_name_one_class_twice() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)
    perfect = _run([(k, k) for k in "abc" for _ in range(5)])

    section = _plain(WRITER.render_summary(classification_summary(perfect, design, 0.95)))

    assert "at the same rate, 100.0%" in section
    assert "misses" not in section


def test_several_classes_tied_for_lowest_are_all_named() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)
    run = _run([("a", "a")] * 4 + [("a", "c")] + [("b", "b")] * 4 + [("b", "c")] + [("c", "c")] * 5)

    section = _plain(WRITER.render_summary(classification_summary(run, design, 0.95)))

    assert "It misses a, b most often" in section


def test_a_run_with_one_referenced_class_says_classes_cannot_be_compared() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)
    run = _run([("a", "a")] * 5 + [("a", "b")])

    section = _plain(WRITER.render_summary(classification_summary(run, design, 0.95)))

    assert "Fewer than two declared classes have reference cases" in section
    assert "**What it means:** \n" not in section


def test_accuracy_below_the_majority_baseline_says_so() -> None:
    design = ClassificationDesign("binary", ("yes", "no"), "yes")
    run = _run([("no", "yes")] * 6 + [("no", "no")] * 1 + [("yes", "yes")] * 3)

    section = _plain(WRITER.render_summary(classification_summary(run, design, 0.95)))

    assert "It scores below that baseline." in section


def test_a_binary_run_without_positive_cases_says_sensitivity_is_not_measured() -> None:
    design = ClassificationDesign("binary", ("yes", "no"), "yes")
    run = _run([("no", "no")] * 5 + [("no", "yes")])

    section = _plain(WRITER.render_summary(classification_summary(run, design, 0.95)))

    assert "There are no yes cases, so sensitivity is not measured." in section


def test_the_case_counts_stay_outside_the_plain_language_section() -> None:
    design = ClassificationDesign("binary", ("yes", "no"), "yes")
    run = _run([("yes", "yes"), ("no", "no"), ("yes", "no")])

    section = _plain(WRITER.render_summary(classification_summary(run, design, 0.95)))

    assert "Run errors" not in section and "Evaluated" not in section


def test_small_effects_are_never_rounded_to_zero() -> None:
    assert figure(0.0042) == "0.004" and figure(0.0) == "0.00" and figure(0.19) == "0.19"
    assert percent(0.0042) == "0.42%" and percent(0.56) == "56%" and percent(0.0) == "0%"
