"""Markdown report for score reliability (US-24, DR-0018). No cutoff labels."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.reliability import IccEstimate, ReliabilityResult

RATERS_MEANING = {
    "random": (
        "Raters were declared **random**: they stand for a wider pool of comparable raters "
        "or judges, so the figures describe a score from any such rater."
    ),
    "fixed": (
        "Raters were declared **fixed**: these exact raters are always used, so the figures "
        "describe scores from them only and do not carry over to other raters."
    ),
}
AGREEMENT_MEANING = {
    "absolute": (
        "Agreement was declared **absolute**: scores are read against a fixed threshold or "
        "compared across raters, so a rater who is consistently more lenient or harsher "
        "counts as error."
    ),
    "consistency": (
        "Agreement was declared **consistency**: only the ordering of cases matters, so a "
        "constant offset between raters does not count as error. Do not use these figures if "
        "scores are compared with a fixed threshold."
    ),
}


SEM_MEANING = {
    ("random", "absolute"): (
        "roughly how far a score typically sits from the case's long-run mean over "
        "comparable raters, counting each rater's leniency or harshness as error."
    ),
    ("random", "consistency"): (
        "roughly how far a score typically sits from the case's long-run mean over "
        "comparable raters once each rater's constant offset is removed."
    ),
    ("fixed", "absolute"): (
        "roughly how far a score typically sits from the case's mean over these raters. "
        "It follows the McGraw and Wong absolute form, so each rater's offset counts as error "
        "even for the mean of these same raters, where the offsets in fact average out; "
        "rater-by-case differences cannot be separated from noise and also count as error."
    ),
    ("fixed", "consistency"): (
        "roughly how far a score typically sits from the case's mean over these raters once "
        "each rater's constant offset is removed; rater-by-case differences cannot be "
        "separated from noise and count as error."
    ),
}


class MarkdownReliabilityReportWriter:
    def write(self, result: ReliabilityResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: ReliabilityResult) -> str:
        setup = result.setup
        level = f"{result.confidence_level * 100:g}%"
        k = len(result.raters)
        lines = [
            "# Score reliability across raters",
            "",
            f"**Ratings:** {escape_cell(result.label)}"
            + ("" if setup.dimension is None else f" — dimension {escape_cell(setup.dimension)}"),
            "",
            "## Design",
            "",
            f"- Two-way crossed design: {result.complete_cases} cases, each scored by the same "
            f"{k} raters ({', '.join(escape_cell(r) for r in result.raters)}).",
            f"- {_cases(result.dropped_cases)} not scored by every rater "
            f"{'was' if result.dropped_cases == 1 else 'were'} dropped.",
            "- Scores are treated as interval numbers; an ordinal rubric is assumed to have "
            "roughly equal steps.",
        ]
        if setup.excluded_raters:
            lines.append(
                "- Raters left out (`--exclude-rater`): "
                + ", ".join(escape_cell(name) for name in setup.excluded_raters)
                + f"; {result.excluded_ratings} ratings not analysed."
            )
        lines.extend(
            ["", f"- {RATERS_MEANING[setup.raters]}", f"- {AGREEMENT_MEANING[setup.agreement]}", ""]
        )
        lines.extend(f"- **Warning:** {warning}" for warning in result.warnings)
        if result.warnings:
            lines.append("")
        lines.extend(
            [
                "## Reliability",
                "",
                f"| Score used | Form | Estimate | {level} interval | SEM (score units) |",
                "|---|---|---:|---|---:|",
                _row("One rater's score", result.single, result.sem_single),
                _row(f"Mean of {k} raters' scores", result.average, result.sem_average),
                "",
                "The ICC is the share of score variance that comes from real differences "
                "between cases. The standard error of measurement (SEM) is in score units: "
                + SEM_MEANING[setup.raters, setup.agreement],
                "",
            ]
        )
        lines.extend(f"- {note}" for note in result.notes)
        if result.notes:
            lines.append("")
        total = (
            max(result.case_variance, 0)
            + max(result.rater_variance, 0)
            + max(result.residual_variance, 0)
        )
        lines.extend(
            [
                "## Where the variance comes from",
                "",
                "| Source | Variance | Share |",
                "|---|---:|---:|",
                _share("Cases (real differences)", result.case_variance, total),
                _share("Raters (leniency or harshness)", result.rater_variance, total),
                _share("Residual (rater-by-case and noise)", result.residual_variance, total),
                "",
                f"For comparison, the one-way {result.one_way.name}, which ignores which rater "
                f"gave which score, is {_value(result.one_way.estimate)} "
                f"{_interval(result.one_way)}.",
                "",
                "## Raters on the complete cases",
                "",
                "| Rater | Cases scored (all) | Mean (complete cases) | SD (complete cases) |",
                "|---|---:|---:|---:|",
            ]
        )
        lines.extend(
            f"| {escape_cell(s.rater)} | {s.cases} | {s.mean:.3f} | {s.sd:.3f} |"
            for s in result.rater_summaries
        )
        lines.extend(
            [
                "",
                "A rater whose mean differs from the others is lenient or harsh; one with a much "
                "smaller SD may be keeping to the middle of the scale.",
                "",
                "## Interpretation limits",
                "",
                "- No reliability cutoff is applied. What counts as enough depends on how the "
                "scores are used and what an error costs; compare the interval and the SEM "
                "with your own tolerance.",
                "- Intervals assume the normal two-way model (McGraw and Wong 1996); the "
                "absolute-agreement interval uses approximate degrees of freedom.",
                "- Reliability is not validity: raters can agree and all be wrong.",
                "- Only raters and cases are modelled. Repeated runs of a judge, rubric items "
                "or occasions are not separated (generalizability theory is planned for "
                "rung 5).",
            ]
        )
        return "\n".join(lines) + "\n"


def _row(name: str, estimate: IccEstimate, sem: float) -> str:
    return (
        f"| {name} | {estimate.name} | {_value(estimate.estimate)} | "
        f"{_interval(estimate)} | {sem:.3f} |"
    )


def _value(value: float | None) -> str:
    return "not estimable" if value is None else f"{value:.3f}"


def _interval(estimate: IccEstimate) -> str:
    if estimate.lower is None or estimate.upper is None:
        return "no interval"
    return f"[{estimate.lower:.3f}, {estimate.upper:.3f}]"


def _cases(count: int) -> str:
    return f"{count} case" if count == 1 else f"{count} cases"


def _share(name: str, variance: float, total: float) -> str:
    share = "—" if total <= 0 else f"{max(variance, 0) / total:.1%}"
    note = " (negative estimate, taken as 0)" if variance < 0 else ""
    return f"| {name}{note} | {variance:.3f} | {share} |"
