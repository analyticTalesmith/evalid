"""A judge-scored pass rate corrected for the judge's held-out errors (DR-0016)."""

from dataclasses import dataclass

from evalid.domain.agreement import Estimate
from evalid.domain.judge import JudgeCalibrationResult


@dataclass(frozen=True, slots=True)
class CorrectedRate:
    calibration: JudgeCalibrationResult
    suite_label: str
    suite_cases: int
    suite_missing_judge: int
    suite_other_raters: tuple[str, ...]
    judge_positives: int
    apparent_pass_rate: Estimate
    sensitivity: float
    specificity: float
    youden_j: float
    raw_failure_estimate: float
    corrected_failure_rate: Estimate
    corrected_pass_rate: Estimate
    warnings: tuple[str, ...]
