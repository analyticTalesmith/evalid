"""Markdown report for categorical outcomes across independent groups (US-34, DR-0028)."""

from pathlib import Path

from evalid.adapters.markdown_plain_language import plain_language_lines
from evalid.adapters.markdown_text import escape_cell, one_sided_bounds_note, write_report
from evalid.domain.categorical import CategoricalResult
from evalid.domain.interpretation import PlainLanguage, figure, interpret_omnibus

_ABOUT = (
    "Pearson's χ² test (or an exact test when expected counts are small) asks whether the "
    "share of each outcome differs between independent groups of units; Cramér's V measures "
    "how strongly the outcome depends on the group, from 0 (not at all) to 1. It assumes each "
    "unit is independent of the others and belongs to one group."
)


_TESTS = {
    "chi-square": "the χ² test",
    "Fisher-Freeman-Halton exact": "the exact test",
    "Fisher-Freeman-Halton Monte Carlo": "a Monte Carlo estimate of the exact test",
}


def reading(result: CategoricalResult, alpha: float) -> PlainLanguage:
    """The verdict comes from the test that gave the p-value. Cramér's V's interval, at
    1 - 2 alpha, agrees with the χ² test by construction; after the exact or Monte Carlo test
    it can still disagree, so it is then quoted only when it agrees, and marked approximate."""
    level = f"{result.v_level * 100:g}%"
    detected = result.p_value < alpha
    agrees = detected == (result.v_lower > 0)
    rough = "" if result.method == "chi-square" else "approximate "
    interval = (
        f" Cramér's V's {rough}{level} interval is {figure(result.v_lower)} to "
        + ("an upper end the data cannot estimate" if result.v_upper_is_floor
           else figure(result.v_upper))
        + "."
        if agrees
        else " Cramér's V's interval, from the χ² approximation, does not agree with the test "
        "here, so it is not quoted; rely on the test."
    )  # fmt: skip
    if result.v_upper_is_floor or not agrees:
        largest = None
    else:
        largest = f"Cramér's V could still be as large as {figure(result.v_upper)}" + (
            "" if result.method == "chi-square" else " (approximate)"
        )
    return interpret_omnibus(
        groups="the groups",
        quantity="outcome shares",
        detected=detected,
        effect=f"Cramér's V {figure(result.cramers_v)}; {_TESTS[result.method]}, "
        f"p {result.p_value:.3g}",
        largest=largest,
        detail=_departure(result) + interval,
    )


def _departure(result: CategoricalResult) -> str:
    """The cell whose count departs most, in adjusted residuals, from what equal groups would
    give; with two groups each column's two cells tie, so the column is described."""
    i, j = max(
        ((i, j) for i, row in enumerate(result.cells) for j in range(len(row))),
        key=lambda ij: abs(result.cells[ij[0]][ij[1]].adjusted_residual),
    )
    residual = result.cells[i][j].adjusted_residual
    outcome = result.outcomes[j]
    if len(result.groups) == 2:
        up, down = (i, 1 - i) if residual > 0 else (1 - i, i)
        return (
            f"The outcome that departs most from what equal groups would give is {outcome}: "
            f"{result.groups[up].name} gives it more often and {result.groups[down].name} less "
            f"often (adjusted residual ±{abs(residual):.2f})."
        )
    direction = "more often" if residual > 0 else "less often"
    return (
        f"The cell that departs most from what equal groups would give: "
        f"{result.groups[i].name} gives {outcome} {direction} (adjusted residual "
        f"{residual:+.2f})."
    )


def _units(count: int) -> str:
    return f"{count} unit" + ("" if count == 1 else "s")


