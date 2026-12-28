"""A sealed holdout and attempt counting for agent tuning (US-71, DR-0052)."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.analysis import ComparisonResult

Phase = Literal["attempt", "verdict"]

SMALL_HOLDOUT = 30
"""Below this many held-out cases, a pass-rate interval is wide enough to say so."""

WITHHELD = "withheld"
"""Stands in for a held-out case id in a verdict, which shows no per-case result."""


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One use of the manifest: an attempt on the development cases or a holdout verdict."""

    kind: Phase
    number: int
    at: str
    """ISO 8601, UTC."""
    candidate: str
    """The candidate run's file name."""
    candidate_sha256: str
    difference: float | None
    """Candidate minus baseline pass rate, when defined."""
    verdict: str
    confidence: float
    margin: float | None
    ignored_holdout_cases: int
    """Held-out cases present in the runs of an attempt (0 for a verdict)."""


@dataclass(frozen=True, slots=True)
class HoldoutManifest:
    """Which cases are for development and which are held out, sealed by a SHA-256 hash of
    the split's fields, and the log of every use."""

    seed: int
    fraction: float
    max_verdicts: int
    confidence: float
    """The family confidence 1 - alpha, fixed at the split; each verdict is tested at
    1 - alpha / max_verdicts."""
    margin: float | None
    """The non-inferiority margin, fixed at the split; None for none."""
    development: tuple[str, ...]
    holdout: tuple[str, ...]
    seal: str
    log: tuple[LogEntry, ...] = ()

    def uses(self, kind: Phase) -> int:
        """Attempts or verdicts logged; a verdict on several candidates logs one entry per
        candidate under one number and counts once (DR-0053)."""
        return len({entry.number for entry in self.log if entry.kind == kind})


@dataclass(frozen=True, slots=True)
class HoldoutSplit:
    """The result of a split: the manifest and what the person should know about it."""

    manifest: HoldoutManifest
    notes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CandidateResult:
    """One candidate's comparison with the baseline, at the confidence it was finally tested
    at (DR-0053)."""

    name: str
    """The candidate run's file name."""
    tested_at: float
    comparison: ComparisonResult


@dataclass(frozen=True, slots=True)
class HoldoutResult:
    """A comparison on one side of the split: an attempt (development cases, not a verdict)
    or a verdict (held-out cases, at a Bonferroni-adjusted confidence)."""

    phase: Phase
    number: int
    """This attempt's or this verdict's number, counting from 1."""
    allowed: int | None
    """Verdicts allowed by the manifest; None for an attempt."""
    confidence: float
    """As asked for an attempt; for a verdict, 1 - alpha/m, the level its candidates share."""
    attempts_before: int
    """Development attempts logged before this use."""
    ignored_holdout_cases: int
    """Held-out cases in the runs, ignored by an attempt."""
    exposed_attempts: int
    """Logged attempts whose runs included held-out cases."""
    unlisted_cases: int
    """Cases in the runs that are in neither list (added after the split), ignored."""
    candidates: tuple[CandidateResult, ...]
    """Exactly one for an attempt."""
    notes: tuple[str, ...]
