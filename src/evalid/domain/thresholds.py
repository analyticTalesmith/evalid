"""Scored classification records, error-cost profiles and threshold proposals (US-39)."""

from dataclasses import dataclass
from typing import Literal, cast

from evalid.domain.analysis import FailureBound, WilsonInterval

ErrorCostProfile = Literal[
    "must-never-miss", "must-never-falsely-flag", "balanced", "ranked-not-gated"
]
ERROR_COST_PROFILES: tuple[ErrorCostProfile, ...] = (
    "must-never-miss",
    "must-never-falsely-flag",
    "balanced",
    "ranked-not-gated",
)
ScoredStatus = Literal["ok", "error"]


@dataclass(frozen=True, slots=True)
class ScoredCase:
    """One case's reference class and the classifier's score; None if unusable."""

    case_id: str
    positive: bool
    score: float | None
    status: ScoredStatus


@dataclass(frozen=True, slots=True)
class ScoredRun:
    label: str
    positive_label: str
    cases: tuple[ScoredCase, ...]
    declared_profiles: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class OperatingPoint:
    """Counts when cases scoring at or above the threshold are flagged; None flags nothing."""

    threshold: float | None
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    sensitivity: WilsonInterval
    specificity: WilsonInterval
    miss_bound: FailureBound
    false_flag_bound: FailureBound


@dataclass(frozen=True, slots=True)
class ProfileRecommendation:
    profile: ErrorCostProfile
    rule: str
    rationale: str
    point: OperatingPoint | None
    holdout: OperatingPoint | None


@dataclass(frozen=True, slots=True)
class ThresholdResult:
    label: str
    positive_label: str
    profile: ErrorCostProfile
    profile_source: str
    profile_note: str
    positives: int
    negatives: int
    excluded_errors: int
    unusable_scores: int
    recommendations: tuple[ProfileRecommendation, ...]
    holdout_label: str | None
    holdout_excluded_errors: int
    holdout_unusable_scores: int
    confidence_level: float


def resolve_profile(flag: str | None, declared: tuple[str, ...]) -> tuple[ErrorCostProfile, str]:
    """Combine the command-line profile with the suites' labels; never guess one."""
    for name in (flag, *declared):
        if name is not None and name not in ERROR_COST_PROFILES:
            raise ValueError(
                f"Unknown error-cost profile {name!r}. Choose one of: "
                f"{', '.join(ERROR_COST_PROFILES)}."
            )
    suite = sorted(set(declared))
    if len(suite) > 1:
        raise ValueError(
            "The suite declares more than one error-cost profile "
            f"({', '.join(suite)}). Analyse cases with one profile at a time."
        )
    if flag is not None and suite and suite[0] != flag:
        raise ValueError(
            f"--profile {flag} conflicts with the suite's metadata.error_cost_profile "
            f"{suite[0]}. Change one so they agree."
        )
    if flag is not None:
        source = "command line and suite metadata" if suite else "command line"
        return cast(ErrorCostProfile, flag), source
    if suite:
        return cast(ErrorCostProfile, suite[0]), "suite metadata"
    raise ValueError(
        "Declare an error-cost profile with --profile or metadata.error_cost_profile "
        f"({', '.join(ERROR_COST_PROFILES)}). The tool does not choose one."
    )
