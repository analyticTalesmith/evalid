"""Review a validity evidence record (US-23, DR-0023): coverage and warnings, no verdict."""

import re
from datetime import date
from pathlib import Path

from evalid.domain.ports import ValidityRecordReader, ValidityReportWriter
from evalid.domain.validity import (
    SOURCES,
    EvidenceEntry,
    SourceCoverage,
    ValidityRecord,
    ValidityReview,
)

# Wording that calls an instrument or its scores valid as a whole.
# A nudge, not a gate: it also flags "is valid JSON", which a reader can ignore.
VALID_WORDING = re.compile(
    r"\b(?:is|are|was|were|be|been)\s+(?:\w+\s+){0,2}valid\b"
    r"|\bvalidated\b"
    r"|\bvalid\s+(?:measure|instrument|judge|metric|test)\b"
    r"|\b(?:prove[ns]?|proven|establish(?:es|ed)?|demonstrat(?:es|ed)|confirm(?:s|ed)?)\b"
    r"[^.;]*\bvalid(?:ity)?\b"
    r"|\bvalidity\s+(?:is|has\s+been|was)\s+(?:established|demonstrated|proven|confirmed)\b",
    re.IGNORECASE,
)


def review_record(record: ValidityRecord, today: date) -> ValidityReview:
    coverage = tuple(_coverage(record, source) for source in SOURCES)
    warnings: list[str] = []
    for field_name in ("instrument", "interpretation", "use", "population"):
        if VALID_WORDING.search(getattr(record, field_name)):
            warnings.append(_valid_warning(f"The {field_name}"))
    for entry in record.evidence:
        warnings.extend(_entry_warnings(entry, record, today))
    warnings.extend(
        f"{item.source} has no entry: it is unexamined. Add the evidence, a plan, a known gap "
        "or why it does not apply."
        for item in coverage
        if item.state == "unexamined"
    )
    return ValidityReview(record, today, coverage, tuple(warnings))


def _coverage(record: ValidityRecord, source: str) -> SourceCoverage:
    statuses = [e.status for e in record.evidence if e.source == source]
    counts = {s: statuses.count(s) for s in ("collected", "planned", "missing", "not-applicable")}
    if counts["collected"]:
        state = "evidence collected"
    elif counts["planned"]:
        state = "planned"
    elif counts["missing"]:
        state = "known gap"
    elif counts["not-applicable"]:
        state = "not applicable"
    else:
        state = "unexamined"
    return SourceCoverage(
        source,
        state,
        counts["collected"],
        counts["planned"],
        counts["missing"],
        counts["not-applicable"],
    )


def _entry_warnings(entry: EvidenceEntry, record: ValidityRecord, today: date) -> list[str]:
    name = f"Evidence {entry.index} ({entry.source})"
    warnings: list[str] = []
    if entry.status == "collected" and entry.artifact is None:
        warnings.append(
            f"{name} is collected but names no artifact; link the report or review it rests on."
        )
    if entry.artifact is not None and entry.artifact_exists is False:
        warnings.append(f"{name}: artifact {entry.artifact!r} does not exist next to the record.")
    if entry.status == "planned" and entry.due is not None and entry.due < today:
        warnings.append(f"{name} was due {entry.due.isoformat()} and is still planned.")
    if entry.status == "collected" and entry.date is not None and entry.date > record.updated:
        warnings.append(
            f"{name} is dated {entry.date.isoformat()}, after the record's 'updated' date "
            f"{record.updated.isoformat()}."
        )
    for text in (entry.summary, entry.reason):
        if text is not None and VALID_WORDING.search(text):
            warnings.append(_valid_warning(name))
            break
    return warnings


def _valid_warning(name: str) -> str:
    return (
        f"{name} calls something valid. Evidence supports an interpretation of scores for a "
        "use; it does not make an instrument valid. Say what the evidence shows instead."
    )


class ValidityService:
    def __init__(self, reader: ValidityRecordReader, report_writer: ValidityReportWriter) -> None:
        self._reader = reader
        self._report_writer = report_writer

    def review(self, source: Path, today: date) -> ValidityReview:
        return review_record(self._reader.read(source), today)

    def write_report(self, review: ValidityReview, destination: Path) -> None:
        self._report_writer.write(review, destination)
