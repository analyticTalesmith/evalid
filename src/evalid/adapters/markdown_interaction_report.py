"""Markdown report for two crossed within-case factors (DR-0036)."""

from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import code_span, escape_cell, runs_text, write_report
from evalid.domain.interaction import EffectTest, InteractionResult, UntestedEffect
from evalid.domain.interpretation import (
    Difference,
    PlainLanguage,
    interpret_difference,
    interpret_effect_change,
)
from evalid.domain.results_table import detection, p_text


class MarkdownInteractionReportWriter:
    def write(self, result: InteractionResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: InteractionResult) -> str:
        first, second = (code_span(name, in_table=True) for name in result.setup.factors)
        first_levels, second_levels = result.cells.levels
        metric = escape_cell(result.metric)
        level = f"{result.setup.confidence_level * 100:g}%"
        alpha = 1 - result.setup.confidence_level
        cells = result.cells
        left_out = "; ".join(f"{escape_cell(r)}: {n}" for r, n in cells.left_out)
        missing = "; ".join(f"{escape_cell(c)}: {n}" for c, n in cells.missing_by_condition)
        lines = [
            f"# {metric[:1].upper()}{metric[1:]}: {first} × {second}, on the same cases",
            "",
            f"**Data:** {escape_cell(result.label)}. **Design:** two crossed within-case "
            f"factors, {first} ({len(first_levels)} levels) and {second} "
            f"({len(second_levels)} levels); every case ran under every combination. "
            f"**Analysed:** {len(cells.cases)} complete cases."
            + (f" **Left out:** {left_out}." if left_out else "")
            + (f" **Cases missing each combination:** {missing}." if missing else "")
            + runs_text(cells.run_range, "combination"),
            "",
            *plain_language_lines(readings(result, alpha), _about(result)),
            "## Result",
            "",
            _verdict(result, first, second),
            "",
            "## Cell means",
            "",
            f"| {first} \\ {second} | " + " | ".join(escape_cell(x) for x in second_levels) + " |",
            "|---|" + "---:|" * len(second_levels),
        ]
        for name, row in zip(first_levels, result.means, strict=True):
            lines.append(f"| {escape_cell(name)} | " + " | ".join(f"{v:.4g}" for v in row) + " |")
        if result.contrast is not None:
            c = result.contrast
            lines += [
                "",
                "## Difference in differences",
                "",
                f"How much the effect of {second} changes from {escape_cell(first_levels[0])} to "
                f"{escape_cell(first_levels[1])}: each case's ({escape_cell(second_levels[1])} − "
                f"{escape_cell(second_levels[0])}) on {escape_cell(first_levels[1])}, minus the "
                f"same on {escape_cell(first_levels[0])}.",
                "",
                f"| Estimate ({level} interval) | df | p |",
                "|---|---:|---:|",
                f"| {c.estimate:+.4g} [{c.lower:+.4g}, {c.upper:+.4g}] | {c.df} | "
                f"{p_text(c.p_value)} |",
            ]
        if result.simple_effects:
            lines += [
                "",
                f"## The effect of {second} at each level of {first}",
                "",
                f"{escape_cell(second_levels[1])} minus {escape_cell(second_levels[0])}, with a "
                f"{level} interval; p-values Holm-adjusted across the {len(first_levels)} "
                f"levels of {first}.",
                "",
                f"| {first} | Difference ({level} interval) | p | Holm-adjusted p | Result |",
                "|---|---|---:|---:|---|",
            ]
            for item in result.simple_effects:
                lines.append(
                    f"| {escape_cell(item.level)} | {item.difference:+.4g} "
                    f"[{item.lower:+.4g}, {item.upper:+.4g}] | {p_text(item.p_value)} | "
                    f"{p_text(item.adjusted_p)} | {detection(item.adjusted_p, alpha)} |"
                )
        lines += [
            "",
            "## Effects",
            "",
            "| Effect | F | df | p, Greenhouse-Geisser (ε) | p, Huynh-Feldt (ε) | "
            "p, uncorrected | Generalized η² |",
            "|---|---:|---|---|---|---:|---:|",
            *(_effect_row(effect) for effect in result.effects),
            "",
            "## Method and limits",
            "",
            *(f"- {escape_cell(note).replace(' x ', ' × ')}" for note in result.notes),
            "- Cases missing a combination are left out (complete-case analysis).",
            "- The intervals describe sampling of these cases; they do not establish "
            "representativeness, validity or fairness.",
            "",
        ]
        return "\n".join(lines)


