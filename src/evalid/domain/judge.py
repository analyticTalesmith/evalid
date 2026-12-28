"""A binary automated judge compared with a human reference (US-25, DR-0015)."""

from dataclasses import dataclass

from evalid.domain.agreement import Estimate


@dataclass(frozen=True, slots=True)
class Fingerprint:
    """Identifies a file by name, size and SHA-256 without carrying its text."""

    name: str
    size: int
    sha256: str


@dataclass(frozen=True, slots=True)
class JudgeSetup:
    judge: str
    reference: str
    positive_label: str
    judge_version: str
    rubric: Fingerprint
    prompt: Fingerprint
    judge_threshold: float | None = None
    order_rater: str | None = None
    dimension: str | None = None


@dataclass(frozen=True, slots=True)
class Confusion:
    hits: int
    misses: int
    false_alarms: int
    correct_rejections: int


@dataclass(frozen=True, slots=True)
class JudgeAccuracy:
    cases: int
    missing_reference: int
    missing_judge: int
    confusion: Confusion
    hit_rate: Estimate | None
    false_alarm_rate: Estimate | None
    precision: Estimate | None
    accuracy: Estimate
    kappa: Estimate | None
    kappa_note: str | None
    youden_j: float | None
    misses: tuple[str, ...]
    false_alarms: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CaseTypeAccuracy:
    case_type: str
    confusion: Confusion
    hit_rate: Estimate | None
    false_alarm_rate: Estimate | None


@dataclass(frozen=True, slots=True)
class OrderCheck:
    rater: str
    cases: int
    flips: int
    flip_rate: Estimate
    positive_only_original: int
    positive_only_reordered: int
    p_value: float


@dataclass(frozen=True, slots=True)
class JudgeCalibrationResult:
    setup: JudgeSetup
    confidence_level: float
    holdout_label: str
    holdout: JudgeAccuracy
    by_case_type: tuple[CaseTypeAccuracy, ...]
    order_check: OrderCheck | None
    calibration_label: str | None
    calibration: JudgeAccuracy | None
    other_raters: tuple[str, ...]
    warnings: tuple[str, ...]
