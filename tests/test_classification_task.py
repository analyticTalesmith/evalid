"""Declared classification tasks: single-run report and paired comparison (US-06, DR-0032)."""

from collections.abc import Sequence
from pathlib import Path

import pytest

import oracles
from evalid.adapters.markdown_classification_report import (
    MarkdownClassificationReportWriter,
)
from evalid.adapters.promptfoo_json import PromptfooClassificationReader
from evalid.cli import main
from evalid.domain.classification import (
    ClassificationCase,
    ClassificationDesign,
    ClassificationRun,
)
from evalid.statistics.classification import (
    classification_summary,
    compare_classification_runs,
)
from promptfoo_fixtures import write_export

BINARY = ClassificationDesign("binary", ("Class1", "Class2"), "Class1")


def _run(pairs: Sequence[tuple[str, str | None]], label: str = "run") -> ClassificationRun:
    return ClassificationRun(
        label,
        None,
        tuple(
            ClassificationCase(f"c{index}", actual, predicted, "ok")
            for index, (actual, predicted) in enumerate(pairs)
        ),
    )


def _caret_run() -> ClassificationRun:
    # caret measuring-performance, section 17.2: Prediction x Reference
    # Class1/Class1 183, Class1/Class2 141, Class2/Class1 13, Class2/Class2 663.
    return _run(
        [("Class1", "Class1")] * 183
        + [("Class2", "Class1")] * 141
        + [("Class1", "Class2")] * 13
        + [("Class2", "Class2")] * 663
    )


