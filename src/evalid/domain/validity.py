"""Validity evidence record (US-23, DR-0023). Pure data."""

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

# Sources of validity evidence, Standards for Educational and Psychological Testing (2014).
SOURCES = (
    "content",
    "response-processes",
    "internal-structure",
    "relations-to-other-variables",
    "consequences",
)
SOURCE_TITLES = {
    "content": "Content",
    "response-processes": "Response processes",
    "internal-structure": "Internal structure",
    "relations-to-other-variables": "Relations to other variables",
    "consequences": "Consequences",
}
STATUSES = ("collected", "planned", "missing", "not-applicable")


@dataclass(frozen=True, slots=True)
class EvidenceEntry:
    index: int  # 1-based position in the record
    source: str
    status: str
    summary: str | None
    reason: str | None
    artifact: str | None
    artifact_exists: bool | None  # None when there is no artifact or it is a URL
    date: dt.date | None
    due: dt.date | None


@dataclass(frozen=True, slots=True)
class ValidityRecord:
    label: str
    instrument: str
    interpretation: str
    use: str
    population: str
    updated: dt.date
    evidence: tuple[EvidenceEntry, ...]
    directory: Path  # the record's folder; artifact paths are relative to it


@dataclass(frozen=True, slots=True)
class SourceCoverage:
    """evidence collected, planned, known gap, not applicable or unexamined."""

    source: str
    state: str
    collected: int
    planned: int
    missing: int
    not_applicable: int


@dataclass(frozen=True, slots=True)
class ValidityReview:
    record: ValidityRecord
    today: dt.date
    coverage: tuple[SourceCoverage, ...]
    warnings: tuple[str, ...] = field(default=())
