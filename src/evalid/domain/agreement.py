"""Rater agreement on human or judge ratings (US-12, DR-0014)."""

from dataclasses import dataclass
from typing import Literal

Scale = Literal["nominal", "ordinal", "interval"]
SCALES: tuple[Scale, ...] = ("nominal", "ordinal", "interval")


@dataclass(frozen=True, slots=True)
class Rating:
    """One rater's rating of one case on one dimension; dimension is None when undeclared."""

    case_id: str
    rater: str
    value: str
    dimension: str | None
    case_type: str | None


@dataclass(frozen=True, slots=True)
class RatingSet:
    label: str
    ratings: tuple[Rating, ...]
    blank_ratings: int


@dataclass(frozen=True, slots=True)
class Estimate:
    """A point estimate with an interval; lower and upper are None when withheld."""

    estimate: float
    lower: float | None
    upper: float | None
    method: str
    note: str | None = None


@dataclass(frozen=True, slots=True)
class RaterCounts:
    rater: str
    counts: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class CaseTypeAgreement:
    case_type: str
    cases: int
    disagreeing_cases: int
    raw_agreement: float


@dataclass(frozen=True, slots=True)
class DimensionAgreement:
    dimension: str | None
    raters: tuple[str, ...]
    categories: tuple[str, ...]
    pairable_cases: int
    single_rated_cases: int
    unpaired_raters: tuple[str, ...]
    pairable_ratings: int
    raw_agreement: Estimate
    alpha: Estimate | None
    alpha_note: str | None
    kappa: Estimate | None
    kappa_note: str | None
    rater_counts: tuple[RaterCounts, ...]
    by_case_type: tuple[CaseTypeAgreement, ...]
    disagreements: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SkippedDimension:
    """A dimension with too few doubly rated cases to analyse."""

    dimension: str | None
    pairable_cases: int


@dataclass(frozen=True, slots=True)
class AgreementResult:
    label: str
    scale: Scale
    confidence_level: float
    adjudication: str | None
    blank_ratings: int
    bootstrap_iterations: int
    seed: int
    dimensions: tuple[DimensionAgreement, ...]
    skipped: tuple[SkippedDimension, ...] = ()
    excluded_raters: tuple[str, ...] = ()
    excluded_ratings: int = 0
