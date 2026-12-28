"""Markdown report: is an asset's effect consistent across models? (US-47, DR-0051)"""

from math import sqrt
from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.consistency import ConsistencyResult
from evalid.domain.interpretation import PlainLanguage


def _number(value: float) -> str:
    return f"{value:+.3g}"


def _p(value: float | None) -> str:
    return "not tested" if value is None else f"{value:.3g}"


def reading(result: ConsistencyResult) -> PlainLanguage:
    alpha = 1 - result.setup.confidence_level
    level = f"{result.setup.confidence_level * 100:g}%"
    test = result.interaction
    spread = result.heterogeneity
    tau, upper = sqrt(spread.tau2), sqrt(spread.tau2_upper)
    lowest = min(result.effects, key=lambda effect: effect.difference)
    highest = max(result.effects, key=lambda effect: effect.difference)
    asset = result.asset_level
    k = len(result.effects)
    span = (
        f"Its effect ({asset} minus {result.setup.reference}) ranges from "
        f"{_number(lowest.difference)} on {lowest.model} to {_number(highest.difference)} on "
        f"{highest.model}."
    )
    if upper > 0:
        span += (
            f" The estimated between-model standard deviation of the true effect is "
            f"{tau:.3g} ({level} interval {sqrt(spread.tau2_lower):.3g} to {upper:.3g})."
        )
    signs = result.qualitative
    if signs.p_value < alpha:
        span += (
            f" The effect changes sign (p {signs.p_value:.3g}): estimated above 0 on "
            f"{', '.join(signs.positive)} and below 0 on {', '.join(signs.negative)}."
        )
    if test.p_value < alpha:
        return PlainLanguage(
            "described",
            f"{asset}'s effect differs between the {k} models (p {test.p_value:.3g}).",
            f"{span} The effect varies between models with a standard deviation of about "
            f"{tau:.3g}; check whether a difference that size matters before configuring the "
            "asset once for every model.",
            "A difference between these models says nothing about a model not tested, and "
            "unless the sign-change test says so, it does not show that the asset hurts any "
            "model.",
        )
    if upper == 0:
        caveat = (
            "The models' effects agree more closely than sampling error alone predicts, so the "
            "interval for the between-model standard deviation collapses to 0 and gives no "
            "upper bound. That is not evidence that every model gets the same effect."
        )
    else:
        caveat = (
            "This does not show that every model gets the same effect: with these data the "
            f"between-model standard deviation could be up to {upper:.3g}."
        )
    return PlainLanguage(
        "described",
        f"No difference in {asset}'s effect between the {k} models was detected "
        f"(p {test.p_value:.3g}).",
        span,
        caveat,
    )


_ABOUT = (
    "The asset's effect (with it minus without it) is estimated on each model. The interaction "
    "test asks whether those effects differ by more than chance; the between-model standard "
    "deviation says by how much, after removing each model's sampling error; the sign-change "
    "test asks whether the asset helps some models and hurts others."
)


def _sources(result: ConsistencyResult) -> list[str]:
    """What ran, per provider and export (DR-0050)."""
    if not result.sources:
        return []
    lines = [
        "## What ran",
        "",
        "| Export | Provider | Provider id | Temperature | Seed | Runner version | Run at | "
        "Rows | Cached |",
        "|---|---|---|---:|---:|---|---|---:|---:|",
    ]
    for s in result.sources:
        cells = (
            s.file,
            s.provider,
            s.provider_id or "not shown (a path, URL or command)",
            "" if s.temperature is None else f"{s.temperature:g}",
            "" if s.seed is None else str(s.seed),
            "" if s.tool_version is None else f"Promptfoo {s.tool_version}",
            s.evaluated_at or "",
            str(s.rows),
            str(s.cached_rows),
        )
        lines.append("| " + " | ".join(escape_cell(cell) for cell in cells) + " |")
    lines += [
        "",
        "The export records each model's name or tag, not its exact build: a tag such as "
        "`latest` can point to a different model later.",
        "",
    ]
    return lines


