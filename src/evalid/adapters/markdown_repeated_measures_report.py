"""Markdown report for conditions compared on the same cases (DR-0035)."""

from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import escape_cell, runs_text, write_report
from evalid.domain.interpretation import Difference, PlainLanguage, interpret_difference
from evalid.domain.results_table import RepeatedResult, detection, p_text


class MarkdownRepeatedMeasuresReportWriter:
    def write(self, result: RepeatedResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: RepeatedResult) -> str:
        cells = result.cells
        factor = escape_cell(result.setup.factors[0])
        metric = escape_cell(result.metric)
        level = f"{result.setup.confidence_level * 100:g}%"
        alpha = 1 - result.setup.confidence_level
        rate = result.method == "cochran"
        left_out = "; ".join(f"{escape_cell(r)}: {n}" for r, n in cells.left_out)
        missing = "; ".join(f"{escape_cell(c)}: {n}" for c, n in cells.missing_by_condition)
        lines = [
            f"# {metric[:1].upper()}{metric[1:]} across {len(result.conditions)} levels of "
            f"{factor}, on the same cases",
            "",
            f"**Data:** {escape_cell(result.label)}. **Design:** one within-case factor "
            f"({factor}); every level ran on the same cases, so each case is a block. "
            f"**Analysed:** {len(cells.cases)} complete cases."
            + (f" **Left out:** {left_out}." if left_out else "")
            + (f" **Cases missing each level:** {missing}." if missing else "")
            + runs_text(cells.run_range, "level"),
            "",
            *plain_language_lines(readings(result, alpha), _about(result)),
            "## Result",
            "",
            _verdict(result, alpha),
            "",
            *_omnibus(result),
            "",
            "## Levels",
            "",
            f"| Level | Pass rate ({level} Wilson interval) |"
            if rate
            else f"| Level | Mean ({level} t interval) | Median |",
            "|---|---|" if rate else "|---|---|---:|",
        ]
        for item in result.conditions:
            if rate:
                lines.append(
                    f"| {escape_cell(item.name)} | {item.mean:.1%} "
                    f"[{item.lower:.1%}, {item.upper:.1%}] |"
                )
            else:
                lines.append(
                    f"| {escape_cell(item.name)} | {item.mean:.4g} "
                    f"[{item.lower:.4g}, {item.upper:.4g}] | {item.median:.4g} |"
                )
        what = "pass-rate difference" if rate else "mean difference"
        lines += [
            "",
            "## Pairwise comparisons",
            "",
            f"Each row is the second level minus the first, as a {what} with a {level} "
            f"interval. Holm-adjusted p-values control the chance of any false difference "
            f"across the {len(result.pairwise)} comparisons; a difference is detected when the "
            f"adjusted p-value is below {alpha:.2g}.",
            "",
            f"| First | Second | Difference ({level} interval) | p | Holm-adjusted p | Result |",
            "|---|---|---|---:|---:|---|",
        ]
        for pair in result.pairwise:
            difference = (
                f"{pair.difference:+.1%} [{pair.lower:+.1%}, {pair.upper:+.1%}]"
                if rate
                else f"{pair.difference:+.4g} [{pair.lower:+.4g}, {pair.upper:+.4g}]"
            )
            lines.append(
                f"| {escape_cell(pair.first)} | {escape_cell(pair.second)} | {difference} | "
                f"{p_text(pair.p_value)} | {p_text(pair.adjusted_p)} | "
                f"{detection(pair.adjusted_p, alpha)} |"
            )
        method = result.pairwise[0].method if result.pairwise else ""
        lines += [
            "",
            "## Method and limits",
            "",
            f"- Pairwise method: {escape_cell(method)}.",
            *(f"- {escape_cell(note)}" for note in result.notes),
            "- Cases missing a level are left out (complete-case analysis). If a level fails "
            "more often on hard cases, the remaining cases favour it.",
            '- "No difference detected" is not evidence that the levels are the same; the '
            "intervals show how large a difference the data still allow.",
            "- The intervals describe sampling of these cases; they do not establish "
            "representativeness, validity or fairness.",
            "",
        ]
        return "\n".join(lines)


