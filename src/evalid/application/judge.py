"""A binary automated judge compared with a human reference (US-25)."""

from pathlib import Path

from evalid.domain.judge import JudgeCalibrationResult, JudgeSetup
from evalid.domain.ports import (
    FileFingerprinter,
    JudgeAnalyzer,
    JudgeReportWriter,
    RatingsReader,
)


class JudgeCalibrationService:
    def __init__(
        self,
        reader: RatingsReader,
        fingerprinter: FileFingerprinter,
        analyzer: JudgeAnalyzer,
        report_writer: JudgeReportWriter,
    ) -> None:
        self._reader = reader
        self._fingerprinter = fingerprinter
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self,
        holdout: Path,
        *,
        judge: str,
        reference: str,
        positive_label: str,
        judge_version: str,
        rubric: Path,
        prompt: Path,
        calibration: Path | None = None,
        judge_threshold: float | None = None,
        order_rater: str | None = None,
        dimension: str | None = None,
        confidence_level: float = 0.95,
    ) -> JudgeCalibrationResult:
        setup = JudgeSetup(
            judge=judge,
            reference=reference,
            positive_label=positive_label,
            judge_version=judge_version,
            rubric=self._fingerprinter.fingerprint(rubric),
            prompt=self._fingerprinter.fingerprint(prompt),
            judge_threshold=judge_threshold,
            order_rater=order_rater,
            dimension=dimension,
        )
        return self._analyzer.analyze(
            self._reader.read(holdout),
            setup,
            calibration=None if calibration is None else self._reader.read(calibration),
            confidence_level=confidence_level,
        )

    def write_report(self, result: JudgeCalibrationResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