class MarkdownConsistencyReportWriter:
    def write(self, result: ConsistencyResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: ConsistencyResult) -> str:
        setup = result.setup
        level = f"{setup.confidence_level * 100:g}%"
        test = result.interaction
        spread = result.heterogeneity
        left_out = "; ".join(f"{escape_cell(r)}: {c}" for r, c in result.left_out)
        lines = [
            f"# Is {escape_cell(result.asset_level)}'s effect on {escape_cell(result.metric)} "
            f"the same on every {escape_cell(setup.model_factor)}?",
            "",
            f"**Data:** {escape_cell(result.label)}. **Design:** {result.design}. **Effect:** "
            f"{escape_cell(result.asset_level)} minus {escape_cell(setup.reference)}."
            + (f" **Left out:** {left_out}." if left_out else ""),
            "",
            *plain_language_lines([reading(result)], _ABOUT),
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            f"## Effect on each {escape_cell(setup.model_factor)}",
            "",
            f"| {escape_cell(setup.model_factor)} | Cases | Effect | {level} interval | p | "
            "Holm-adjusted p |",
            "|---|---:|---:|---|---:|---:|",
        ]
        for effect in result.effects:
            lines.append(
                f"| {escape_cell(effect.model)} | {effect.cases} | {_number(effect.difference)} "
                f"| {_number(effect.lower)} to {_number(effect.upper)} | {_p(effect.p_value)} | "
                f"{_p(effect.adjusted_p)} |"
            )
        statistic = f"{test.statistic:.3f}"
        df = (
            f"{test.df_numerator:g}"
            if test.df_denominator is None
            else f"{test.df_numerator:g} and {test.df_denominator:g}"
        )
        epsilon = "" if test.epsilon is None else f"; Greenhouse-Geisser ε {test.epsilon:.3f}"
        signs = result.qualitative
        i2 = (
            ""
            if spread.i2 is None or spread.i2_lower is None or spread.i2_upper is None
            else f"\n| I² | {spread.i2:.0%}, {level} interval {spread.i2_lower:.0%} to "
            f"{spread.i2_upper:.0%} |"
        )
        lines += [
            "",
            "## Do the effects differ?",
            "",
            "| Measure | Value |",
            "|---|---|",
            f"| Test | {escape_cell(test.method)} |",
            f"| Statistic | {statistic} on {df} df{epsilon} |",
            f"| p | {_p(test.p_value)} |",
            f"| Between-model SD of the effect (τ) | {sqrt(spread.tau2):.3g}, {level} "
            f"{escape_cell(spread.interval)} interval {sqrt(spread.tau2_lower):.3g} to "
            f"{sqrt(spread.tau2_upper):.3g} |",
            *(
                [f"| Cochran's Q | {spread.q:.3f} on {spread.df} df |" + i2]
                if result.design == "different cases"
                else []
            ),
            "",
            "## Does the effect change sign?",
            "",
            f"| Test | {escape_cell(result.qualitative.method)} |",
            "|---|---|",
            f"| p | {result.qualitative.p_value:.3g} |",
            f"| Estimated above 0 | {escape_cell(', '.join(signs.positive) or 'none')} |",
            f"| Estimated below 0 | {escape_cell(', '.join(signs.negative) or 'none')} |",
            "",
        ]
        lines += _sources(result)
        lines += ["## Notes", ""]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Per-model effects: paired t intervals, Holm-adjusted p. Same cases: DR-0036's "
            "two-way repeated-measures ANOVA interaction; τ² = (MS_model − MSₑ)/n with an "
            "F-based interval on Greenhouse-Geisser degrees of freedom; a sign change by a "
            "Bonferroni intersection-union test. Different cases: Cochran's Q, "
            "DerSimonian-Laird τ² with Viechtbauer's (2007) Q-profile interval, I² (Higgins "
            "and Thompson) and Gail and Simon's (1985) test. See DR-0051.",
            "",
        ]
        return "\n".join(lines)
