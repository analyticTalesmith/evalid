"""Plain-text rendering of analysis guidance (US-18, DR-0031)."""

from collections.abc import Sequence

from evalid.domain.guidance import Advice, Alternative, AnalysisEntry, Dimension


def render_advice(advice: Advice, dimensions: Sequence[Dimension]) -> str:
    if advice.kind == "needs-information":
        lines = [
            "More information is needed before an analysis can be recommended; no default is "
            "assumed. Answer:",
        ]
        for dimension in advice.questions:
            lines.append(f"  {dimension.flag}: {dimension.question}")
            lines.extend(
                f"      {_flag_value(dimension, c.value)}  if {c.meaning}"
                for c in dimension.choices
            )
        return "\n".join(lines)
    entry = advice.entry
    assert entry is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
    lines: list[str] = []
    if advice.kind == "recommended":
        lines += [f"Recommended: {entry.title}", f"Run: {entry.command}", f"Why: {entry.why}"]
    elif entry.impossible:
        lines += [
            f"Not possible with this design: {entry.title}",
            f"Why: {entry.why}",
            f"Instead: {entry.workaround}",
        ]
    else:
        lines += [
            f"Not supported yet: {entry.title}",
            f"Why: {entry.why}",
            f"What you can do now: {entry.workaround}",
        ]
    if entry.stories:
        lines.append(f"Stories: {entry.stories}")
    if entry.assumptions:
        lines.append("Assumes:")
        lines.extend(f"  - {a}" for a in entry.assumptions)
    if advice.alternatives:
        lines.append("Would change the recommendation:")
        lines.extend(f"  - If {_alternative(a)}" for a in advice.alternatives)
    return "\n".join(lines)


def _alternative(alternative: Alternative) -> str:
    pending = ", ".join(alternative.pending)
    text = f"{alternative.meaning}: {alternative.entry.title}{_status(alternative.entry)}"
    return text + (f", depending on {pending}" if pending else "")


def _status(entry: AnalysisEntry) -> str:
    if entry.supported:
        return ""
    return " (not possible)" if entry.impossible else " (not supported yet)"


def _flag_value(dimension: Dimension, value: str) -> str:
    if dimension.name == "groups":
        return "--groups 2" if value == "two" else "--groups 3 (or more)"
    return f"{dimension.flag} {value}"
