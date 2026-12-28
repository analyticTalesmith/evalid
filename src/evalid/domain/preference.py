"""Pairwise preference results (rung 5a, DR-0020). Pure data."""

from dataclasses import dataclass

TIE = "tie"


@dataclass(frozen=True, slots=True)
class Comparison:
    """One head-to-head judgment; winner is a system name or TIE."""

    case_id: str
    system_a: str
    system_b: str
    winner: str
    rater: str | None


@dataclass(frozen=True, slots=True)
class ComparisonSet:
    label: str
    comparisons: tuple[Comparison, ...]


@dataclass(frozen=True, slots=True)
class SystemStrength:
    """Bradley-Terry strength relative to the reference (0 for the reference itself).

    expected_share is the model's expected score against the reference with ties counted as
    half a win: P(win) + P(tie) / 2, not the chance of being preferred.
    """

    system: str
    comparisons: int
    strength: float
    standard_error: float
    lower: float
    upper: float
    expected_share: float


@dataclass(frozen=True, slots=True)
class PairComparison:
    """first minus second in strength; wins and losses are first's, ties counted once."""

    first: str
    second: str
    wins: int
    losses: int
    ties: int
    difference: float
    standard_error: float
    lower: float
    upper: float
    p_value: float
    adjusted_p_value: float


@dataclass(frozen=True, slots=True)
class PreferenceResult:
    label: str
    reference: str
    confidence_level: float
    comparisons: int
    ties: int
    raters: tuple[tuple[str, int], ...]
    systems: tuple[SystemStrength, ...]
    pairs: tuple[PairComparison, ...]
    deviance: float
    deviance_df: int
    fit_p_value: float | None
    fit_untestable_reason: str | None
    best: str | None
    unbeaten: tuple[str, ...]
    warnings: tuple[str, ...]