_ABOUT = {
    "cochran": "Cochran's Q tests whether pass rates differ across levels that all ran on the "
    "same cases, using only the cases whose outcome changes; each pair is then compared by an "
    "exact McNemar test, adjusted for the number of pairs. It assumes the cases are "
    "independent of each other.",
    "anova": "Repeated-measures ANOVA tests whether the means differ across levels that all ran "
    "on the same cases, removing the differences between cases; each pair is then compared by "
    "a paired t-test, adjusted for the number of pairs. It assumes the cases are independent "
    "and the differences roughly normal; Friedman's rank test is shown for when they are not.",
}


def _about(result: RepeatedResult) -> str:
    caution = (
        " 'Not worse' and 'about the same' readings use each pair's unadjusted interval, so "
        "with several pairs the chance that at least one of them is wrong is higher than "
        "the stated level."
        if result.setup.margin is not None and len(result.pairwise) > 1
        else ""
    )
    return _ABOUT[result.method] + caution


def readings(result: RepeatedResult, alpha: float) -> list[PlainLanguage]:
    rate = result.method == "cochran"
    better = "higher" if result.outcome == "pass-fail" else result.setup.better
    return [
        interpret_difference(
            Difference(
                pair.second, pair.first, "pass rate" if rate else f"mean {result.metric}",
                pair.difference, pair.lower, pair.upper, result.setup.confidence_level,
            ),
            better=better,
            margin=result.setup.margin,
            detected=None if pair.adjusted_p is None else pair.adjusted_p < alpha,
            fmt=(lambda v: f"{v * 100:.1f} points") if rate else (lambda v: f"{v:.4g}"),
            undefined=pair.p_value is None,
        )
        for pair in result.pairwise
    ]  # fmt: skip


def _verdict(result: RepeatedResult, alpha: float) -> str:
    if result.cochran is not None:
        q = result.cochran
        found = q.p_value < alpha
        return f"Cochran's Q = {q.statistic:.3f} on {q.df} df, p = {q.p_value:.3g}: " + (
            "the pass rates are not all equal." if found else "no difference was detected."
        )
    if result.anova is not None:
        a = result.anova
        found = a.p_gg < alpha
        return (
            f"Repeated-measures ANOVA, Greenhouse-Geisser corrected: F = {a.statistic:.3f}, "
            f"p = {a.p_gg:.3g}: "
            + ("the means are not all equal." if found else "no difference was detected.")
        )
    return "No test was made: no case's outcome differs across the levels."


def _omnibus(result: RepeatedResult) -> list[str]:
    lines = ["| Measure | Value |", "|---|---|"]
    if result.cochran is not None:
        q = result.cochran
        lines += [
            f"| Cochran's Q | {q.statistic:.4f} on {q.df} df, p = {q.p_value:.3g} |",
            f"| Effect size, η²_Q = Q / (n(k − 1)) | {q.effect_size:.3f} |",
        ]
    if result.anova is not None:
        a = result.anova
        lines += [
            f"| F | {a.statistic:.4f} on {a.df_numerator:g} and {a.df_denominator:g} df |",
            f"| p, Greenhouse-Geisser (ε = {a.gg_epsilon:.3f}) | {a.p_gg:.3g} |",
            f"| p, Huynh-Feldt (ε = {a.hf_epsilon:.3f}) | {a.p_hf:.3g} |",
            f"| p, uncorrected (assumes sphericity) | {a.p_value:.3g} |",
            f"| Generalized η² | {a.generalized_eta_squared:.3f} |",
            f"| Partial η² | {a.partial_eta_squared:.3f} |",
        ]
    if result.friedman is not None:
        f = result.friedman
        lines += [
            f"| Friedman χ² (rank-based) | {f.statistic:.4f} on {f.df} df, p = {f.p_value:.3g} |",
            f"| Kendall's W | {f.kendall_w:.3f} |",
        ]
    return lines