# --- declared design -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("task", "classes", "positive", "message"),
    [
        ("binary", ("a", "b"), None, "positive class"),
        ("binary", ("a", "b"), "c", "positive class"),
        ("binary", ("a", "b", "c"), "a", "exactly two classes"),
        ("multiclass", ("a", "b"), None, "--task binary"),
        ("multiclass", ("a", "b", "c"), "a", "no positive class"),
        ("multiclass", ("a", "b", "a"), None, "more than once"),
        ("multiclass", ("a", "b", " "), None, "empty"),
    ],
)
def test_the_design_is_refused_when_it_is_not_a_well_formed_task(
    task: str, classes: tuple[str, ...], positive: str | None, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        ClassificationDesign(task, classes, positive)  # type: ignore[arg-type]


# --- published two-class example: caret ---------------------------------------------


def test_binary_report_matches_carets_printed_confusion_matrix() -> None:
    summary = classification_summary(_caret_run(), BINARY, 0.95)

    assert summary.accuracy.estimate == pytest.approx(0.846)
    assert summary.accuracy.lower == pytest.approx(0.8221, abs=5e-5)
    assert summary.accuracy.upper == pytest.approx(0.8678, abs=5e-5)
    assert summary.no_information_rate == pytest.approx(0.804)
    assert summary.accuracy_above_nir_p == pytest.approx(0.0003424, rel=1e-3)
    assert summary.kappa == pytest.approx(0.6081, abs=5e-5)
    positive = summary.classes[0]
    assert positive.metrics.label == "Class1"
    assert positive.sensitivity.estimate == pytest.approx(0.9337, abs=5e-5)
    assert positive.specificity.estimate == pytest.approx(0.8246, abs=5e-5)
    assert positive.ppv.estimate == pytest.approx(0.5648, abs=5e-5)
    assert positive.npv.estimate == pytest.approx(0.9808, abs=5e-5)
    assert positive.prevalence == pytest.approx(0.1960)
    assert positive.detection_prevalence == pytest.approx(0.3240)
    assert positive.metrics.balanced_accuracy == pytest.approx(0.8792, abs=5e-5)
    assert positive.metrics.f1 == pytest.approx(0.7038, abs=5e-5)


def test_binary_intervals_and_mcc_match_the_oracles() -> None:
    summary = classification_summary(_caret_run(), BINARY, 0.95)
    positive = summary.classes[0]

    assert (positive.sensitivity.lower, positive.sensitivity.upper) == pytest.approx(
        oracles.clopper_pearson(183, 196, 0.95)
    )
    assert (positive.ppv.lower, positive.ppv.upper) == pytest.approx(
        oracles.clopper_pearson(183, 324, 0.95)
    )
    assert summary.accuracy_above_nir_p == pytest.approx(
        oracles.binomial_upper_tail(846, 1000, 0.804)
    )
    kappa, se = oracles.cohens_kappa_and_se([[183, 13], [141, 663]])
    assert summary.kappa == pytest.approx(kappa)
    assert summary.kappa_interval == pytest.approx((kappa - 1.959964 * se, kappa + 1.959964 * se))
    assert summary.mcc == pytest.approx(
        oracles.multiclass_mcc(
            ["Class1"] * 196 + ["Class2"] * 804,
            ["Class1"] * 183 + ["Class2"] * 13 + ["Class1"] * 141 + ["Class2"] * 663,
        )
    )


def test_binary_mcc_matches_scikit_learns_printed_example() -> None:
    # scikit-learn matthews_corrcoef: y_true [+1, +1, +1, -1], y_pred [+1, -1, +1, +1] -> -0.33
    design = ClassificationDesign("binary", ("+1", "-1"), "+1")
    run = _run([("+1", "+1"), ("+1", "-1"), ("+1", "+1"), ("-1", "+1")])

    assert classification_summary(run, design, 0.95).mcc == pytest.approx(-1 / 3)


# --- published multiclass example: scikit-learn -------------------------------------


def test_multiclass_report_matches_scikit_learns_printed_classification_report() -> None:
    # y_true [0, 1, 2, 2, 2], y_pred [0, 0, 2, 2, 1]
    design = ClassificationDesign("multiclass", ("0", "1", "2"), None)
    run = _run([("0", "0"), ("1", "0"), ("2", "2"), ("2", "2"), ("2", "1")])

    summary = classification_summary(run, design, 0.95)

    by_class = {item.metrics.label: item for item in summary.classes}
    assert by_class["0"].ppv.estimate == pytest.approx(0.50)
    assert by_class["0"].sensitivity.estimate == pytest.approx(1.00)
    assert by_class["0"].metrics.f1 == pytest.approx(0.67, abs=0.005)
    assert by_class["1"].ppv.estimate == pytest.approx(0.0)
    assert by_class["2"].ppv.estimate == pytest.approx(1.00)
    assert by_class["2"].sensitivity.estimate == pytest.approx(0.67, abs=0.005)
    assert by_class["2"].metrics.f1 == pytest.approx(0.80)
    assert summary.accuracy.estimate == pytest.approx(0.60)
    assert (summary.macro.ppv, summary.macro.sensitivity, summary.macro.f1) == pytest.approx(
        (0.50, 0.56, 0.49), abs=0.005
    )
    assert (
        summary.weighted.ppv,
        summary.weighted.sensitivity,
        summary.weighted.f1,
    ) == pytest.approx((0.70, 0.60, 0.61), abs=0.005)
    assert summary.mcc == pytest.approx(
        oracles.multiclass_mcc(["0", "1", "2", "2", "2"], ["0", "0", "2", "2", "1"])
    )


def test_undefined_per_class_values_count_as_zero_in_averages_and_are_listed() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)
    run = _run([("a", "a"), ("a", "b"), ("b", "b"), ("b", "a")])

    summary = classification_summary(run, design, 0.95)

    c = next(item for item in summary.classes if item.metrics.label == "c")
    assert c.sensitivity.estimate is None
    assert c.ppv.estimate is None
    assert summary.macro.sensitivity == pytest.approx((0.5 + 0.5 + 0) / 3)
    assert summary.weighted.sensitivity == pytest.approx(0.5)
    assert summary.undefined == (
        "sensitivity of 'c' (no reference cases)",
        "PPV of 'c' (never predicted)",
        "F1 of 'c' (no reference cases and never predicted)",
    )
    # a: PPV 1/2, F1 1/2; b: PPV 1/2, F1 1/2; c: undefined, counted as 0.
    assert (summary.macro.ppv, summary.macro.f1) == pytest.approx((1 / 3, 1 / 3))
    assert (summary.weighted.ppv, summary.weighted.f1) == pytest.approx((0.5, 0.5))


# --- declared classes fix routers and expose invalid output --------------------------


def test_a_declared_class_with_no_reference_cases_is_a_class_not_invalid_output() -> None:
    design = ClassificationDesign("multiclass", ("billing", "sales", "legal"), None)
    run = _run([("billing", "billing"), ("billing", "legal"), ("sales", "sales")])

    summary = classification_summary(run, design, 0.95)

    assert summary.invalid_count == 0
    legal = next(item for item in summary.classes if item.metrics.label == "legal")
    assert legal.metrics.support == 0
    assert legal.metrics.false_positives == 1
    assert summary.confusion_matrix[0] == (1, 0, 1, 0)


