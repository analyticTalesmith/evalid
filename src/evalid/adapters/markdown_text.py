"""Shared Markdown helpers: escaping labels taken from evaluation data, run counts, and
writing a report."""

import re
from pathlib import Path

from evalid.domain.labels import visible

# GitHub turns bare "scheme://" and "www." into links; an entity in the middle prevents it.
_AUTOLINK = re.compile(r"(?i)(?<=[a-z])://|www\.|@")


def escape_cell(value: str) -> str:
    """Keep text from input files from breaking Markdown tables or adding formatting, links,
    images, HTML or autolinks (DR-0038). The value stays readable as text."""
    escaped = visible(value).replace("\\", "\\\\").replace("&", "&amp;")
    for character in "|*_`[]":
        escaped = escaped.replace(character, "\\" + character)
    escaped = escaped.replace("<", "&lt;").replace(">", "&gt;")
    escaped = _AUTOLINK.sub(
        lambda match: (
            match.group().replace(".", "&#46;").replace(":", "&#58;").replace("@", "&#64;")
        ),
        escaped,
    )
    return escaped.replace("\r", " ").replace("\n", " ")


def runs_text(run_range: tuple[int, int], unit: str) -> str:
    """The runs averaged in each cell, or nothing when every cell holds one run."""
    fewest, most = run_range
    if most == 1:
        return ""
    if fewest == most:
        return f" **Runs per case and {unit}:** {most}, averaged."
    return f" **Runs per case and {unit}:** {fewest} to {most}, averaged."


def one_sided_bounds_note(level: float, test: str, *, upper_is_bound: bool = True) -> str:
    """Why an effect size with a floor of 0 has a two-sided interval at 1 - 2 alpha: each end
    is a one-sided bound at 1 - alpha, matching the one-tailed test (Steiger 2004; the R
    package effectsize; the 90% interval reported for RMSEA and in equivalence testing).
    Without an upper bound (the method's floor), only the lower end is described."""
    whole, one_sided = f"{level * 100:g}%", f"{(1 + level) / 2 * 100:g}%"
    lower = f"above zero exactly when the one-tailed {test} detects a difference"
    if not upper_is_bound:
        return (
            f"The interval is at {whole} so that its lower end is a one-sided {one_sided} "
            f"bound, {lower} (Steiger 2004)."
        )
    return (
        f"The interval is at {whole} because each end is a one-sided {one_sided} bound: the "
        f"lower end is {lower}, and the upper end is how large the effect could still be. As "
        f"one range, intervals from this procedure cover the true value in {whole} of samples "
        "(Steiger 2004)."
    )


def code_span(value: str, *, in_table: bool = False) -> str:
    """Show a label exactly, as code: Markdown decodes no escapes or entities inside a code
    span and makes no links there, so only the fence and line breaks need care. In a table,
    a pipe still ends the cell unless escaped."""
    text = " ".join(visible(value).splitlines()) if value else value
    if in_table:
        text = text.replace("|", "\\|")
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def write_report(destination: Path, text: str) -> None:
    """Write a report as UTF-8 with LF line endings on every OS, so the same input gives the
    same bytes on Windows and Linux (audit S7)."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(text, encoding="utf-8", newline="\n")
