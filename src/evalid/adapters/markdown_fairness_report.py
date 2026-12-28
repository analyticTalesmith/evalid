"""Markdown report for counterfactual pairs (US-42). Aggregates and labels only."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell as _cell
from evalid.adapters.markdown_text import write_report
from evalid.domain.fairness import CounterfactualResult, EquivalenceVerdict
from evalid.statistics.counterfactual import confidence_label

_VERDICT_LABELS: dict[EquivalenceVerdict, str] = {
    "within_margin": "Within margin",
    "beyond_margin": "Beyond margin",
    "inconclusive": "Inconclusive",
}


class MarkdownCounterfactualReportWriter:
    def write(self, result: CounterfactualResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: CounterfactualResult) -> str:
        level = confidence_label(result.confidence_level)
        margin = (
            "not declared"
            if result.margin is None
            else f"{result.margin * 100:.1f} percentage points either way, as declared"
        )
        lines = [
            "# Counterfactual fairness check",
            "",
            f"**Run:** {_cell(result.label)}",
            "",
            "## What was tested",
            "",
            f"- Attribute varied: {_cell(result.attribute)}",
            f"- Reference variant: {_cell(result.reference)} ({result.reference_cases} base cases)",
            "- Variants compared: " + ", ".join(_cell(item.variant) for item in result.variants),
            f"- Margin: {margin}",
            "- This analysis assumes each base case was run once per variant and that the "
            "variants differ only in this attribute, as the export's labels declare; the tool "
            "cannot check the wording itself. The check covers only this perturbation: other "
            "attributes, other wordings and real-world populations are not tested.",
        ]
        if result.other_attributes:
            lines.append(
                "- Other attributes in this export (not analysed here): "
                + ", ".join(_cell(name) for name in result.other_attributes)
            )
        lines += [
            "",
            "## Results by variant",
            "",
            "| Variant | Pairs | Passed only with reference | Passed only with variant "
            f"| Flip rate ({level} interval) | Pass-rate difference ({level} interval) "
            "| McNemar p | Holm-adjusted p |" + (" Verdict |" if result.margin is not None else ""),
            "|---|---:|---:|---:|---:|---:|---:|---:|"
            + ("---|" if result.margin is not None else ""),
        ]
        for item in result.variants:
            flips = item.flip_rate
            difference = item.difference
            row = (
                f"| {_cell(item.variant)} | {item.pairs} | {item.reference_only_pass} "
                f"| {item.variant_only_pass} "
                f"| {flips.estimate:.1%} [{flips.lower:.1%}, {flips.upper:.1%}] "
                f"| {difference.estimate:+.1%} [{difference.lower:+.1%}, "
                f"{difference.upper:+.1%}] "
                f"| {item.mcnemar.p_value:.3g} | {item.adjusted_p_value:.3g} |"
            )
            if item.verdict is not None:
                row += f" {_VERDICT_LABELS[item.verdict]} |"
            lines.append(row)
        lines += ["", "## What the results support", ""]
        for item in result.variants:
            lines.append(f"- **{_cell(item.variant)}:** {_cell(item.explanation)}")
            if item.excluded_error_pairs or item.missing_pairs:
                lines.append(
                    f"  - Not compared: {item.excluded_error_pairs} pairs with an error, "
                    f"{item.missing_pairs} base cases missing this variant or the reference."
                )
        lines += [
            "",
            "## Interpretation limits",
            "",
            "- No result here demonstrates fairness. A difference not detected may "
            "be too small for this many pairs to reveal.",
            "- Flip rate counts pairs whose outcome changed in either direction. The "
            "pass-rate difference is the variant minus the reference (Newcombe method 10). "
            f"P-values use the exact McNemar test, {result.adjustment}-adjusted across the "
            "variants of this attribute.",
            "- Each variant ran once, so flips include run-to-run variation that would occur "
            "even with an identical prompt. The flip rate is therefore an upper bound on flips "
            "caused by the attribute; no reference-against-reference rerun was made. The "
            "McNemar test compares flip directions, which such noise affects equally.",
            "- Intervals and margin verdicts are per variant and not adjusted across variants; "
            "only the p-values are. When the test and the interval disagree, the explanation "
            "says so.",
            "- A detected difference shows that outcomes changed with the attribute for these "
            "cases; it does not show why, or how often it happens for real users.",
        ]
        if result.margin is not None:
            lines += [
                f"- The margin verdict checks the {level} interval against the margin either "
                "way. At 95% this equals two one-sided tests at 2.5% each, stricter than the "
                "common 90%-interval convention.",
                '- "Within margin" concerns the net pass rate. A net difference within the '
                "margin can still hide individual cases flipping in both directions; read it "
                "with the flip rate.",
            ]
        return "\n".join(lines) + "\n"
