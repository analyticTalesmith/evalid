"""Markdown report for pairwise preference (DR-0020). No winner beyond the evidence."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.preference import PreferenceResult


class MarkdownPreferenceReportWriter:
    def write(self, result: PreferenceResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: PreferenceResult) -> str:
        level = f"{result.confidence_level * 100:g}%"
        reference = escape_cell(result.reference)
        lines = [
            "# Pairwise preference",
            "",
            f"**Comparisons:** {escape_cell(result.label)} — {result.comparisons} judgments of "
            f"{len(result.systems)} systems, {result.ties} ties (each counted as half a win "
            "for both systems).",
        ]
        if result.raters:
            lines.append(
                "**Raters:** "
                + ", ".join(f"{escape_cell(name)} ({count})" for name, count in result.raters)
                + "; pooled, not modelled separately."
            )
        lines += ["", "## Verdict", ""]
        if result.best is not None:
            lines.append(
                f"**{escape_cell(result.best)}** is preferred to every other system: each "
                "difference is significant after Holm adjustment across all pairs."
            )
        else:
            lines.append(
                "No single best system can be named at this sample size. Not significantly "
                "beaten by any other system (Holm-adjusted): "
                + ", ".join(escape_cell(name) for name in result.unbeaten)
                + "."
            )
        lines.append("")
        lines.extend(f"- **Warning:** {warning}" for warning in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            "## Strengths (Bradley-Terry)",
            "",
            f"Relative to the reference, **{reference}** (strength 0). A strength difference "
            "of 1 means the stronger system is expected to score about 2.7 times as many points "
            "as the weaker against each other, counting a tie as half a point each. The last "
            "column is that expected share against the reference, not the chance of being "
            "preferred: ties take some of every system's share.",
            "",
            f"| System | Judgments | Strength | {level} interval | Expected share vs {reference} "
            "(ties count half) |",
            "|---|---:|---:|---|---:|",
        ]
        for system in result.systems:
            interval = (
                "reference"
                if system.system == result.reference
                else f"[{system.lower:+.3f}, {system.upper:+.3f}]"
            )
            lines.append(
                f"| {escape_cell(system.system)} | {system.comparisons} | "
                f"{system.strength:+.3f} | {interval} | {system.expected_share:.1%} |"
            )
        lines += [
            "",
            "## Every pair",
            "",
            f"| Pair | Record (W–L–T) | Strength difference | {level} interval | p | "
            "Holm-adjusted p |",
            "|---|---|---:|---|---:|---:|",
        ]
        for pair in result.pairs:
            lines.append(
                f"| {escape_cell(pair.first)} vs {escape_cell(pair.second)} | "
                f"{pair.wins}–{pair.losses}–{pair.ties} | {pair.difference:+.3f} | "
                f"[{pair.lower:+.3f}, {pair.upper:+.3f}] | {pair.p_value:.4g} | "
                f"{pair.adjusted_p_value:.4g} |"
            )
        lines += ["", "## Does one ranking fit?", ""]
        if result.fit_p_value is None:
            lines.append(f"Not testable: {result.fit_untestable_reason}.")
        else:
            lines.append(
                f"Deviance {result.deviance:.3f} on {result.deviance_df} degrees of freedom, "
                f"p = {result.fit_p_value:.4g} (χ² test against one win rate per pair)."
            )
            if result.fit_p_value < 1 - result.confidence_level:
                lines.append(
                    "The preferences do not fit one ranking well: some may be intransitive "
                    "(A over B over C over A) or depend on the case. Read the strengths as an "
                    "average and check the pair records."
                )
            else:
                lines.append("No departure from a single ranking was detected.")
            if result.ties:
                lines.append(
                    "Ties count as half-wins, which makes this test conservative: it can miss "
                    "a departure."
                )
        lines += [
            "",
            "## Interpretation limits",
            "",
            "- Intervals are model-based (Wald) and assume independent judgments. Several "
            "judgments of the same case are correlated, so the intervals may be too narrow. "
            "Half-win ties have the opposite effect, making them somewhat wide.",
            "- A system named best may rest partly on pairs never compared directly; the "
            "model links them through the other systems.",
            "- The pair intervals are not adjusted for multiplicity; the verdict uses the "
            "Holm-adjusted p-values.",
            "- A preference shows which outputs the raters favoured, not that the favoured "
            "outputs are correct; check the order effects with `evalid bias position`.",
        ]
        return "\n".join(lines) + "\n"
