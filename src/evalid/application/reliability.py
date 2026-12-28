"""Score reliability across raters and judges (US-24, DR-0018)."""

from pathlib import Path

from evalid.domain.ports import (
    RatingsReader,
    ReliabilityAnalyzer,
    ReliabilityReportWriter,
)
from evalid.domain.reliability import ReliabilityResult, ReliabilitySetup


class ReliabilityService:
    def __init__(
        self,
        reader: RatingsReader,
        analyzer: ReliabilityAnalyzer,
        report_writer: ReliabilityReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self, source: Path, setup: ReliabilitySetup, *, confidence_level: float = 0.95
    ) -> ReliabilityResult:
        return self._analyzer.analyze(
            self._reader.read(source), setup, confidence_level=confidence_level
        )

    def write_report(self, result: ReliabilityResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
