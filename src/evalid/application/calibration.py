"""Probability calibration and scoring rules (US-41, DR-0027)."""

from pathlib import Path

from evalid.domain.calibration import CalibrationResult
from evalid.domain.ports import (
    CalibrationAnalyzer,
    CalibrationReportWriter,
    ScoredRunReader,
)


class CalibrationService:
    def __init__(
        self,
        reader: ScoredRunReader,
        analyzer: CalibrationAnalyzer,
        report_writer: CalibrationReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self, source: Path, positive_label: str, scale: str, bins: int, confidence_level: float
    ) -> CalibrationResult:
        run = self._reader.read(source, positive_label)
        return self._analyzer.analyze(run, scale, bins, confidence_level)

    def write_report(self, result: CalibrationResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
