"""Markdown report for Mantel-Haenszel DIF (DR-0024). DIF flags items; it does not prove bias."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.dif import DifItem, DifResult
from evalid.statistics.dif import ETS_LEVEL

CATEGORY = {"A": "A (negligible)", "B": "B (moderate)", "C": "C (large)"}


def _size(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def _signed(value: float | None) -> str:
    return "—" if value is None else f"{value:+.2f}"


class MarkdownDifReportWriter:
    def write(self, result: DifResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: DifResult) -> str:
        reference = escape_cell(result.setup.reference)
        focal = escape_cell(result.setup.focal)
        level = f"{result.confidence_level * 100:g}%"
        lines = [
            "# Differential item functioning (Mantel-Haenszel)",
            "",
            f"**Scores:** {escape_cell(result.label)} — {_size(len(result.items), 'item')} "
            "scored 0 or 1.",
            f"**Groups:** reference **{reference}** ({result.reference_subjects} complete "
            f"subjects), focal **{focal}** ({result.focal_subjects}).",
            f"**Left out:** {_size(result.other_group, 'subject')} in other groups, "
            f"{result.without_group} without a group, {result.incomplete} without a score on "
            f"every item, {result.without_scores} in either group with no scores at all.",
            "",
            "## Summary",
            "",
        ]
        flagged = [i for i in result.items if i.category in ("B", "C")]
        extreme = [i for i in result.items if i.category is None and i.p_value < ETS_LEVEL]
        unknown = [i for i in result.items if i.category is None and i.p_value >= ETS_LEVEL]
        if extreme:
            lines.append(
                "These items cannot be put on the Δ scale, because at matched totals one group "
                "never or always passes, but the Mantel-Haenszel test is significant. Treat them "
                "as at least as serious as category C:"
            )
            lines.append("")
            lines.extend(self._extreme_line(item, reference, focal) for item in extreme)
            lines.append("")
        if flagged:
            lines.append(
                f"At the same total score, these items behave differently for {focal} and "
                f"{reference}:"
            )
            lines.append("")
            lines.extend(self._flag_line(item, reference, focal) for item in flagged)
        else:
            lines.append(
                "No item shows moderate or large DIF (ETS category B or C). That does not "
                "prove there is none" + (": see the warnings below." if result.warnings else ".")
            )
        if unknown:
            lines += [
                "",
                "Not estimable (an odds ratio sum is 0) and not significant: "
                + ", ".join(escape_cell(i.item) for i in unknown)
                + ".",
            ]
        lines.append("")
        lines.extend(f"- **Warning:** {escape_cell(warning)}" for warning in result.warnings)
        if result.warnings:
            lines.append("")
        lines += [
            "## Items",
            "",
            f"Δ is the ETS delta, −2.35 ln α_MH. Negative Δ: harder for {focal} than for "
            f"{reference} subjects with the same total; positive: easier.",
            "",
            f"| Item | {reference} share 1 | {focal} share 1 | α_MH | Δ | {level} interval | "
            "MH χ² | p | p (Holm) | ETS |",
            "|---|---:|---:|---:|---:|---|---:|---:|---:|---|",
        ]
        for item in result.items:
            interval = (
                "—"
                if item.delta_lower is None or item.delta_upper is None
                else f"[{item.delta_lower:+.2f}, {item.delta_upper:+.2f}]"
            )
            alpha = "—" if item.odds_ratio is None else f"{item.odds_ratio:.3f}"
            holm = "—" if item.p_holm is None else f"{item.p_holm:.4g}"
            lines.append(
                f"| {escape_cell(item.item)} | {item.reference_share:.3f} | "
                f"{item.focal_share:.3f} | {alpha} | {_signed(item.delta)} | {interval} | "
                f"{item.chi2:.3f} | {item.p_value:.4g} | {holm} | "
                f"{CATEGORY.get(item.category or '', 'not estimable')} |"
            )
        lines += [
            "",
            "The raw shares mix DIF with real differences between the groups; Δ compares "
            "subjects with the same total.",
            "",
            "## Notes",
            "",
        ]
        lines.extend(f"- {escape_cell(note)}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Mantel-Haenszel common odds ratio over total-score strata (Mantel and Haenszel "
            "1959; Holland and Thayer 1988), with the Robins, Breslow and Greenland (1986) "
            "standard error and the continuity-corrected MH χ² on 1 df; Holm adjustment "
            "across items. ETS categories (Zieky 1993) use fixed 0.05 levels: A when |Δ| < 1 "
            "or the test is not significant; C when |Δ| ≥ 1.5 and significantly above 1; B "
            "otherwise. DR-0024 records the reference checks.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _extreme_line(item: DifItem, reference: str, focal: str) -> str:
        if item.favours == "reference":
            direction = f"harder for {focal}"
        elif item.favours == "focal":
            direction = f"easier for {focal}"
        else:
            direction = "direction unclear"
        return (
            f"- **{escape_cell(item.item)}:** not estimable, {direction} than for {reference} "
            f"subjects with the same total (MH χ² {item.chi2:.3f}, Holm-adjusted p "
            f"{item.p_holm:.3g})."
        )

    @staticmethod
    def _flag_line(item: DifItem, reference: str, focal: str) -> str:
        direction = f"harder for {focal}" if item.favours == "reference" else f"easier for {focal}"
        return (
            f"- **{escape_cell(item.item)}:** {CATEGORY[item.category or 'A']}, Δ "
            f"{_signed(item.delta)} — {direction} than for {reference} subjects with the same "
            f"total (Holm-adjusted p {item.p_holm:.3g})."
        )