class MarkdownCategoricalReportWriter:
    def write(self, result: CategoricalResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: CategoricalResult) -> str:
        level = f"{result.setup.confidence_level * 100:g}%"
        alpha = 1 - result.setup.confidence_level
        names = ", ".join(f"**{escape_cell(g.name)}**" for g in result.groups)
        lines = [
            "# Categorical outcomes across independent groups",
            "",
            f"**Data:** {escape_cell(result.label)}. **Compared groups (pre-specified):** "
            f"{names}. **Units:** {result.units}; {_units(result.left_out)} in other groups "
            "left out.",
            "",
            *plain_language_lines([reading(result, alpha)], _ABOUT),
            "## Result",
            "",
            self._summary(result, alpha),
            "",
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        p = f"{result.p_value:.3g}"
        if result.monte_carlo_se is not None:
            p += f" (Monte Carlo SE {result.monte_carlo_se:.2g})"
        lines += [
            "| Measure | Value |",
            "|---|---|",
            f"| Test | {self._method(result)} |",
            f"| Pearson χ² | {result.statistic:.3f} on {result.df} df |",
            f"| p-value | {p} |",
            f"| Expected counts below 5 | {result.sparse_cells} of {result.cells_total} |",
            f"| Cramér's V | {result.cramers_v:.3f}, {result.v_level * 100:g}% interval "
            f"[{result.v_lower:.3f}, {result.v_upper:.3f}] |",
            "",
            "Cramér's V runs from 0 (no association) to 1 (each group has its own outcome). "
            + one_sided_bounds_note(
                result.v_level,
                "χ² test"
                if result.method == "chi-square"
                else f"χ² test (not {_TESTS[result.method]}, which gives this report's verdict)",
                upper_is_bound=not result.v_upper_is_floor,
            )
            + MarkdownCategoricalReportWriter._interval_caveats(result),
            "",
            "## Outcome shares by group",
            "",
            "| Group | Units | "
            + " | ".join(f"{escape_cell(o)} ({level} interval)" for o in result.outcomes)
            + " |",
            "|---|---:|" + "---|" * len(result.outcomes),
        ]
        for group in result.groups:
            shares = " | ".join(
                f"{s.count} ({s.share:.1%}) [{s.lower:.1%}, {s.upper:.1%}]" for s in group.shares
            )
            lines.append(f"| {escape_cell(group.name)} | {group.total} | {shares} |")
        lines += [
            "",
            "## Cells",
            "",
            "Observed and expected counts (if the groups did not differ), with the adjusted "
            "standardised residual (Agresti 2007), which is about standard normal for a cell "
            "that fits.",
            "",
            "| Group | Outcome | Observed | Expected | Adjusted residual |",
            "|---|---|---:|---:|---:|",
        ]
        for group, row in zip(result.groups, result.cells, strict=True):
            for outcome, cell in zip(result.outcomes, row, strict=True):
                lines.append(
                    f"| {escape_cell(group.name)} | {escape_cell(outcome)} | {cell.observed} | "
                    f"{cell.expected:.2f} | {cell.adjusted_residual:+.2f} |"
                )
        lines += ["", "## Notes", ""]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Pearson's χ² test of independence without continuity correction; when any "
            "expected count is below 1 or more than 20% are below 5, the Fisher-Freeman-Halton "
            "exact test (network enumeration; a seeded Monte Carlo permutation estimate if the "
            "enumeration is too large). Cramér's V with an interval from the noncentral χ² "
            "(Smithson 2003), two-sided at 1 − 2α so that each end is a one-sided bound at "
            "1 − α (Steiger 2004; the R package effectsize gives the lower one by default); "
            "Wilson intervals for shares at 1 − α. DR-0028 and its amendment record the "
            "reference checks.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _method(result: CategoricalResult) -> str:
        if result.method == "chi-square":
            return "Pearson χ² (expected counts large enough)"
        why = "χ² approximation unreliable with these expected counts"
        return f"{result.method} ({why})"

    @staticmethod
    def _interval_caveats(result: CategoricalResult) -> str:
        caveats = ""
        if result.v_upper_is_floor:
            caveats += (
                f" This time the upper end, {result.v_upper:.2f}, is not a confidence bound "
                "but this method's floor, √(df / (n (k − 1))): the χ² statistic is smaller than "
                "chance alone usually gives, so the interval cannot be inverted at that end."
            )
        if result.method != "chi-square":
            caveats += (
                " The interval for V relies on the χ² approximation, which these sparse "
                "expected counts make rough."
            )
        return caveats

    @staticmethod
    def _summary(result: CategoricalResult, alpha: float) -> str:
        test = {
            "chi-square": "the χ² test",
            "Fisher-Freeman-Halton exact": "the exact test",
            "Fisher-Freeman-Halton Monte Carlo": "a Monte Carlo estimate of the exact test",
        }[result.method]
        if result.p_value < alpha:
            return (
                f"A difference in outcome distribution between the groups was detected "
                f"({test}, p {result.p_value:.3g} < {alpha:g}). Cramér's V is "
                f"{result.cramers_v:.2f}; the cells with large adjusted residuals show where."
            )
        room = (
            "the data are too few to say how large a difference they still allow (see the "
            "interval for Cramér's V)"
            if result.v_upper_is_floor
            else f"Cramér's V could still be as large as {result.v_upper:.2f}"
        )
        return (
            f"No difference in outcome distribution was detected at the {alpha:g} level "
            f"({test}, p {result.p_value:.3g}). That does not mean the groups match: {room}."
        )
