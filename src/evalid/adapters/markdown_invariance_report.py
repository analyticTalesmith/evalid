"""Markdown report for measurement invariance as multi-group 2PL (DR-0026)."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.invariance import GroupModel, InvarianceResult, LevelTest

LEVEL = 0.05


def _se(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


def _mean(result: InvarianceResult, focal: str) -> str:
    if result.focal_mean is None or result.focal_sd is None:
        if len(result.anchors) < 2:
            return (
                f"Fewer than 2 anchor items remain, so {focal}'s mean and SD cannot be "
                "estimated on a common scale."
            )
        return f"The anchor model did not converge, so {focal}'s mean and SD are not given."

    anchors = ", ".join(escape_cell(a) for a in result.anchors)
    return (
        f"With {len(result.anchors)} anchor items held equal ({anchors}), {focal}'s mean is "
        f"{result.focal_mean:+.2f} (SE {_se(result.focal_mean_se)}) and its SD "
        f"{result.focal_sd:.2f} (SE {_se(result.focal_sd_se)}), in reference SDs."
    )


def _test(test: LevelTest) -> str:
    verdict = "rejected" if test.p_value < LEVEL else "not rejected"
    return f"| {test.name} | {test.chi2:.2f} | {test.df} | {test.p_value:.3g} | {verdict} |"


class MarkdownInvarianceReportWriter:
    def write(self, result: InvarianceResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: InvarianceResult) -> str:
        reference = escape_cell(result.setup.reference)
        focal = escape_cell(result.setup.focal)
        lines = [
            "# Measurement invariance (multi-group 2PL)",
            "",
            f"**Scores:** {escape_cell(result.label)} — {len(result.items)} items scored 0 or 1.",
            f"**Groups:** reference **{reference}** ({result.reference_subjects} subjects), "
            f"focal **{focal}** ({result.focal_subjects}).",
            f"**Left out:** {result.other_group} in other groups, {result.without_group} "
            f"without a group, {result.without_scores} in either group with no scores; "
            f"{result.partial_subjects} kept with some items missing; {result.blank_scores} "
            "blank scores.",
            "",
            "## Summary",
            "",
            self._summary(result, reference, focal),
            "",
        ]
        lines.extend(f"- **Warning:** {escape_cell(w)}" for w in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            "## Models",
            "",
            "| Model | Parameters | Log-likelihood | AIC | BIC |",
            "|---|---:|---:|---:|---:|",
            *(self._model_row(m) for m in (result.configural, result.metric, result.scalar)),
            "",
            "| Test | χ² | df | p | At 0.05 |",
            "|---|---:|---:|---:|---|",
            _test(result.metric_test),
            _test(result.scalar_test),
            "",
            "Metric invariance means each item separates abilities equally sharply in both "
            "groups; scalar invariance adds that each item is equally hard at the same "
            "ability. The reference group's ability has mean 0 and SD 1. " + _mean(result, focal),
            "",
            "## Items",
            "",
            f"Each row tests that item's a and b for {focal} against "
            + (
                "the anchor items left after the first stage"
                if result.purified
                else "all other items as anchors (first stage only)"
            )
            + " (likelihood-ratio test on 2 df, Holm-adjusted across items; see the notes on "
            "purification). Gap in P(1): "
            f"{focal} minus {reference} chance of scoring 1 at the same ability, averaged over "
            f"{focal}'s abilities; negative means harder for {focal}. The absolute gap also "
            "counts differences that change direction with ability.",
            "",
            f"| Item | {reference} share 1 | {focal} share 1 | a ({reference} / {focal}) | "
            f"b ({reference} / {focal}) | Gap in P(1) | Absolute gap | χ² | p (Holm) |",
            "|---|---:|---:|---|---|---:|---:|---:|---:|",
        ]
        for item in result.items:
            holm = f"{item.p_holm:.3g}"
            lines.append(
                f"| {escape_cell(item.item)} | {item.reference_share:.3f} | "
                f"{item.focal_share:.3f} | {item.reference_a:.2f} / {item.focal_a:.2f} | "
                f"{item.reference_b:.2f} / {item.focal_b:.2f} | {item.signed_difference:+.3f} | "
                f"{item.unsigned_difference:.3f} | {item.chi2:.2f} | {holm} |"
            )
        lines += ["", "## Notes", ""]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Two-group 2PL by marginal maximum likelihood (DR-0025 quadrature and optimiser), "
            "reference ability N(0, 1) and focal ability N(μ, σ²): configural (all item "
            "parameters free per group, both N(0, 1)), metric (equal a; σ free), scalar (equal "
            "a and b; μ and σ free), and per-item likelihood-ratio tests (Thissen, Steinberg "
            "and Wainer 1988) with one purification step. DR-0026 records the reference "
            "checks.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _summary(result: InvarianceResult, reference: str, focal: str) -> str:
        flagged = [escape_cell(i.item) for i in result.items if i.p_holm < LEVEL]
        items = (
            " Items that behave differently (Holm p < 0.05): " + ", ".join(flagged) + "."
            if flagged
            else " No single item behaves differently at Holm p < 0.05."
        )
        if result.comparable and result.focal_mean is not None:
            return (
                "Neither metric nor scalar invariance is rejected and no item is flagged. "
                "Comparing the groups' scores is supported by these tests, which is not proof "
                f"of invariance: {focal}'s mean ability is {result.focal_mean:+.2f} reference "
                f"SDs (SE {_se(result.focal_mean_se)})." + items
            )
        if not result.converged:
            return (
                "A fit did not converge (see the warnings), so the group comparison is not "
                "treated as supported." + items
            )
        levels_hold = result.metric_test.p_value >= LEVEL and result.scalar_test.p_value >= LEVEL
        opening = (
            "Neither overall test rejects invariance, but single items do, so a difference "
            f"in {reference} and {focal} total scores may reflect those items rather than "
            "the groups."
            if levels_hold
            else "Invariance is rejected: some items do not measure the same way in "
            f"{reference} and {focal}, so a difference in their total scores may reflect the "
            "items rather than the groups."
        )
        if result.focal_mean is None:
            return (
                opening + items + " Too few anchor items remain to compare the groups' "
                "abilities at all."
            )
        return (
            opening + items + f" Holding only the {len(result.anchors)} anchor items equal, "
            f"{focal}'s mean ability is {result.focal_mean:+.2f} reference SDs (SE "
            f"{_se(result.focal_mean_se)}); that comparison rests on the anchors themselves "
            "being invariant, and they were chosen from these data."
        )

    @staticmethod
    def _model_row(model: GroupModel) -> str:
        return (
            f"| {model.name} | {model.parameters} | {model.log_likelihood:.2f} | "
            f"{model.aic:.2f} | {model.bic:.2f} |"
        )
