"""Local Markdown reports for a declared binary or multiclass classification task (DR-0032)."""

from dataclasses import replace
from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import code_span, escape_cell, write_report
from evalid.adapters.report_text import failure_bound_sentence
from evalid.domain.analysis import (
    ClassEstimates,
    ClassificationComparisonResult,
    ClassificationSummary,
    RateDifference,
    RateEstimate,
)
from evalid.domain.classification import ClassificationDesign
from evalid.domain.interpretation import (
    Difference,
    PlainLanguage,
    confidence_text,
    interpret_classifier,
    interpret_difference,
    interpret_split,
)

_ABOUT_REPORT = (
    "Accuracy is the share of cases classified correctly, with an exact interval; it is "
    "compared with always predicting the most common class by an exact one-sided binomial "
    "test. Sensitivity is the share of a class's cases the classifier finds. It assumes the "
    "cases are independent and like those the classifier will meet."
)

INVALID_COLUMN = "Invalid prediction"


class MarkdownClassificationReportWriter:
    def write_summary(self, summary: ClassificationSummary, destination: Path) -> None:
        _write(destination, self.render_summary(summary))

    def write(self, result: ClassificationComparisonResult, destination: Path) -> None:
        _write(destination, self.render_comparison(result))

    def render_summary(self, summary: ClassificationSummary) -> str:
        lines = [
            f"# Classification report: {_cell(summary.label)}",
            "",
            *_design_lines(summary.design),
            "",
            *_count_lines(summary),
            "",
            *plain_language_lines([summary_reading(summary)], _ABOUT_REPORT),
            "",
            *_overall_lines(summary),
            "",
            "## Confusion matrix",
            "",
            *_matrix_lines(summary),
            "",
            *_class_lines(summary),
        ]
        if summary.design.task == "multiclass":
            lines.extend(["", *_average_lines(summary)])
        if summary.reject is not None:
            lines.extend(["", *_reject_lines([summary], summary.confidence_level)])
        if summary.open_set is not None:
            lines.extend(["", *_open_set_lines([summary], summary.confidence_level)])
        lines.extend(["", *_method_lines(summary)])
        return "\n".join(lines) + "\n"

    def render_comparison(self, result: ClassificationComparisonResult) -> str:
        level = f"{confidence_text(result.confidence_level)}"
        test = result.accuracy_test
        interval = result.accuracy_difference
        lines = [
            "# Classification comparison",
            "",
            *_design_lines(result.design),
            "",
            f"- **Baseline:** {_cell(result.baseline.label)}",
            f"- **Candidate:** {_cell(result.candidate.label)}",
            f"- **Cases both runs evaluated:** {result.paired_count}",
            f"- **Margin:** {_margin_text(result.decision.margin)}",
            f"- **Cases excluded because either run errored:** {result.excluded_error_pairs}",
            (
                f"- **Invalid predictions:** baseline {result.baseline.invalid_count}, "
                f"candidate {result.candidate.invalid_count} (counted as incorrect)"
            ),
            "",
            *_comparison_reading(result),
            "## Accuracy",
            "",
            "| Run | Correct | Accuracy | " + level + " interval |",
            "|---|---:|---:|---:|",
            _accuracy_row("Baseline", result.baseline.accuracy),
            _accuracy_row("Candidate", result.candidate.accuracy),
            "",
            (
                f"Difference (candidate minus baseline): {interval.estimate:+.1%}, {level} "
                f"interval [{interval.lower:+.1%}, {interval.upper:+.1%}] (Newcombe paired "
                f"score interval). Exact McNemar test: p = {test.p_value:.4g}, from "
                f"{test.baseline_fail_candidate_pass} cases only the candidate got right and "
                f"{test.baseline_pass_candidate_fail} only the baseline got right."
            ),
            "",
            *_disagreement_lines(result),
            "## Agreement beyond chance",
            "",
            "| Run | Cohen's kappa | " + level + " interval | MCC |",
            "|---|---:|---:|---:|",
            _agreement_row("Baseline", result.baseline),
            _agreement_row("Candidate", result.candidate),
            "",
            "## Confusion matrices",
            "",
            f"### Baseline: {_cell(result.baseline.label)}",
            "",
            *_matrix_lines(result.baseline),
            "",
            f"### Candidate: {_cell(result.candidate.label)}",
            "",
            *_matrix_lines(result.candidate),
            "",
            *_class_lines(result.baseline, "## Class measures: baseline"),
            "",
            *_class_lines(result.candidate, "## Class measures: candidate"),
            "",
            "## Paired rate differences by class",
            "",
            (
                "Candidate minus baseline. Each class is treated as positive and every other "
                "class as negative; intervals resample case pairs within the class's reference "
                f"cases (sensitivity) or the other cases (false-positive rate), "
                f"{result.bootstrap_iterations:,} iterations, seed {result.seed}."
            ),
            "",
            "| Class | Measure | Cases | Baseline | Candidate | Difference | Interval |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
        for item in result.classes:
            lines.append(_difference_row(item.label, "Sensitivity", item.sensitivity))
            lines.append(_difference_row(item.label, "False-positive rate", item.false_alarm_rate))
        if result.design.task == "multiclass":
            lines.extend(
                [
                    "",
                    "## Averages",
                    "",
                    "| Run | Macro F1 | Weighted F1 | Macro sensitivity | Macro PPV |",
                    "|---|---:|---:|---:|---:|",
                    _average_row("Baseline", result.baseline),
                    _average_row("Candidate", result.candidate),
                ]
            )
        pair = [result.baseline, result.candidate]
        if result.baseline.reject is not None:
            lines.extend(["", *_reject_lines(pair, result.confidence_level)])
        if result.baseline.open_set is not None:
            lines.extend(["", *_open_set_lines(pair, result.confidence_level)])
        lines.extend(
            [
                "",
                "## Miss-rate bounds (candidate)",
                "",
                "Upper bound on how often the candidate misses each class, from its reference "
                "cases.",
                "",
                *(
                    f"- {_cell(item.label)}: "
                    + failure_bound_sentence(
                        item.candidate_miss_bound, "reference cases were missed"
                    )
                    for item in result.classes
                    if item.candidate_miss_bound is not None
                ),
                "",
                "## Method and limits",
                "",
                "- Both runs are measured on the cases both evaluated, so they share a "
                "denominator. If run errors are systematic, the remaining cases may be biased.",
                "- An invalid prediction (output that is not a declared class, reject label or "
                "unknown label) is incorrect and counted in its own column; its text is not "
                "written to this report.",
                "- Kappa and MCC are reported for each run; no test of their difference is "
                "made. The intervals describe sampling of cases, not representativeness, "
                "validity or fairness.",
                "",
            ]
        )
        return "\n".join(lines)


def summary_reading(summary: ClassificationSummary) -> PlainLanguage:
    """The plain-language reading of one classifier run."""
    return interpret_classifier(summary, 1 - summary.confidence_level)


def comparison_reading(result: ClassificationComparisonResult) -> PlainLanguage:
    """The plain-language reading of two runs compared on the same cases."""
    interval = result.accuracy_difference
    difference = Difference(
        "candidate", "baseline", "accuracy", interval.estimate, interval.lower, interval.upper,
        result.confidence_level,
    )  # fmt: skip
    test_detects = result.accuracy_test.p_value < 1 - result.confidence_level
    excludes_zero = interval.lower > 0 or interval.upper < 0
    if test_detects != excludes_zero:
        reading = interpret_split(
            difference,
            test_detects=test_detects,
            test=f"the exact McNemar test (p {result.accuracy_test.p_value:.3g})",
            fmt=_points,
        )
    else:
        reading = interpret_difference(
            difference, better="higher", margin=result.decision.margin, detected=None, fmt=_points
        )
    return replace(reading, means=f"{reading.means} {_per_class_sentence(result)}")


def _comparison_reading(result: ClassificationComparisonResult) -> list[str]:
    about = (
        "Two runs are compared on the same cases. The reading comes from Newcombe's interval "
        "for the paired accuracy difference, against the margin when one was declared, the "
        "same rule `compare` applies to a pass rate; when the exact McNemar test (from the "
        "cases one run got right and the other wrong) points the other way, the "
        "reading is borderline, while the verdict printed by the command still follows the "
        "interval. It assumes the cases are independent."
    )
    return plain_language_lines([comparison_reading(result)], about)


def _points(value: float) -> str:
    return f"{value * 100:.1f} percentage points"


def _per_class_sentence(result: ClassificationComparisonResult) -> str:
    fewer = [i.label for i in result.classes if _side(i.sensitivity) < 0]
    more = [i.label for i in result.classes if _side(i.sensitivity) > 0]
    changes = [
        *([f"finds more {', '.join(more)} cases"] if more else []),
        *([f"finds fewer {', '.join(fewer)} cases"] if fewer else []),
    ]
    if not changes:
        return "Per class, no class's sensitivity clearly changed."
    return (
        f"Per class, the candidate {' and '.join(changes)} than the baseline (paired intervals "
        "that exclude no change, unadjusted for the number of classes: places to look, not "
        "confirmed changes)."
    )


def _margin_text(margin: float | None) -> str:
    if margin is None:
        return "not declared, so no 'not worse' reading is possible"
    return f"{margin * 100:.1f} percentage points of accuracy, declared for this run"


def _side(difference: RateDifference) -> int:
    interval = difference.interval
    if interval is None:
        return 0
    if interval.upper < 0:
        return -1
    return 1 if interval.lower > 0 else 0


def _disagreement_lines(result: ClassificationComparisonResult) -> list[str]:
    """Say so when the conservative exact test and the interval point different ways."""
    interval = result.accuracy_difference
    excludes_zero = interval.lower > 0 or interval.upper < 0
    rejects = result.accuracy_test.p_value < 1 - result.confidence_level
    if excludes_zero == rejects:
        return []
    return [
        "The interval and the test disagree here. The exact McNemar test is conservative "
        "(Fagerland, Lydersen and Laake 2013), so near the boundary it can fail to reject while "
        "the interval excludes zero, or the reverse. Treat the difference as borderline.",
        "",
    ]


def _write(destination: Path, text: str) -> None:
    write_report(destination, text)


def _design_lines(design: ClassificationDesign) -> list[str]:
    classes = ", ".join(_cell(name) for name in design.classes)
    if design.task == "binary":
        lines = [
            f"- **Task:** binary classification. Positive class: {_cell(design.positive or '')}",
            f"- **Classes:** {classes}",
        ]
    else:
        lines = [
            f"- **Task:** multiclass classification ({len(design.classes)} classes, one per case)",
            f"- **Classes:** {classes}",
        ]
    if design.reject_label is not None:
        lines.append(
            f"- **Reject label:** {_cell(design.reject_label)} (the classifier abstained; never "
            "correct)"
        )
    if design.unknown_label is not None:
        lines.append(
            f"- **Unknown label:** {_cell(design.unknown_label)} (the case belongs to none of "
            "the classes; correct when the reference is also unknown)"
        )
    return lines


def _count_lines(summary: ClassificationSummary) -> list[str]:
    return [
        f"- **Cases:** {summary.case_count}",
        f"- **Run errors (excluded):** {summary.error_count}",
        f"- **Evaluated:** {summary.evaluated_count}",
        (
            f"- **Invalid predictions:** {summary.invalid_count} (output that is not a "
            "declared class, reject label or unknown label; counted as incorrect, text not "
            "shown)"
        ),
    ]


def _overall_lines(summary: ClassificationSummary) -> list[str]:
    level = f"{confidence_text(summary.confidence_level)}"
    kappa_interval = (
        f"[{summary.kappa_interval[0]:.3f}, {summary.kappa_interval[1]:.3f}]"
        if summary.kappa_interval is not None
        else "n/a"
    )
    return [
        "## Overall",
        "",
        f"| Measure | Estimate | {level} interval |",
        "|---|---:|---:|",
        f"| Accuracy | {_rate_text(summary.accuracy)} | {_interval(summary.accuracy)} |",
        (
            "| No-information rate (share of the most prevalent reference label) | "
            f"{summary.no_information_rate:.1%} | |"
        ),
        f"| P(accuracy > no-information rate), exact | {summary.accuracy_above_nir_p:.4g} | |",
        f"| Cohen's kappa | {_number(summary.kappa)} | {kappa_interval} |",
        f"| Matthews correlation coefficient (MCC) | {_number(summary.mcc)} | not computed |",
    ]


def _matrix_lines(summary: ClassificationSummary) -> list[str]:
    columns = (*summary.design.prediction_labels, INVALID_COLUMN)
    lines = [
        "Rows are reference labels; columns are predicted labels.",
        "",
        "| Reference \\ Predicted | " + " | ".join(_cell(name) for name in columns) + " |",
        "|---|" + "---:|" * len(columns),
    ]
    for name, row in zip(summary.design.reference_labels, summary.confusion_matrix, strict=True):
        lines.append(f"| {_cell(name)} | " + " | ".join(str(count) for count in row) + " |")
    return lines


def _class_lines(summary: ClassificationSummary, heading: str = "") -> list[str]:
    level = f"{confidence_text(summary.confidence_level)}"
    heading = heading or (
        "## Positive class" if summary.design.task == "binary" else "## By class (one-vs-rest)"
    )
    if summary.design.task == "multiclass":
        intro = "Each class is treated as positive and every other class as negative."
    elif len(summary.classes) == 1:
        intro = "Measures for the positive class; the other class is negative."
    else:
        intro = (
            "The positive class first. The negative class's row is shown because there are "
            "invalid predictions: one-vs-rest counts an invalid output on a negative case as a "
            "true negative for the positive class, so the positive class's specificity does not "
            "reveal it, while the negative class's sensitivity does."
        )
    lines = [
        heading,
        "",
        intro + f" Intervals are exact (Clopper-Pearson), {level}.",
        "",
        "| Class | Prevalence | Detection prevalence | Sensitivity | Specificity | PPV | NPV |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    lines.extend(_rates_row(item) for item in summary.classes)
    lines.extend(
        [
            "",
            "| Class | TP | FP | TN | FN | F1 | Balanced accuracy | d′ | c |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    lines.extend(_counts_row(item) for item in summary.classes)
    return lines


def _average_lines(summary: ClassificationSummary) -> list[str]:
    lines = [
        "## Averages over the declared classes",
        "",
        "| Average | Sensitivity | PPV | F1 |",
        "|---|---:|---:|---:|",
        (
            f"| Macro average | {summary.macro.sensitivity:.1%} | {summary.macro.ppv:.1%} | "
            f"{summary.macro.f1:.3f} |"
        ),
        (
            f"| Weighted average (by reference count) | {summary.weighted.sensitivity:.1%} | "
            f"{summary.weighted.ppv:.1%} | {summary.weighted.f1:.3f} |"
        ),
        "",
        "A per-class value with a zero denominator counts as 0 in both averages, as "
        "scikit-learn does with `zero_division=0`."
        + (
            " Undefined here: " + "; ".join(_cell(note) for note in summary.undefined) + "."
            if summary.undefined
            else " None was undefined."
        ),
    ]
    if summary.invalid_count == 0:
        lines.append(
            "The micro average of sensitivity, PPV and F1 equals the accuracy for a "
            "single-label task with no invalid predictions."
        )
    return lines


def _run_names(summaries: list[ClassificationSummary]) -> list[str]:
    return ["This run"] if len(summaries) == 1 else ["Baseline", "Candidate"]


def _reject_lines(summaries: list[ClassificationSummary], confidence_level: float) -> list[str]:
    design = summaries[0].design
    level = f"{confidence_text(confidence_level)}"
    lines = [
        "## Reject option",
        "",
        f"A prediction of {code_span(design.reject_label or '')} means the classifier abstained "
        "(DR-0033). Coverage is the share of cases it answered; selective accuracy is its "
        "accuracy on those. Accuracy over all cases equals coverage times selective accuracy, "
        f"so read them together. Intervals are exact, {level}.",
        "",
        "| Run | Coverage | Selective accuracy | Rejected, by reference class |",
        "|---|---:|---:|---|",
    ]
    for name, summary in zip(_run_names(summaries), summaries, strict=True):
        reject = summary.reject
        assert reject is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
        by_class = ", ".join(f"{_cell(label)} {count}" for label, count in reject.rejected_by_class)
        lines.append(
            f"| {name} | {_rate_text(reject.coverage)} {_interval(reject.coverage)} | "
            f"{_rate_text(reject.selective_accuracy)} {_interval(reject.selective_accuracy)} | "
            f"{by_class} |"
        )
    return lines


def _open_set_lines(summaries: list[ClassificationSummary], confidence_level: float) -> list[str]:
    design = summaries[0].design
    level = f"{confidence_text(confidence_level)}"
    lines = [
        "## Open set",
        "",
        f"A reference of {code_span(design.unknown_label or '')} means the case belongs to none "
        "of the declared classes (DR-0033). Unknown detection treats those cases as positive: "
        "sensitivity is the share caught, specificity the share of in-scope cases not turned "
        "away. Known-class accuracy is the accuracy on cases with a declared class. Intervals "
        f"are exact, {level}.",
        "",
        "| Run | Unknown detection: sensitivity | Specificity | PPV | Known-class accuracy |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, summary in zip(_run_names(summaries), summaries, strict=True):
        open_set = summary.open_set
        assert open_set is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
        rates = (
            open_set.detection,
            open_set.specificity,
            open_set.detection_ppv,
            open_set.known_accuracy,
        )
        lines.append(
            f"| {name} | "
            + " | ".join(f"{_rate_text(rate)} {_interval(rate)}" for rate in rates)
            + " |"
        )
    return lines


def _label_method_lines(design: ClassificationDesign) -> list[str]:
    lines: list[str] = []
    if design.reject_label is not None:
        lines.append(
            "- A rejection is never correct: it is a category of its own in kappa and MCC, and a "
            "false negative for its reference class in the per-class rows."
        )
    if design.unknown_label is not None:
        lines.append(
            "- The unknown label is a category in kappa, MCC and the no-information rate, and is "
            "reported through unknown detection; the per-class rows and averages cover the "
            "declared classes only. If one label serves both as a hand-off and as an "
            "out-of-scope answer, it is read here as a claim that the case is out of scope."
        )
    return lines


def _method_lines(summary: ClassificationSummary) -> list[str]:
    return [
        "## Method and limits",
        "",
        "- Accuracy and every per-class rate have an exact (Clopper-Pearson) interval. The "
        "no-information test is a one-sided exact binomial test of accuracy against the share "
        "of the most prevalent class, as in R's caret.",
        "- Cohen's kappa uses the large-sample standard error of Fleiss, Cohen and Everitt "
        "(1969). MCC is Gorodkin's multiclass form (the phi coefficient for two classes); it "
        "has no interval here.",
        "- Invalid predictions count as incorrect and form their own category in kappa and "
        "MCC. Run errors are excluded; if they are systematic, the remaining cases may be "
        "biased.",
        *_label_method_lines(summary.design),
        "- d′ = z(sensitivity) − z(false-positive rate) and c = −0.5 × [z(sensitivity) + "
        "z(false-positive rate)], with 0.5 added to each one-vs-rest cell first; they assume "
        "equal-variance normal distributions and have no interval here.",
        f"- The intervals describe sampling of {summary.evaluated_count} cases; they do not "
        "establish representativeness, validity or fairness.",
    ]


def _accuracy_row(run: str, accuracy: RateEstimate) -> str:
    return (
        f"| {run} | {accuracy.count} of {accuracy.total} | {_rate_text(accuracy)} | "
        f"{_interval(accuracy)} |"
    )


def _agreement_row(run: str, summary: ClassificationSummary) -> str:
    interval = (
        f"[{summary.kappa_interval[0]:.3f}, {summary.kappa_interval[1]:.3f}]"
        if summary.kappa_interval is not None
        else "n/a"
    )
    return f"| {run} | {_number(summary.kappa)} | {interval} | {_number(summary.mcc)} |"


def _average_row(run: str, summary: ClassificationSummary) -> str:
    return (
        f"| {run} | {summary.macro.f1:.3f} | {summary.weighted.f1:.3f} | "
        f"{summary.macro.sensitivity:.1%} | {summary.macro.ppv:.1%} |"
    )


def _rates_row(item: ClassEstimates) -> str:
    rates = (item.sensitivity, item.specificity, item.ppv, item.npv)
    return (
        f"| {_cell(item.metrics.label)} | {item.prevalence:.1%} | "
        f"{item.detection_prevalence:.1%} | "
        + " | ".join(f"{_rate_text(rate)} {_interval(rate)}" for rate in rates)
        + " |"
    )


def _counts_row(item: ClassEstimates) -> str:
    m = item.metrics
    return (
        f"| {_cell(m.label)} | {m.true_positives} | {m.false_positives} | "
        f"{m.true_negatives} | {m.false_negatives} | {_number(m.f1)} | "
        f"{_percentage(m.balanced_accuracy)} | {_number(m.d_prime)} | {_number(m.criterion_c)} |"
    )


def _difference_row(label: str, measure: str, result: RateDifference) -> str:
    if result.interval is None:
        interval = result.interval_unavailable_reason or "not estimable"
    else:
        interval = f"[{result.interval.lower:+.1%}, {result.interval.upper:+.1%}]"
    return (
        f"| {_cell(label)} | {measure} | {result.pair_count} | "
        f"{_percentage(result.baseline_rate)} | {_percentage(result.candidate_rate)} | "
        f"{_percentage(result.difference, signed=True)} | {interval} |"
    )


def _rate_text(rate: RateEstimate) -> str:
    return _percentage(rate.estimate)


def _interval(rate: RateEstimate) -> str:
    if rate.lower is None or rate.upper is None:
        return "(no cases)"
    return f"[{rate.lower:.1%}, {rate.upper:.1%}]"


def _cell(value: str) -> str:
    return escape_cell(value)


def _percentage(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.1%}" if signed else f"{value:.1%}"


def _number(value: float | None) -> str:
    return f"{value:.3f}" if value is not None else "n/a"