def test_invalid_predictions_are_incorrect_and_counted_in_their_own_column() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)
    run = _run([("a", "a"), ("a", "not a class"), ("b", None), ("c", "c")])

    summary = classification_summary(run, design, 0.95)

    assert summary.invalid_count == 2
    assert summary.accuracy.estimate == pytest.approx(0.5)
    assert summary.confusion_matrix == ((1, 0, 0, 1), (0, 0, 0, 1), (0, 0, 1, 0))
    a = next(item for item in summary.classes if item.metrics.label == "a")
    assert a.metrics.false_negatives == 1
    kappa, se = oracles.cohens_kappa_and_se(
        [[1, 0, 0, 1], [0, 0, 0, 1], [0, 0, 1, 0], [0, 0, 0, 0]]
    )
    assert summary.kappa == pytest.approx(kappa)
    assert summary.kappa_interval == pytest.approx((kappa - 1.959964 * se, kappa + 1.959964 * se))
    assert summary.mcc == pytest.approx(
        oracles.multiclass_mcc(["a", "a", "b", "c"], ["a", "INVALID", "INVALID", "c"])
    )


def test_a_reference_label_outside_the_declared_classes_is_refused() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)

    with pytest.raises(ValueError, match="'d'"):
        classification_summary(_run([("a", "a"), ("d", "a")]), design, 0.95)


def test_run_errors_are_excluded_and_counted() -> None:
    run = ClassificationRun(
        "run",
        None,
        (
            ClassificationCase("1", "Class1", "Class1", "ok"),
            ClassificationCase("2", "Class2", None, "error"),
            ClassificationCase("3", "Class2", "Class2", "ok"),
        ),
    )

    summary = classification_summary(run, BINARY, 0.95)

    assert (summary.case_count, summary.error_count, summary.evaluated_count) == (3, 1, 2)
    assert summary.accuracy.estimate == pytest.approx(1.0)


# --- paired comparison ---------------------------------------------------------------


def test_comparison_tests_the_accuracy_difference_with_mcnemar_and_newcombe() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)
    truth = ["a", "b", "c"] * 10
    baseline = _run([(t, t if i % 3 else "a") for i, t in enumerate(truth)], "baseline")
    candidate = _run([(t, t) for t in truth[:-2]] + [(t, "b") for t in truth[-2:]], "candidate")

    result = compare_classification_runs(baseline, candidate, design, 0.95, 200, 3)

    base_correct = [c.actual_label == c.predicted_label for c in baseline.cases]
    cand_correct = [c.actual_label == c.predicted_label for c in candidate.cases]
    table = [
        [sum(b and c for b, c in zip(base_correct, cand_correct, strict=True)),
         sum(b and not c for b, c in zip(base_correct, cand_correct, strict=True))],
        [sum(c and not b for b, c in zip(base_correct, cand_correct, strict=True)),
         sum(not b and not c for b, c in zip(base_correct, cand_correct, strict=True))],
    ]  # fmt: skip
    assert result.accuracy_test.p_value == pytest.approx(oracles.exact_mcnemar_p_value(table))
    both, base_only = table[0]
    cand_only, neither = table[1]
    interval = oracles.newcombe_method_10(both, cand_only, base_only, neither, 0.95)
    assert (result.accuracy_difference.lower, result.accuracy_difference.upper) == pytest.approx(
        interval
    )
    assert result.baseline.accuracy.estimate == pytest.approx(sum(base_correct) / 30)
    assert result.design == design


def test_comparison_refuses_reference_labels_outside_the_design() -> None:
    design = ClassificationDesign("multiclass", ("a", "b", "c"), None)
    run = _run([("a", "a"), ("z", "a")])

    with pytest.raises(ValueError, match="'z'"):
        compare_classification_runs(run, run, design, 0.95, 50, 0)


# --- command line --------------------------------------------------------------------


def _export(path: Path, pairs: list[tuple[str, str]]) -> Path:
    rows: list[dict[str, object]] = [
        {
            "testCase": {
                "metadata": {"case_id": f"c{index}", "actual_label": actual},
                "vars": {"prompt": "PRIVATE_ROUTER_PROMPT_77"},
            },
            "success": actual == predicted,
            "response": {"output": predicted},
        }
        for index, (actual, predicted) in enumerate(pairs)
    ]
    return write_export(path, rows)


