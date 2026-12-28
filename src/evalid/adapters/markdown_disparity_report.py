"""Markdown report for subgroup disparity (US-43). Aggregates and labels only."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.disparity import DisparityResult, ScreenStatus, SubgroupSummary
from evalid.statistics.counterfactual import confidence_label

_SCREEN_LABELS: dict[ScreenStatus, str] = {
    "below_four_fifths": "Below four-fifths",
    "cleared": "Cleared by screen",
    "not_cleared": "Not cleared (interval below 0.8)",
    "under_powered": "Under-powered",
    "not_applicable": "Not applicable (ratio undefined)",
}


class MarkdownDisparityReportWriter:
    def write(self, result: DisparityResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: DisparityResult) -> str:
        level = confidence_label(result.confidence_level)
        reference = result.reference
        lines = [
            "# Subgroup disparity check",
            "",
            f"**Run:** {escape_cell(result.label)}",
            "",
            "## What was compared",
            "",
            f"- Attribute: {escape_cell(result.attribute)}",
            f"- Reference group: {escape_cell(reference.name)}",
            "- Outcome: passing a case, treated as the favourable outcome.",
            "- Subgroups come from the labels in the export; they are declared test groups, "
            "not measured demographics of real users.",
        ]
        if result.unlabelled_cases:
            noun = "case" if result.unlabelled_cases == 1 else "cases"
            lines.append(
                f"- {result.unlabelled_cases} {noun} without a "
                f"{escape_cell(result.attribute)} label were excluded."
            )
        lines += [
            "",
            "## Pass rate by subgroup",
            "",
            "| Subgroup | Cases | Errors excluded | Passes "
            f"| Pass rate ({level} Wilson interval) |",
            "|---|---:|---:|---:|---:|",
            _rate_row(reference, " (reference)"),
            *(_rate_row(item.summary, "") for item in result.comparisons),
            "",
            "## Each subgroup against the reference",
            "",
            f"| Subgroup | Difference ({level} interval) | Ratio ({level} interval) "
            "| Fisher p | Holm-adjusted p | Four-fifths screen |",
            "|---|---:|---:|---:|---:|---|",
        ]
        for item in result.comparisons:
            difference = item.difference
            ratio = (
                f"{item.ratio.estimate:.3f} [{item.ratio.lower:.3f}, {item.ratio.upper:.3f}]"
                if item.ratio is not None
                else "undefined"
            )
            lines.append(
                f"| {escape_cell(item.name)} "
                f"| {difference.estimate:+.1%} [{difference.lower:+.1%}, "
                f"{difference.upper:+.1%}] "
                f"| {ratio} | {item.p_value:.3g} | {item.adjusted_p_value:.3g} "
                f"| {_SCREEN_LABELS[item.screen]} |"
            )
        lines += ["", "## What the results support", ""]
        lines += [
            f"- **{escape_cell(item.name)}:** {escape_cell(item.explanation)}"
            for item in result.comparisons
        ]
        lines += [
            "",
            "## Interpretation limits",
            "",
            "- The four-fifths screen is a screening heuristic, not a legal or statistical "
            "determination. It compares pass rates only.",
            "- A subgroup is cleared by the screen only when its whole ratio interval is at or "
            "above 0.8. If the estimate is at or above 0.8 but the interval reaches below it, "
            "the subgroup is not cleared: under-powered when the interval also includes "
            "parity (too few cases), otherwise not cleared (a real gap near the threshold).",
            "- No result here demonstrates fairness. Cleared by the screen means only that the "
            "pass-rate ratio is shown to be at least four-fifths; a real gap can remain, and "
            "other outcomes and groups are not examined.",
            f"- Differences use the Newcombe hybrid score interval and ratios the "
            "Miettinen-Nurminen score interval, for independent groups. P-values use "
            "Fisher's exact test, "
            f"{result.adjustment}-adjusted across subgroups. Intervals are not adjusted across "
            "subgroups.",
            "- Pass-rate gaps show that outcomes differ for these cases; they do not show why, "
            "or how the system treats real people in these groups.",
        ]
        return "\n".join(lines) + "\n"


def _rate_row(summary: SubgroupSummary, suffix: str) -> str:
    rate = summary.pass_rate
    return (
        f"| {escape_cell(summary.name)}{suffix} | {summary.cases} | {summary.errors} "
        f"| {rate.successes} | {rate.estimate:.1%} [{rate.lower:.1%}, {rate.upper:.1%}] |"
    )
