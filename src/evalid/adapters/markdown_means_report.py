"""Markdown report for a continuous outcome compared between two groups (US-35, DR-0029)."""

from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.interpretation import Difference, PlainLanguage, interpret_difference
from evalid.domain.means import MeanResult

_ABOUT = {
    "paired": "A paired t-test compares two conditions, each measured on every unit, using "
    "each unit's difference. It assumes the units are independent of each other and the mean "
    "difference is roughly normal (more so with few units or skewed values).",
    "independent": "Welch's t-test compares the means of two separate groups of units, without "
    "assuming they vary equally. It assumes the units are independent and each mean is "
    "roughly normal.",
}


def reading(result: MeanResult) -> PlainLanguage:
    first, second = (g.name for g in result.groups)
    return interpret_difference(
        Difference(
            second, first, f"mean {result.metric}", result.difference, result.lower,
            result.upper, result.setup.confidence_level,
        ),
        better=result.setup.better,
        margin=result.setup.margin,
        detected=None,
        fmt=lambda value: f"{value:.4g}",
    )  # fmt: skip


class MarkdownMeanReportWriter:
    def write(self, result: MeanResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: MeanResult) -> str:
        level = f"{result.setup.confidence_level * 100:g}%"
        alpha = 1 - result.setup.confidence_level
        first, second = (escape_cell(g.name) for g in result.groups)
        metric = escape_cell(result.metric)
        unit = "pairs" if result.setup.design == "paired" else "units"
        left_out = "; ".join(f"{escape_cell(reason)}: {count}" for reason, count in result.left_out)
        lines = [
            f"# Mean {metric}: {second} compared with {first}",
            "",
            f"**Data:** {escape_cell(result.label)}. **Design:** {result.setup.design}, as "
            f"declared. **Difference:** {second} − {first}. **Analysed:** {result.units} "
            f"{unit}." + (f" **Left out:** {left_out}." if left_out else ""),
            "",
            *plain_language_lines([reading(result)], _ABOUT[result.setup.design]),
            "## Result",
            "",
            self._summary(result, alpha, level),
            "",
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        standardiser = "SD of the differences" if result.setup.design == "paired" else "pooled SD"
        lines += [
            "| Measure | Value |",
            "|---|---|",
            f"| Test | {result.method} |",
            f"| Mean difference ({second} − {first}) | {result.difference:.4g}, {level} "
            f"interval [{result.lower:.4g}, {result.upper:.4g}] |",
            f"| Standard error | {result.standard_error:.4g} |",
            f"| t | {result.statistic:.4f} on {result.df:.4g} df |",
            f"| p-value (two-sided) | {result.p_value:.3g} |",
            f"| Hedges' g ({standardiser} {result.standardiser:.4g}) | {result.hedges_g:.3f}, "
            f"{level} interval [{result.g_lower:.3f}, {result.g_upper:.3f}] |",
            f"| Cohen's d (uncorrected) | {result.cohens_d:.3f} |",
            "",
            "Hedges' g is the mean difference in units of the "
            f"{standardiser}, corrected for small-sample bias; its interval inverts the "
            "noncentral t distribution.",
            "",
            "## Groups",
            "",
            f"| Group | {'Pairs' if result.setup.design == 'paired' else 'Units'} | Mean "
            f"({level} interval) | SD | Median |",
            "|---|---:|---|---:|---:|",
        ]
        for group in result.groups:
            lines.append(
                f"| {escape_cell(group.name)} | {group.n} | {group.mean:.4g} "
                f"[{group.lower:.4g}, {group.upper:.4g}] | {group.sd:.4g} | {group.median:.4g} |"
            )
        lines += ["", "## Notes", ""]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Paired t-test on the differences (df = pairs − 1), or Welch's t-test with "
            "Welch–Satterthwaite df for independent groups; Hedges' g with the exact "
            "small-sample correction and a noncentral-t interval (Steiger & Fouladi 1997), as "
            "the R package effectsize's cohens_d and hedges_g compute it (for paired data, the "
            "d_z form). See DR-0029.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _summary(result: MeanResult, alpha: float, level: str) -> str:
        first, second = (escape_cell(g.name) for g in result.groups)
        metric = escape_cell(result.metric)
        test = f"{result.method}, p {result.p_value:.3g}"
        interval = f"[{result.lower:.4g}, {result.upper:.4g}]"
        if result.p_value < alpha:
            return (
                f"A difference in mean {metric} was detected ({test} < {alpha:g}): {second} − "
                f"{first} = {result.difference:.4g}, {level} interval {interval}. Hedges' g "
                f"is {result.hedges_g:.2f}."
            )
        reach = max(abs(result.lower), abs(result.upper))
        return (
            f"No difference in mean {metric} was detected at the {alpha:g} level ({test}). "
            f"That does not mean the groups match: the {level} interval for {second} − "
            f"{first} is {interval}, so the difference could be as large as {reach:.4g}."
        )
