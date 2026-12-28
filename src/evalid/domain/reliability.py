"""Score reliability across raters (US-24, DR-0018)."""

from dataclasses import dataclass
from typing import Literal

RaterKind = Literal["random", "fixed"]
AgreementKind = Literal["absolute", "consistency"]


@dataclass(frozen=True, slots=True)
class ReliabilitySetup:
    raters: RaterKind
    agreement: AgreementKind
    dimension: str | None = None
    excluded_raters: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class IccEstimate:
    """One ICC form. The estimate is None when not estimable from these data; the interval
    is None when it cannot be computed (for example raters agree exactly)."""

    name: str
    estimate: float | None
    lower: float | None
    upper: float | None
    f_value: float
    df1: float
    df2: float


@dataclass(frozen=True, slots=True)
class RaterSummary:
    rater: str
    cases: int
    mean: float
    sd: float


@dataclass(frozen=True, slots=True)
class ReliabilityResult:
    label: str
    setup: ReliabilitySetup
    confidence_level: float
    raters: tuple[str, ...]
    complete_cases: int
    dropped_cases: int
    excluded_ratings: int
    rater_summaries: tuple[RaterSummary, ...]
    single: IccEstimate
    average: IccEstimate
    one_way: IccEstimate
    case_variance: float
    rater_variance: float
    residual_variance: float
    sem_single: float
    sem_average: float
    notes: tuple[str, ...]
    warnings: tuple[str, ...]
