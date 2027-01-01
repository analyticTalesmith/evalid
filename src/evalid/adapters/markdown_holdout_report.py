"""An attempt or verdict report: the holdout's context, then each candidate's comparison
(US-71, US-72, DR-0052, DR-0053)."""

from pathlib import Path

from evalid.adapters.markdown_report import MarkdownReportWriter
from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.holdout import CandidateResult, HoldoutResult
from evalid.domain.interpretation import confidence_text

_WORDS = {
    "improved": "Improved",
    "equivalent": "Equivalent",
    "non_inferior": "Non-inferior",
    "regressed": "Worse",
    "inconclusive": "Inconclusive",
    "borderline": "Inconclusive",
}


class MarkdownHoldoutReportWriter:
    def write(self, result: HoldoutResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: HoldoutResult) -> str:
        if result.phase == "verdict":
            title = f"# Holdout verdict {result.number} of {result.allowed}"
            side = "held-out"
        else:
            title = f"# Attempt {result.number} on the development cases (not a verdict)"
            side = "development"
        cases = result.candidates[0].comparison.paired_count
        count = len(result.candidates)
        compared = (
            f"Compared on the {cases} {side} cases only, at "
            f"{confidence_text(result.confidence)} confidence."
            if count == 1
            else f"{count} candidates compared with the baseline on the {cases} {side} cases "
            f"only; together they are held to {confidence_text(result.confidence)} confidence."
        )
        lines = [
            title,
            "",
            compared,
            "",
            *(f"- {note}" for note in result.notes),  # Evalid's own text, no input
            "",
        ]
        if count == 1:
            return "\n".join(lines) + _body(result, result.candidates[0])
        lines += [
            "## Candidates",
            "",
            "| Candidate | Tested at | Difference (interval) | Verdict |",
            "|---|---:|---|---|",
            *(_row(candidate) for candidate in result.candidates),
            "",
        ]
        for candidate in result.candidates:
            body = _body(result, candidate).replace("\n## ", "\n### ")
            lines += [f"## {escape_cell(candidate.name)}", "", body]
        return "\n".join(lines)


def _body(result: HoldoutResult, candidate: CandidateResult) -> str:
    body = MarkdownReportWriter().render(candidate.comparison).split("\n", 1)[1]
    if result.phase == "attempt":  # the comparison's decision is a reading, not a verdict
        body = body.replace(
            "## Decision\n\n**Verdict: ", "## Result on the development cases\n\n**Reading: ", 1
        )
    return body


def _row(candidate: CandidateResult) -> str:
    interval = candidate.comparison.decision.interval
    difference = (
        f"{interval.estimate * 100:+.1f} points "
        f"[{interval.lower * 100:+.1f}, {interval.upper * 100:+.1f}]"
    )
    word = _WORDS[candidate.comparison.decision.verdict]
    return (
        f"| {escape_cell(candidate.name)} | {confidence_text(candidate.tested_at)} | "
        f"{difference} | {word} |"
    )
