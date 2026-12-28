"""Markdown report for rater agreement (US-12, DR-0014). No notes or rating text beyond labels."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.agreement import AgreementResult, DimensionAgreement, Estimate


class MarkdownAgreementReportWriter:
    def write(self, result: AgreementResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: AgreementResult) -> str:
        blank = result.blank_ratings
        lines = [
            "# Rater agreement",
            "",
            f"**Ratings:** {escape_cell(result.label)}",
            "",
            f"- Scale: {result.scale} (declared, applies to every dimension).",
            f"- {blank} blank {'rating' if blank == 1 else 'ratings'} (not rated) "
            f"{'was' if blank == 1 else 'were'} not analysed.",
            "- Adjudication protocol: "
            + (
                escape_cell(result.adjudication)
                if result.adjudication
                else "No adjudication protocol was declared. Settle the disagreements listed "
                "below by a stated rule before using these ratings as references "
                "(`--adjudication`)."
            ),
        ]
        if result.excluded_raters:
            lines.append(
                "- Raters left out (`--exclude-rater`): "
                + ", ".join(escape_cell(name) for name in result.excluded_raters)
                + f"; {result.excluded_ratings} ratings not analysed. The blank-rating count "
                "above includes any blanks from these raters."
            )
        lines.append("")
        for dimension in result.dimensions:
            lines.extend(_dimension(dimension, result.scale))
        if result.skipped:
            lines.extend(["## Dimensions not analysed", ""])
            lines.extend(
                f"- {'All ratings' if item.dimension is None else escape_cell(item.dimension)}"
                f": {item.pairable_cases} case(s) rated by two or more raters; at least two "
                "are needed."
                for item in result.skipped
            )
            lines.append("")
        kappa_limits = (
            [
                "- Cohen's kappa depends on how common each category is. When one category "
                "dominates, kappa can be low despite high raw agreement; read the rating counts.",
                "- The kappa interval is a large-sample approximation. In simulation it "
                "covered about 94% at 120 cases with 40% positives, about 92% at 30 cases, "
                "and about 87% at 30 cases with 10% positives; warnings above flag small or "
                "skewed dimensions.",
            ]
            if result.scale == "nominal"
            else []
        )
        lines.extend(
            [
                "## Interpretation limits",
                "",
                "- Agreement is reliability, not validity: raters can agree and both be wrong. "
                "Accuracy needs a reference standard (judge calibration, US-25).",
                "- The analysis assumes each rater rated independently, without seeing the "
                "others' ratings. The file cannot show whether they did.",
                "- Raw agreement is the share of pairable ratings matched by another rating of "
                "the same case (Krippendorff's observed agreement). With two ratings per case "
                "it is the share of cases where the raters agree.",
                *kappa_limits,
                f"- Krippendorff's alpha and multi-rater raw agreement intervals resample cases "
                f"({result.bootstrap_iterations} resamples, seed {result.seed}); with few cases "
                "they are rough.",
                "- Case-type rows are descriptive, with no chance correction or interval.",
                "- Each dimension is analysed on its own; dimensions are never pooled.",
            ]
        )
        return "\n".join(lines) + "\n"


def _dimension(dimension: DimensionAgreement, scale: str) -> list[str]:
    title = "All ratings" if dimension.dimension is None else escape_cell(dimension.dimension)
    single = dimension.single_rated_cases
    lines = [
        f"## Dimension: {title}" if dimension.dimension is not None else f"## {title}",
        "",
        f"Raters: {', '.join(escape_cell(rater) for rater in dimension.raters)}. "
        f"{dimension.pairable_cases} cases rated by two or more raters "
        f"({dimension.pairable_ratings} ratings); {single} "
        f"{'case' if single == 1 else 'cases'} rated by one rater only, excluded"
        + (
            f" (raters only on those cases: "
            f"{', '.join(escape_cell(rater) for rater in dimension.unpaired_raters)})."
            if dimension.unpaired_raters
            else "."
        ),
        "",
        "| Measure | Value | Interval | Method |",
        "|---|---:|---|---|",
        f"| Raw agreement | {dimension.raw_agreement.estimate:.1%} "
        f"| {_interval(dimension.raw_agreement, percent=True)} "
        f"| {dimension.raw_agreement.method} |",
    ]
    if dimension.kappa is not None:
        lines.append(
            f"| Cohen's kappa | {dimension.kappa.estimate:.3f} | {_interval(dimension.kappa)} "
            f"| {dimension.kappa.method} |"
        )
    if dimension.alpha is not None:
        lines.append(
            f"| Krippendorff's alpha ({scale}) | {dimension.alpha.estimate:.3f} "
            f"| {_interval(dimension.alpha)} | {dimension.alpha.method} |"
        )
    lines.append("")
    warnings = [f"- **Warning:** {warning}" for warning in dimension.warnings]
    lines.extend(warnings + ([""] if warnings else []))
    notes = [
        note
        for note in (
            dimension.raw_agreement.note,
            dimension.kappa.note if dimension.kappa else dimension.kappa_note,
            dimension.alpha.note if dimension.alpha else dimension.alpha_note,
        )
        if note
    ]
    lines.extend([f"- {note}" for note in notes] + ([""] if notes else []))
    labels = dimension.categories
    lines.extend(
        [
            "### Ratings by rater (cases rated by two or more raters)",
            "",
            "| Rater | " + " | ".join(escape_cell(label) for label in labels) + " |",
            "|---|" + "---:|" * len(labels),
        ]
    )
    for counts in dimension.rater_counts:
        tally = dict(counts.counts)
        lines.append(
            f"| {escape_cell(counts.rater)} | "
            + " | ".join(str(tally.get(label, 0)) for label in labels)
            + " |"
        )
    lines.append("")
    if dimension.by_case_type:
        lines.extend(
            [
                "### Disagreement by case type",
                "",
                "| Case type | Cases | Cases with disagreement | Raw agreement |",
                "|---|---:|---:|---:|",
                *(
                    f"| {escape_cell(row.case_type)} | {row.cases} | {row.disagreeing_cases} "
                    f"| {row.raw_agreement:.1%} |"
                    for row in dimension.by_case_type
                ),
                "",
            ]
        )
    lines.extend(
        [
            f"### Cases to adjudicate ({len(dimension.disagreements)})",
            "",
            ", ".join(escape_cell(case) for case in dimension.disagreements)
            or "None: every case with two or more ratings agrees.",
            "",
        ]
    )
    return lines


def _interval(estimate: Estimate, *, percent: bool = False) -> str:
    if estimate.lower is None or estimate.upper is None:
        return "none (see note)"
    if percent:
        return f"[{estimate.lower:.1%}, {estimate.upper:.1%}]"
    return f"[{estimate.lower:.3f}, {estimate.upper:.3f}]"
