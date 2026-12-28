"""Markdown report for threshold proposals by error-cost profile (US-39). Aggregates only."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.analysis import WilsonInterval
from evalid.domain.thresholds import (
    OperatingPoint,
    ProfileRecommendation,
    ThresholdResult,
)
from evalid.statistics.counterfactual import confidence_label


class MarkdownThresholdReportWriter:
    def write(self, result: ThresholdResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: ThresholdResult) -> str:
        level = confidence_label(result.confidence_level)
        label = escape_cell(result.label)
        lines = [
            "# Threshold proposals by error-cost profile",
            "",
            f"**Run:** {label}",
            "",
            "## Declared error-cost profile",
            "",
            f"- Declared profile: {result.profile} ({result.profile_source})",
            "- This is a stakeholder choice, not a statistical finding: it records which error "
            "the people affected consider more costly. Every profile's proposal is shown below "
            "so the effect of the choice is visible.",
            f"- Positive class: {escape_cell(result.positive_label)}; every other reference "
            "label is negative. A case is flagged when its score is at or above the threshold.",
            f"- Cases in {label}: {result.positives} positive, {result.negatives} negative; "
            f"{result.excluded_errors} errors and {result.unusable_scores} missing or "
            "non-numeric scores excluded.",
            "",
            f"## Fit on {label} (optimistic: thresholds were chosen on these cases)",
            "",
            "Counts and rates only. A threshold chosen on these cases fits them by "
            "construction, so no bound on unseen cases is given here.",
            "",
            f"| Profile | Rule | TP | FP | TN | FN | Sensitivity ({level}) "
            f"| Specificity ({level}) |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
            *(_fit_row(item, result.profile) for item in result.recommendations),
            "",
        ]
        if result.holdout_label is not None:
            holdout = escape_cell(result.holdout_label)
            lines += [
                f"## Holdout: {holdout} (cases not used to choose the thresholds)",
                "",
                "The same thresholds, applied unchanged. Only these bounds speak to unseen "
                f"cases. {result.holdout_excluded_errors} errors and "
                f"{result.holdout_unusable_scores} missing or non-numeric scores excluded; an "
                "excluded positive is not counted as a miss here, but would go unflagged in use.",
                "",
                f"| Profile | Rule | TP | FP | TN | FN | Miss rate up to ({level}) "
                f"| False-flag rate up to ({level}) |",
                "|---|---|---:|---:|---:|---:|---:|---:|",
                *(_holdout_row(item, result.profile) for item in result.recommendations),
                "",
            ]
        lines += ["## Why each threshold", ""]
        lines += [
            f"- **{item.profile}:** {item.rule}. {item.rationale}"
            for item in result.recommendations
        ]
        lines += [
            "",
            "## Interpretation limits",
            "",
            "- A must-never-miss threshold shows zero misses on the cases it was chosen on "
            "because it was chosen to. Only the holdout shows how it performs on new inputs.",
            f"- Holdout bounds are one-sided exact (Clopper-Pearson) {level} upper bounds on "
            "the miss and false-flag rates; sensitivity and specificity intervals are Wilson "
            "intervals.",
            "- Scores rank cases; they are not treated as calibrated probabilities.",
        ]
        if result.holdout_label is None:
            lines.append(
                "- No holdout was supplied, so nothing here bounds performance on new cases. "
                "Rerun with --holdout on separate cases before adopting a threshold."
            )
        else:
            lines.append(
                "- Zero holdout misses do not establish zero risk. To bound the miss rate more "
                "tightly, add positive cases: `evalid plan zero-failure --max-rate 0.01` "
                "gives how many."
            )
        return "\n".join(lines) + "\n"


def _name(item: ProfileRecommendation, declared: str) -> str:
    return f"**{item.profile}** (declared)" if item.profile == declared else item.profile


def _counts(point: OperatingPoint) -> str:
    return (
        f"{point.true_positives} | {point.false_positives} "
        f"| {point.true_negatives} | {point.false_negatives}"
    )


def _fit_row(item: ProfileRecommendation, declared: str) -> str:
    point = item.point
    if point is None:
        return f"| {_name(item, declared)} | {item.rule} | | | | | | |"
    return (
        f"| {_name(item, declared)} | {item.rule} | {_counts(point)} "
        f"| {_rate(point.sensitivity)} | {_rate(point.specificity)} |"
    )


def _holdout_row(item: ProfileRecommendation, declared: str) -> str:
    point = item.holdout
    if point is None:
        return f"| {_name(item, declared)} | {item.rule} | | | | | | |"
    return (
        f"| {_name(item, declared)} | {item.rule} | {_counts(point)} "
        f"| {point.miss_bound.upper:.1%} | {point.false_flag_bound.upper:.1%} |"
    )


def _rate(interval: WilsonInterval) -> str:
    return f"{interval.estimate:.1%} [{interval.lower:.1%}, {interval.upper:.1%}]"
