"""Probability calibration and scoring results (US-41, DR-0027). Pure data."""

from dataclasses import dataclass, field
from typing import Literal

from evalid.domain.roc import AucEstimate

Scale = Literal["probability", "percent"]
SCALES: tuple[Scale, ...] = ("probability", "percent")


@dataclass(frozen=True, slots=True)
class ScoreEstimate:
    """A mean per-case score with a normal interval; no interval when it is infinite."""

    value: float
    lower: float | None
    upper: float | None


@dataclass(frozen=True, slots=True)
class CalibrationBin:
    lower: float
    upper: float
    count: int
    mean_predicted: float | None  # None for an empty bin
    observed: float | None
    observed_lower: float | None  # Wilson interval of the observed rate
    observed_upper: float | None
    outside: bool  # the mean prediction falls outside the observed rate's interval


@dataclass(frozen=True, slots=True)
class MurphyDecomposition:
    reliability: float
    resolution: float
    uncertainty: float
    within_bin: float  # Brier - (reliability - resolution + uncertainty)


@dataclass(frozen=True, slots=True)
class CoxCalibration:
    """Logistic regression of the outcome on logit(p), and the offset-only intercept."""

    cases: int
    intercept: float
    intercept_lower: float
    intercept_upper: float
    slope: float
    slope_lower: float
    slope_upper: float
    large: float  # calibration-in-the-large: intercept with the slope fixed at 1
    large_lower: float
    large_upper: float
    converged: bool


@dataclass(frozen=True, slots=True)
class CalibrationResult:
    label: str
    positive_label: str
    scale: Scale
    confidence_level: float
    cases: int
    positives: int
    errors: int
    unusable: int
    out_of_scale: int
    confident_misses: int
    mean_predicted: float
    observed_rate: float
    brier: ScoreEstimate
    brier_skill: float
    log_loss: ScoreEstimate
    bins: tuple[CalibrationBin, ...]
    murphy: MurphyDecomposition
    expected_calibration_error: float
    cox: CoxCalibration | None  # None when fewer than 2 positives and 2 negatives have a logit
    cox_excluded: int  # cases with p of exactly 0 or 1
    spiegelhalter_z: float | None
    spiegelhalter_p: float | None
    auc: AucEstimate
    notes: tuple[str, ...] = field(default=())
    warnings: tuple[str, ...] = field(default=())