def test_cli_report_writes_a_single_run_report_without_model_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = _export(
        tmp_path / "router.json",
        [("billing", "billing"), ("sales", "sales"), ("legal", "SECRET_FREE_TEXT_91"),
         ("technical", "technical"), ("billing", "sales")],
    )  # fmt: skip
    output = tmp_path / "report.md"

    code = main(
        ["classification", "report", "--run", str(run), "--task", "multiclass",
         "--classes", "billing,technical,sales,legal", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    report = output.read_text(encoding="utf-8")
    assert "multiclass" in report
    assert "Invalid predictions" in report
    assert "Macro average" in report
    assert "SECRET_FREE_TEXT_91" not in report
    assert "PRIVATE_ROUTER_PROMPT_77" not in report
    assert "Accuracy" in capsys.readouterr().out


def test_cli_compare_writes_a_paired_report(tmp_path: Path) -> None:
    pairs = [("fraud", "fraud"), ("legit", "legit")] * 5
    baseline = _export(tmp_path / "a.json", pairs)
    candidate = _export(tmp_path / "b.json", pairs[:-1] + [("legit", "fraud")])
    output = tmp_path / "compare.md"

    code = main(
        ["classification", "compare", "--baseline", str(baseline), "--candidate", str(candidate),
         "--task", "binary", "--classes", "fraud,legit", "--positive", "fraud",
         "--bootstrap-iterations", "50", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    report = output.read_text(encoding="utf-8")
    assert "Positive class: fraud" in report
    assert "McNemar" in report
    assert "## Miss-rate bounds" in report


def test_cli_refuses_a_binary_task_without_a_positive_class(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = _export(tmp_path / "r.json", [("a", "a"), ("b", "b")])

    code = main(
        ["classification", "report", "--run", str(run), "--task", "binary", "--classes", "a,b"]
    )

    assert code == 2
    assert "positive class" in capsys.readouterr().err


def test_the_old_command_name_points_to_the_new_one(capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["compare-classification", "--baseline", "a.json", "--candidate", "b.json"])

    assert code == 2
    assert "evalid classification compare" in capsys.readouterr().err


def test_a_comparison_flags_a_test_and_interval_that_disagree() -> None:
    # 31 cases only the candidate gets right, 17 only the baseline: the Newcombe interval
    # just excludes zero while the conservative exact McNemar test does not reject.
    design = ClassificationDesign("binary", ("yes", "no"), "yes")
    truth = ["yes", "no"] * 120
    patterns = [(True, True)] * 191 + [(True, False)] * 17 + [(False, True)] * 31 + [(False, False)]
    flip = {"yes": "no", "no": "yes"}
    baseline = _run(
        [(t, t if b else flip[t]) for t, (b, _) in zip(truth, patterns, strict=True)], "base"
    )
    candidate = _run(
        [(t, t if c else flip[t]) for t, (_, c) in zip(truth, patterns, strict=True)], "cand"
    )

    result = compare_classification_runs(baseline, candidate, design, 0.95, 50, 0)
    report = MarkdownClassificationReportWriter().render_comparison(result)

    assert result.accuracy_difference.lower > 0
    assert result.accuracy_test.p_value > 0.05
    assert "disagree" in report


def test_a_comparison_says_nothing_when_test_and_interval_agree() -> None:
    design = ClassificationDesign("binary", ("yes", "no"), "yes")
    run = _run([("yes", "yes"), ("no", "no"), ("yes", "no"), ("no", "no")])

    result = compare_classification_runs(run, run, design, 0.95, 50, 0)

    assert "disagree" not in MarkdownClassificationReportWriter().render_comparison(result)


def test_a_binary_report_shows_the_negative_class_when_predictions_are_invalid() -> None:
    run = _run([("Class1", "Class1"), ("Class2", "garbled"), ("Class2", "Class2")])

    summary = classification_summary(run, BINARY, 0.95)
    report = MarkdownClassificationReportWriter().render_summary(summary)

    labels = [item.metrics.label for item in summary.classes]
    assert labels == ["Class1", "Class2"]
    negative = summary.classes[1]
    assert negative.sensitivity.estimate == pytest.approx(0.5)
    assert summary.classes[0].specificity.estimate == pytest.approx(1.0)
    assert "negative class's row is shown" in report


def test_a_binary_report_without_invalid_predictions_shows_only_the_positive_class() -> None:
    summary = classification_summary(_caret_run(), BINARY, 0.95)

    assert [item.metrics.label for item in summary.classes] == ["Class1"]


def test_free_form_output_never_enters_the_domain(tmp_path: Path) -> None:
    paragraph = "Here is my reasoning about the request.\nIt mentions PRIVATE_DETAIL_55."
    long_line = "billing " * 40
    run = _export(tmp_path / "r.json", [("billing", paragraph), ("billing", long_line),
                                        ("legal", "legal")])  # fmt: skip

    read = PromptfooClassificationReader().read(run)

    assert [case.predicted_label for case in read.cases] == [None, None, "legal"]
