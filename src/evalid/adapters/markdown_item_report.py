"""Markdown report for classical item analysis (DR-0022). Flags screen; they do not decide."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.item_analysis import ItemAnalysisResult, ItemStatistics

FLAG_TEXT = {
    "zero variance": "every subject scored the same, so the item cannot correlate",
    "negative": "runs against the other items; it may be reverse-scored or measure something else",
    "weak": "correlates below 0.2 with the other items (a common screening level)",
    "raises alpha": "α is higher without it",
    "near ceiling": "almost every subject scores 1, so it separates subjects little",
    "near floor": "almost every subject scores 0, so it separates subjects little",
}


def _size(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def _alpha(value: float) -> str:
    text = f"{value:.3f}"
    return "below 0" if value < 0 and text in ("-0.000", "0.000") else text


def _number(value: float | None, digits: int = 3) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


class MarkdownItemReportWriter:
    def write(self, result: ItemAnalysisResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: ItemAnalysisResult) -> str:
        level = f"{result.confidence_level * 100:g}%"
        binary = all(item.binary for item in result.items)
        lines = [
            "# Item analysis",
            "",
            f"**Scores:** {escape_cell(result.label)} — {_size(len(result.items), 'item')} "
            "summed into one score.",
            f"**Complete subjects:** {result.subjects} (a score on every item); "
            f"{_size(result.dropped_subjects, 'incomplete subject')} left out; "
            f"{_size(result.blank_scores, 'blank score')} not counted.",
        ]
        if result.setup.excluded_items:
            lines.append(
                "**Excluded items:** "
                + ", ".join(escape_cell(name) for name in result.setup.excluded_items)
                + f" ({_size(result.excluded_scores, 'score')})."
            )
        lines += [
            "",
            "## Summary",
            "",
            f"**Cronbach's α{' (KR-20)' if binary else ''} = {_alpha(result.alpha)}**, "
            f"{level} interval [{result.alpha_lower:.3f}, {result.alpha_upper:.3f}]: "
            + (
                "how consistently the items rank subjects, as a share of the summed score's "
                "variance. No cutoff is applied; what is good enough depends on the use."
                if result.alpha >= 0
                else "below 0, so the items do not hang together as one score; see the notes."
            ),
            "",
        ]
        flagged = [item for item in result.items if item.flags]
        if flagged:
            lines.append("Items to look at:")
            lines.append("")
            lines.extend(self._flag_line(item) for item in flagged)
        else:
            lines.append("No item is flagged.")
        lines.append("")
        lines.extend(f"- **Warning:** {warning}" for warning in result.warnings)
        if result.warnings:
            lines.append("")
        difficulty = "Share scoring 1" if binary else "Mean"
        lines += [
            "## Items",
            "",
            f"| Item | {difficulty} | SD | Correlation with the rest | {level} interval | "
            "α if deleted | Flags |",
            "|---|---:|---:|---:|---|---:|---|",
        ]
        for item in result.items:
            interval = (
                "—"
                if item.lower is None or item.upper is None
                else f"[{item.lower:.3f}, {item.upper:.3f}]"
            )
            lines.append(
                f"| {escape_cell(item.item)} | {item.mean:.3f} | {item.sd:.3f} | "
                f"{_number(item.item_total)} | {interval} | {_number(item.alpha_if_deleted)} | "
                f"{', '.join(item.flags) or '—'} |"
            )
        lines += [
            "",
            "The correlation with the rest is each item's Pearson correlation with the sum of "
            "the other items (the corrected item-total correlation).",
            "",
            "## Notes",
            "",
        ]
        lines.extend(f"- {note}" for note in result.notes)
        lines += [
            "",
            "## Method",
            "",
            "Complete subjects only. Cronbach's α with Feldt, Woodruff and Salih's (1987) "
            "F-based interval; corrected item-total correlations with Fisher z intervals; α "
            "recomputed without each item. DR-0022 records the reference checks.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _flag_line(item: ItemStatistics) -> str:
        reasons = "; ".join(FLAG_TEXT[flag] for flag in item.flags)
        return f"- **{escape_cell(item.item)}:** {reasons}."