def _about(result: InteractionResult) -> str:
    first = result.setup.factors[0]
    caution = (
        f" Readings that differ between levels of {first} are not themselves a test that the "
        "effect differs; the interaction test is."
        if len(result.simple_effects) > 1
        else ""
    )
    return (
        "A two-way repeated-measures ANOVA asks whether one factor's effect depends on the "
        "level of the other (the interaction), with every case run under every combination. "
        "Read the interaction first: if it is detected, the second factor's effect must be read "
        "at each level of the first. It assumes the cases are independent and the differences "
        f"roughly normal.{caution}"
    )


def readings(result: InteractionResult, alpha: float) -> list[PlainLanguage]:
    first_levels, second_levels = result.cells.levels
    better = "higher" if result.outcome == "pass-fail" else result.setup.better
    effect = f"{second_levels[1]} instead of {second_levels[0]}"
    readings: list[PlainLanguage] = []
    if result.contrast is not None:
        c = result.contrast
        readings.append(
            interpret_effect_change(
                Difference(
                    first_levels[1], first_levels[0],
                    f"the effect of {effect} on mean {result.metric}", c.estimate, c.lower,
                    c.upper, result.setup.confidence_level,
                ),
                detected=None if c.p_value is None else c.p_value < alpha,
                fmt=lambda v: f"{v:.4g}",
                undefined=c.p_value is None,
            )
        )  # fmt: skip
    for item in result.simple_effects:
        readings.append(
            interpret_difference(
                Difference(
                    f"{second_levels[1]} on {item.level}", f"{second_levels[0]} on {item.level}",
                    f"mean {result.metric}", item.difference, item.lower, item.upper,
                    result.setup.confidence_level,
                ),
                better=better, margin=result.setup.margin,
                detected=None if item.adjusted_p is None else item.adjusted_p < alpha,
                fmt=lambda v: f"{v:.4g}",
                undefined=item.p_value is None,
            )
        )  # fmt: skip
    return readings


def _effect_row(effect: EffectTest | UntestedEffect) -> str:
    name = escape_cell(effect.name.replace(" x ", " × "))
    if isinstance(effect, UntestedEffect):
        return f"| {name} | no test: no case-to-case variation | | | | | |"
    return (
        f"| {name} | {effect.statistic:.4f} | {effect.df_numerator:g}, "
        f"{effect.df_denominator:g} | {effect.p_gg:.3g} ({effect.gg_epsilon:.3f}) | "
        f"{effect.p_hf:.3g} ({effect.hf_epsilon:.3f}) | {effect.p_value:.3g} | "
        f"{effect.generalized_eta_squared:.3f} |"
    )


def _verdict(result: InteractionResult, first: str, second: str) -> str:
    effect = result.effects[2]
    if not isinstance(effect, EffectTest):
        return (
            f"The {first} × {second} interaction could not be tested: every case shows it "
            "identically, so there is no case-to-case variation to test it against."
        )
    text = (
        f"The {first} × {second} interaction: F = {effect.statistic:.3f}, "
        f"Greenhouse-Geisser p = {effect.p_gg:.3g}. "
    )
    if result.interaction_detected:
        return text + (
            f"The effect of {second} differs between levels of {first}; read its effect at each "
            f"level of {first}, not the main effects."
        )
    return text + (
        f"No interaction was detected. That does not show the effect of {second} is the same at "
        f"every level of {first}"
        + ("; the difference-in-differences interval says how much it could differ." if
           result.contrast is not None else ".")
    )  # fmt: skip
