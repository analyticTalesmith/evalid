"""Markdown report for a generalizability study (DR-0021)."""

from math import inf, sqrt
from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.generalizability import SOURCE_NAMES, DStudyRow, GResult

MEANINGS = {
    "p": "How much cases truly differ: the signal.",
    "r": "Some raters score higher across the board.",
    "o": "Some runs score higher across the board.",
    "pr": "Raters rank the cases differently.",
    "po": "A case's score moves from run to run.",
    "ro": "A rater's overall level shifts between runs.",
    "pro": "What no simpler source explains.",
}


def _size(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def _interval(lower: float | None, upper: float | None) -> str:
    if lower is None or upper is None:
        return "—"
    top = "unbounded" if upper == inf else f"{upper:.4g}"
    return f"[{lower:.4g}, {top}]"


def _coefficient(value: float, lower: float, upper: float) -> str:
    return f"{value:.3f} [{lower:.3f}, {upper:.3f}]"


class MarkdownGeneralizabilityReportWriter:
    def write(self, result: GResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: GResult) -> str:
        level = f"{result.confidence_level * 100:g}%"
        observed = next(row for row in result.d_study if row.observed)
        lines = [
            "# Generalizability study",
            "",
            f"**Scores:** {escape_cell(result.label)}"
            + (
                f", dimension {escape_cell(result.setup.dimension)}"
                if result.setup.dimension
                else ""
            )
            + f" — design {result.design}.",
            f"**Complete cases:** {result.complete_cases} (scored by every rater in every run); "
            f"{_size(result.dropped_cases, 'incomplete case')} left out; "
            f"{_size(result.blank_scores, 'blank score')} not counted.",
            "**Raters:** "
            + ", ".join(escape_cell(name) for name in result.raters)
            + (
                f" ({_size(result.excluded_scores, 'score')} from "
                + ", ".join(escape_cell(name) for name in result.setup.excluded_raters)
                + " excluded)"
                if result.setup.excluded_raters
                else ""
            )
            + ".",
            (
                "**Runs:** " + ", ".join(escape_cell(name) for name in result.runs) + "."
                if result.runs
                else "**Runs:** one score per rater and case (no run column)."
            ),
            "",
            "## Summary",
            "",
            f"Averaging {self._design_size(observed)} as scored here:",
            "",
            "- **Generalizability (Eρ²) "
            + _coefficient(
                observed.generalizability,
                observed.generalizability_lower,
                observed.generalizability_upper,
            )
            + ":** how well the averaged scores rank cases.",
            "- **Dependability (Φ) "
            + _coefficient(
                observed.dependability, observed.dependability_lower, observed.dependability_upper
            )
            + ":** "
            "how well they place cases against a fixed threshold, such as a pass mark.",
            f"- **Standard error of measurement:** ±{sqrt(observed.relative_error):.3g} for "
            f"ranking, ±{sqrt(observed.absolute_error):.3g} against a threshold, in score units.",
            "",
            "Φ is never above Eρ²: an absolute decision also suffers when raters or runs shift "
            "everyone's score. No cutoff is applied; what is good enough depends on the use.",
            "",
        ]
        lines.extend(f"- **Warning:** {warning}" for warning in result.warnings)
        if result.warnings:
            lines.append("")
        lines += self._components(result, level)
        lines += self._d_study(result, level)
        lines += ["## Notes", ""]
        lines.extend(f"- {note}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Variance components are estimated from the random-effects ANOVA by expected "
            "mean squares on complete cases (Brennan 2001, ch. 3). Component intervals use "
            "Satterthwaite's approximation (Brennan 2001, sec. 6.1). D-study coefficients "
            "treat raters and runs as random samples and use the components, counting "
            "negatives as 0. Their intervals come from a parametric bootstrap "
            f"({result.setup.resamples:,} simulations, seed {result.setup.seed}) that assumes "
            "normal effects. DR-0021 records the reference checks.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _design_size(row: DStudyRow) -> str:
        parts: list[str] = []
        if row.raters > 1:
            parts.append(_size(row.raters, "rater"))
        if row.runs > 1:
            parts.append(_size(row.runs, "run"))
        return " × ".join(parts) or "one score"

    @staticmethod
    def _components(result: GResult, level: str) -> list[str]:
        total = sum(max(c.estimate, 0.0) for c in result.components)
        highest = result.components[-1].source
        lines = [
            "## Where the variance comes from (G study)",
            "",
            f"| Source | Meaning | Variance | Share | {level} interval |",
            "|---|---|---:|---:|---|",
        ]
        for component in result.components:
            name = SOURCE_NAMES[component.source]
            meaning = MEANINGS[component.source]
            if component.source == highest:
                name += ", with residual"
                meaning = (
                    meaning
                    if component.source == "pro"
                    else (meaning + " Also holds residual error.")
                )
            share = max(component.estimate, 0.0) / total if total else 0.0
            lines.append(
                f"| {name} | {meaning} | {component.estimate:.4g} | {share:.1%} | "
                f"{_interval(component.lower, component.upper)} |"
            )
        lines += [
            "",
            "Shares are of one score's total variance, counting negative estimates as 0. "
            "A dash means no interval: the estimate is not positive, or it rests on less than "
            "one effective degree of freedom and is too uncertain to bound.",
            "",
        ]
        return lines

    @staticmethod
    def _d_study(result: GResult, level: str) -> list[str]:
        lines = [
            "## If you averaged more raters or runs (D study)",
            "",
            "Each row projects the coefficients for scores averaged over that many raters and "
            "runs. The row marked * is the design scored here.",
            "",
            f"| Raters | Runs | Eρ² | {level} interval | Φ | {level} interval | SEM ranking | "
            "SEM threshold |",
            "|---:|---:|---:|---|---:|---|---:|---:|",
        ]
        for row in result.d_study:
            mark = " *" if row.observed else ""
            lines.append(
                f"| {row.raters}{mark} | {row.runs}{mark} | {row.generalizability:.3f} | "
                f"[{row.generalizability_lower:.3f}, {row.generalizability_upper:.3f}] | "
                f"{row.dependability:.3f} | "
                f"[{row.dependability_lower:.3f}, {row.dependability_upper:.3f}] | "
                f"{sqrt(row.relative_error):.3g} | {sqrt(row.absolute_error):.3g} |"
            )
        lines.append("")
        return lines
