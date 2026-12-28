"""Markdown report for the judge-corrected pass rate (DR-0016). Hashes, never prompt text."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.agreement import Estimate
from evalid.domain.corrected_rate import CorrectedRate


class MarkdownCorrectedRateReportWriter:
    def write(self, result: CorrectedRate, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: CorrectedRate) -> str:
        calibration = result.calibration
        setup = calibration.setup
        held = calibration.holdout
        confusion = held.confusion
        positive = escape_cell(setup.positive_label)
        lines = [
            "# Judge-corrected pass rate",
            "",
            f"**Suite:** {escape_cell(result.suite_label)} — **Holdout:** "
            f"{escape_cell(calibration.holdout_label)}",
            "",
            "## Judge",
            "",
            f"- Judge rater {escape_cell(setup.judge)}, version "
            f"{escape_cell(setup.judge_version)}.",
            f"- Rubric {escape_cell(setup.rubric.name)}, SHA-256 `{setup.rubric.sha256}`; "
            f"prompt {escape_cell(setup.prompt.name)}, SHA-256 `{setup.prompt.sha256}` "
            "(CRLF read as LF; text not copied).",
            f"- Failing label {positive}, judged against reference "
            f"{escape_cell(setup.reference)}"
            + (
                ""
                if setup.judge_threshold is None
                else f"; judge scores at or above {setup.judge_threshold!r} count as failing"
            )
            + ".",
            "",
            "## Judge error rates on the holdout",
            "",
            f"- Hit rate (failures caught): {result.sensitivity:.1%} "
            f"({confusion.hits} of {confusion.hits + confusion.misses} reference failures).",
            f"- Specificity (passes kept): {result.specificity:.1%} "
            f"({confusion.correct_rejections} of "
            f"{confusion.false_alarms + confusion.correct_rejections} reference passes).",
            f"- Youden's J: {result.youden_j:.3f}.",
            "- Run `evalid judge` with the same files for the full calibration report.",
            "",
            "## Suite",
            "",
            f"- {result.suite_cases} suite cases with a judge verdict; the judge flagged "
            f"{result.judge_positives} as {positive}. {result.suite_missing_judge} cases had "
            "no judge verdict and are excluded.",
        ]
        if result.suite_other_raters:
            lines.append(
                "- Other raters in the suite file, not used: "
                + ", ".join(escape_cell(rater) for rater in result.suite_other_raters)
                + "."
            )
        lines.append("")
        lines.extend(f"- **Warning:** {warning}" for warning in result.warnings)
        if result.warnings:
            lines.append("")
        lines.extend(
            [
                "## Pass rate",
                "",
                "| Measure | Value | Interval | Method |",
                "|---|---:|---|---|",
                _row("Apparent pass rate (judge verdicts as given)", result.apparent_pass_rate),
                _row("Corrected pass rate", result.corrected_pass_rate),
                _row("Corrected failure rate", result.corrected_failure_rate),
                "",
            ]
        )
        if result.corrected_pass_rate.note:
            lines.extend([f"- {result.corrected_pass_rate.note}", ""])
        lines.extend(
            [
                "The corrected rate removes the judge's expected misses and false alarms "
                "(Rogan-Gladen 1978). Its interval (Lang and Reiczigel 2014) carries the "
                "uncertainty of the suite count and of both held-out error rates.",
                "",
                "## Interpretation limits",
                "",
                "- The correction assumes the judge makes errors on the suite at the held-out "
                "rates. That needs the same judge version, rubric and prompt (hashes above) and "
                "a similar case mix; error rates can differ by case type.",
                "- The held-out rates come from agreement with the reference, which is not "
                "proof of validity: if the reference is wrong, so is the correction.",
                "- Suite cases are treated as independent.",
                "- This corrects one suite. Comparing two versions, or gating on corrected "
                "rates, is not covered.",
            ]
        )
        return "\n".join(lines) + "\n"


def _row(name: str, estimate: Estimate) -> str:
    interval = (
        "none"
        if estimate.lower is None or estimate.upper is None
        else f"[{estimate.lower:.1%}, {estimate.upper:.1%}]"
    )
    return f"| {name} | {estimate.estimate:.1%} | {interval} | {estimate.method} |"
