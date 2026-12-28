"""The plain-language section shared by comparison reports (US-37)."""

from evalid.adapters.markdown_text import escape_cell
from evalid.domain.interpretation import PlainLanguage


def plain_language_lines(readings: list[PlainLanguage], about: str) -> list[str]:
    """A "In plain language" section: each reading, then what the method is for."""
    lines = ["## In plain language", ""]
    for reading in readings:
        lines += [
            f"**{escape_cell(reading.headline)}**",
            "",
            f"- **What it means:** {escape_cell(reading.means)}",
            f"- **What it does not mean:** {escape_cell(reading.does_not_mean)}",
            "",
        ]
    lines += [f"*About this method:* {about} The tests, formulas and full output follow.", ""]
    return lines
