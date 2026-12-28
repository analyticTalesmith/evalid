"""Generalizability study results (rung 5b, DR-0021). Pure data."""

from dataclasses import dataclass, field

# Variance sources: p cases, r raters, o runs (occasions), and their interactions.
SOURCES = ("p", "r", "o", "pr", "po", "ro", "pro")
SOURCE_NAMES = {
    "p": "Cases (real differences)",
    "r": "Raters",
    "o": "Runs",
    "pr": "Case × rater",
    "po": "Case × run",
    "ro": "Rater × run",
    "pro": "Case × rater × run",
}


@dataclass(frozen=True, slots=True)
class Score:
    case_id: str
    rater: str
    run: str | None
    value: str
    dimension: str | None


@dataclass(frozen=True, slots=True)
class ScoreSet:
    label: str
    scores: tuple[Score, ...]
    blank_scores: int


@dataclass(frozen=True, slots=True)
class GSetup:
    dimension: str | None = None
    excluded_raters: tuple[str, ...] = ()
    d_raters: tuple[int, ...] = ()
    d_runs: tuple[int, ...] = ()
    resamples: int = 1000
    seed: int = 20261221


@dataclass(frozen=True, slots=True)
class VarianceComponent:
    """One G-study component; no interval when it is not positive or too uncertain.

    df is the Satterthwaite effective degrees of freedom, None when the estimate is not
    positive.
    """

    source: str
    estimate: float
    lower: float | None
    upper: float | None
    df: float | None


@dataclass(frozen=True, slots=True)
class DStudyRow:
    raters: int
    runs: int
    relative_error: float
    absolute_error: float
    generalizability: float
    generalizability_lower: float
    generalizability_upper: float
    dependability: float
    dependability_lower: float
    dependability_upper: float
    observed: bool


@dataclass(frozen=True, slots=True)
class GResult:
    label: str
    setup: GSetup
    design: str
    confidence_level: float
    raters: tuple[str, ...]
    runs: tuple[str, ...]  # empty when the scores have no run column
    complete_cases: int
    dropped_cases: int
    blank_scores: int
    excluded_scores: int
    components: tuple[VarianceComponent, ...]
    d_study: tuple[DStudyRow, ...]
    notes: tuple[str, ...] = field(default=())
    warnings: tuple[str, ...] = field(default=())
