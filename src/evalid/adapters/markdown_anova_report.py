"""Markdown report for a continuous outcome compared across three or more independent groups
(US-36, DR-0030)."""

from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import escape_cell, one_sided_bounds_note, write_report
from evalid.domain.anova import AnovaResult
from evalid.domain.interpretation import (
    PlainLanguage,
    figure,
    interpret_omnibus,
    percent,
)


def _about(result: AnovaResult) -> str:
    return (
        "Welch's ANOVA asks whether the mean differs across three or more independent groups, "
        "without assuming they vary equally; η² is the share of the outcome's variance that "
        "lies between the groups. "
        + one_sided_bounds_note(result.eta_level, "Welch's F test")
        + " It assumes the units are independent and each group's mean roughly normal."
    )


def reading(result: AnovaResult, alpha: float) -> PlainLanguage:
    eta_level = f"{result.eta_level:.0%}"
    high = max(result.groups, key=lambda g: g.mean)
    low = min(result.groups, key=lambda g: g.mean)
    return interpret_omnibus(
        groups="the groups",
        quantity=f"mean {result.metric}",
        detected=result.p_value < alpha,
        effect=f"η² {figure(result.eta_squared)}, {eta_level} interval "
        f"{figure(result.eta_lower)} to {figure(result.eta_upper)}; Welch's F "
        f"{result.statistic:.2f}, p {result.p_value:.3g}",
        largest=f"The groups could still account for up to {percent(result.eta_upper)} of the "
        f"variance in {result.metric}",
        detail=f"The highest mean is {high.name} ({high.mean:.4g}) and the lowest {low.name} "
        f"({low.mean:.4g}); whether that pair differs is not tested here.",
    )


class MarkdownAnovaReportWriter:
    def write(self, result: AnovaResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: AnovaResult) -> str:
        level = f"{result.setup.confidence_level * 100:g}%"
        eta_level = f"{result.eta_level * 100:g}%"
        alpha = 1 - result.setup.confidence_level
        metric = escape_cell(result.metric)
        names = ", ".join(escape_cell(g.name) for g in result.groups)
        left_out = "; ".join(f"{escape_cell(reason)}: {count}" for reason, count in result.left_out)
        lines = [
            f"# Mean {metric} across {len(result.groups)} groups",
            "",
            f"**Data:** {escape_cell(result.label)}. **Design:** independent groups. "
            f"**Groups:** {names}. **Analysed:** {result.units} units."
            + (f" **Left out:** {left_out}." if left_out else ""),
            "",
            *plain_language_lines([reading(result, alpha)], _about(result)),
            "## Result",
            "",
            self._summary(result, alpha),
            "",
            "This test does not say which groups differ. A follow-up comparison is planned "
            "only if its pairs were chosen before seeing these results: compare each with "
            "`evalid means` and adjust the p-values for the number of planned pairs "
            "(Holm). A pair picked because the table makes it look different is post hoc: "
            f"adjust for all {len(result.groups) * (len(result.groups) - 1) // 2} pairs, or "
            "wait for Games–Howell comparisons (ticketed).",
            "",
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            "| Measure | Value |",
            "|---|---|",
            "| Test | Welch's ANOVA |",
            f"| F | {result.statistic:.4f} on {result.df_between:g} and "
            f"{result.df_within:.4g} df |",
            f"| p-value | {result.p_value:.3g} |",
            f"| η² (from Welch's F) | {result.eta_squared:.3f}, {eta_level} interval "
            f"[{result.eta_lower:.3f}, {result.eta_upper:.3f}] |",
            f"| Sums of squares | between {result.ss_between:.4g}, within {result.ss_within:.4g} |",
            "",
            "## Groups",
            "",
            f"| Group | Units | Mean ({level} interval) | SD | Median |",
            "|---|---:|---|---:|---:|",
        ]
        for group in result.groups:
            lines.append(
                f"| {escape_cell(group.name)} | {group.n} | {group.mean:.4g} "
                f"[{group.lower:.4g}, {group.upper:.4g}] | {group.sd:.4g} | {group.median:.4g} |"
            )
        lines += [
            "",
            "Each group's interval uses its own SD; the intervals are not a test of which "
            "groups differ.",
            "",
            "## Notes",
            "",
        ]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Welch's (1951) one-way ANOVA, as R's oneway.test and statsmodels' anova_oneway "
            "with unequal variances compute it. η² = F·df₁ / (F·df₁ + df₂) from Welch's F and "
            "df, with an interval from the noncentral F distribution (Steiger 2004), converted "
            "as the R package effectsize's F_to_eta2 does; the interval is two-sided at "
            "1 − 2α, which matches effectsize's one-sided interval at 1 − α. See DR-0030.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _summary(result: AnovaResult, alpha: float) -> str:
        level = f"{result.eta_level * 100:g}%"
        metric = escape_cell(result.metric)
        test = f"Welch's ANOVA, F {result.statistic:.3f}, p {result.p_value:.3g}"
        effect = (
            f"η² is {result.eta_squared:.2f}, {level} interval [{result.eta_lower:.2f}, "
            f"{result.eta_upper:.2f}]"
        )
        if result.p_value < alpha:
            return f"The group means of {metric} are not all equal ({test} < {alpha:g}). {effect}."
        return (
            f"No difference among the group means was detected at the {alpha:g} level "
            f"({test}). That does not mean the groups match: {effect}, so the share of "
            f"variance between groups could be as large as {result.eta_upper:.2f}."
        )
