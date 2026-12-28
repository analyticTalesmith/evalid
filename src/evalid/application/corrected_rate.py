"""A judge-scored pass rate corrected for the judge's held-out errors (DR-0016)."""

from pathlib import Path

from evalid.domain.corrected_rate import CorrectedRate
from evalid.domain.judge import JudgeSetup
from evalid.domain.ports import (
    CorrectedRateAnalyzer,
    CorrectedRateReportWriter,
    FileFingerprinter,
    RatingsReader,
)


class CorrectedRateService:
    def __init__(
        self,
        reader: RatingsReader,
        fingerprinter: FileFingerprinter,
        analyzer: CorrectedRateAnalyzer,
        report_writer: CorrectedRateReportWriter,
    ) -> None:
        self._reader = reader
        self._fingerprinter = fingerprinter
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self,
        suite: Path,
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
        dimension: str | None = None,
        confidence_level: float = 0.95,
    ) -> CorrectedRate:
        setup = JudgeSetup(
            judge=judge,
            reference=reference,
            positive_label=positive_label,
            judge_version=judge_version,
            rubric=self._fingerprinter.fingerprint(rubric),
            prompt=self._fingerprinter.fingerprint(prompt),
            judge_threshold=judge_threshold,
            dimension=dimension,
        )
        return self._analyzer.analyze(
            self._reader.read(holdout),
            setup,
            self._reader.read(suite),
            calibration=None if calibration is None else self._reader.read(calibration),
            confidence_level=confidence_level,
        )

    def write_report(self, result: CorrectedRate, destination: Path) -> None:
        self._report_writer.write(result, destination)
