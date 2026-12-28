"""Markdown report for ROC and precision-recall evidence (US-07). Aggregates only."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.roc import AucEstimate, RocPoint, RocResult
from evalid.statistics.counterfactual import confidence_label


class MarkdownRocReportWriter:
    def write(self, result: RocResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: RocResult) -> str:
        level = confidence_label(result.auc.confidence_level)
        source = (
            "Thresholds you selected."
            if result.thresholds_source == "selected"
            else "Score quartiles (25th, 50th, 75th percentile of all scores), shown for "
            "orientation. They are not recommendations; pass --threshold to choose your own."
        )
        lines = [
            "# ROC and precision-recall evidence",
            "",
            f"**Run:** {escape_cell(result.label)}",
            "",
            "## Support",
            "",
            f"- Positive class: {escape_cell(result.positive_label)}; every other reference "
            "label is negative.",
            f"- Cases: {result.positives} positive, {result.negatives} negative "
            f"(prevalence {result.prevalence:.1%}); {result.excluded_errors} errors and "
            f"{result.unusable_scores} missing or non-numeric scores excluded.",
            "",
            "## Ranking quality",
            "",
            "| Measure | Value | Chance level | Meaning |",
            "|---|---:|---:|---|",
            f"| ROC AUC ({level} interval) | {_auc(result.auc)} | 0.500 | Probability that a "
            "random positive scores above a random negative (ties count half) |",
            f"| Average precision | {result.average_precision:.3f} (no interval) "
            f"| {result.random_average_precision:.3f} | Precision averaged over recall levels; "
            "chance is the expected value for a random ranking of these counts (above the "
            "prevalence in small samples) |",
            "",
            *_auc_note(result.auc),
            "## Operating points",
            "",
            source + " A case is flagged when its score is at or above the threshold.",
            "",
            *_points_table(result.operating_points),
            "",
            "## Curve points (ROC and precision-recall)",
            "",
            "Up to 21 points from flagging nothing to flagging everything.",
            "",
            *_points_table(result.curve),
            "",
            "## Interpretation limits",
            "",
            "- Ranking metrics (AUC, average precision) do not select a cost-optimal threshold. "
            "To choose one, declare an error-cost profile and run `evalid threshold`.",
            "- AUC averages over every threshold, including ones nobody would use.",
            "- Precision and average precision depend on this suite's prevalence, which the "
            "people who built the suite chose; deployment prevalence may differ.",
            "- Scores are treated as rankings, not calibrated probabilities.",
            f"- The AUC interval uses the DeLong variance on the logit scale ({level}). Average "
            "precision is descriptive, with no interval.",
            "- This describes one run; it does not compare two.",
        ]
        return "\n".join(lines) + "\n"


def _auc(auc: AucEstimate) -> str:
    if auc.lower is None or auc.upper is None:
        return f"{auc.estimate:.3f} (no interval)"
    return f"{auc.estimate:.3f} [{auc.lower:.3f}, {auc.upper:.3f}]"


def _auc_note(auc: AucEstimate) -> list[str]:
    if auc.lower is not None:
        return []
    if auc.estimate == 1:
        reason = (
            "every positive scores above every negative. Zero variance here is not zero "
            "uncertainty: these cases cannot show how often new cases would be misordered."
        )
    elif auc.estimate == 0:
        reason = (
            "every negative scores above every positive. Check that --positive names the "
            "class the scores point towards."
        )
    else:
        reason = "every structural component is equal (for example, every score is tied)."
    return [f"No AUC interval: the DeLong variance is zero because {reason}", ""]


def _points_table(points: tuple[RocPoint, ...]) -> list[str]:
    rows = [
        "| Threshold | TP | FP | TN | FN | Sensitivity | False-positive rate | Precision |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for point in points:
        threshold = "flag nothing" if point.threshold is None else repr(point.threshold)
        precision = "n/a" if point.precision is None else f"{point.precision:.1%}"
        rows.append(
            f"| {threshold} | {point.true_positives} | {point.false_positives} "
            f"| {point.true_negatives} | {point.false_negatives} | {point.sensitivity:.1%} "
            f"| {point.false_positive_rate:.1%} | {precision} |"
        )
    return rows
