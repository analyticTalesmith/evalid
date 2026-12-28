"""ROC and precision-recall evidence for a scored classifier (US-07, DR-0011)."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class AucEstimate:
    """ROC AUC with its DeLong standard error; no interval when it is degenerate."""

    estimate: float
    standard_error: float
    lower: float | None
    upper: float | None
    confidence_level: float


@dataclass(frozen=True, slots=True)
class RocPoint:
    """Counts when cases scoring at or above the threshold are flagged; None flags nothing."""

    threshold: float | None
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    sensitivity: float
    false_positive_rate: float
    precision: float | None


@dataclass(frozen=True, slots=True)
class RocResult:
    label: str
    positive_label: str
    positives: int
    negatives: int
    prevalence: float
    excluded_errors: int
    unusable_scores: int
    auc: AucEstimate
    average_precision: float
    random_average_precision: float
    operating_points: tuple[RocPoint, ...]
    thresholds_source: Literal["selected", "quartiles"]
    curve: tuple[RocPoint, ...]
