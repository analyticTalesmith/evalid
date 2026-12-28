"""Markdown report for a validity evidence record (DR-0023). It never gives a verdict."""

import os
from pathlib import Path
from urllib.parse import quote

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.adapters.validity_toml import is_url
from evalid.domain.validity import (
    SOURCE_TITLES,
    SOURCES,
    EvidenceEntry,
    ValidityReview,
)

URL_SAFE = ":/?#@!$&'*+,;=%~"  # parentheses, brackets and spaces are percent-encoded
STATE_MEANING = {
    "evidence collected": "at least one entry collected; the platform does not judge "
    "whether it supports or counts against the interpretation",
    "planned": "evidence planned, none collected",
    "known gap": "named as missing, nothing planned",
    "not applicable": "does not apply, with a reason",
    "unexamined": "no entry at all",
}


class MarkdownValidityReportWriter:
    def write(self, review: ValidityReview, destination: Path) -> None:
        write_report(destination, self.render(review, destination.parent))

    def render(self, review: ValidityReview, link_base: Path) -> str:
        record = review.record
        lines = [
            "# Validity evidence record",
            "",
            f"**Instrument:** {escape_cell(record.instrument)}",
            f"**Interpretation:** {escape_cell(record.interpretation)}",
            f"**Use:** {escape_cell(record.use)}",
            f"**Population:** {escape_cell(record.population)}",
            f"**Record updated:** {record.updated.isoformat()}; reviewed "
            f"{review.today.isoformat()}.",
            "",
            "## Coverage",
            "",
            "| Source | State | Collected | Planned | Missing | Not applicable |",
            "|---|---|---:|---:|---:|---:|",
        ]
        lines.extend(
            f"| {SOURCE_TITLES[c.source]} | {c.state} | {c.collected} | {c.planned} | "
            f"{c.missing} | {c.not_applicable} |"
            for c in review.coverage
        )
        lines += [
            "",
            "; ".join(f"**{state}:** {meaning}" for state, meaning in STATE_MEANING.items()) + ".",
            "",
        ]
        if review.warnings:
            lines += ["## Warnings", ""]
            lines.extend(f"- {escape_cell(w)}" for w in review.warnings)
            lines.append("")
        lines += ["## Evidence", ""]
        for source in SOURCES:
            entries = [e for e in record.evidence if e.source == source]
            lines += [f"### {SOURCE_TITLES[source]}", ""]
            if not entries:
                lines += ["No entry.", ""]
                continue
            lines.extend(self._entry(e, record.directory, link_base) for e in entries)
            lines.append("")
        lines += [
            "## What this record does and does not say",
            "",
            "It shows which kinds of evidence have been collected for the stated interpretation, "
            "use and population, and which are planned, missing or unexamined. Collected "
            "evidence can support the interpretation or count against it. It does not say "
            "the instrument is valid: validity is a judgement about an interpretation for a "
            "use, built from all of this evidence together, and it can change when the use or "
            "population changes. The record holds what its authors wrote; the platform checks "
            "its structure, dates and artifact paths, not whether the evidence is sound.",
            "",
        ]
        return "\n".join(lines)

    @staticmethod
    def _entry(entry: EvidenceEntry, directory: Path, link_base: Path) -> str:
        parts = [f"- **{entry.status}** (evidence {entry.index})"]
        if entry.summary is not None:
            parts.append(f": {escape_cell(_sentence(entry.summary))}")
        if entry.reason is not None:
            joiner = " Reason: " if entry.summary is not None else ": "
            parts.append(joiner + escape_cell(_sentence(entry.reason)))
        if entry.date is not None:
            parts.append(f" Collected {entry.date.isoformat()}.")
        if entry.due is not None:
            parts.append(f" Planned, due {entry.due.isoformat()}.")
        if entry.artifact is not None:
            parts.append(f" Artifact: {_link(entry.artifact, directory, link_base)}.")
        return "".join(parts)


def _sentence(text: str) -> str:
    return text if text.endswith((".", "?", "!")) else text + "."


def _link(artifact: str, directory: Path, link_base: Path) -> str:
    label = escape_cell(artifact)
    if is_url(artifact):
        return f"[{label}]({quote(artifact, safe=URL_SAFE)})"
    return f"[{label}]({quote(Path(_target(artifact, directory, link_base)).as_posix())})"


def _target(artifact: str, directory: Path, link_base: Path) -> str:
    """The artifact relative to the report, when both sit inside the working directory.

    Otherwise the path is kept as written in the record: a link climbing out of the working
    directory would put local folder names into the report.
    """
    root = Path.cwd().resolve()
    record_dir, report_dir = directory.resolve(), link_base.resolve()
    if not (record_dir.is_relative_to(root) and report_dir.is_relative_to(root)):
        return artifact
    try:
        return os.path.relpath(record_dir / artifact, report_dir)
    except ValueError:  # different drives on Windows
        return artifact
