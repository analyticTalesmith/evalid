"""Generalizability study across raters and repeated runs (rung 5b, DR-0021)."""

from pathlib import Path

from evalid.domain.generalizability import GResult, GSetup
from evalid.domain.ports import (
    GeneralizabilityAnalyzer,
    GeneralizabilityReportWriter,
    ScoresReader,
)


class GeneralizabilityService:
    def __init__(
        self,
        reader: ScoresReader,
        analyzer: GeneralizabilityAnalyzer,
        report_writer: GeneralizabilityReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(self, source: Path, setup: GSetup, confidence_level: float = 0.95) -> GResult:
        return self._analyzer.analyze(self._reader.read(source), setup, confidence_level)

    def write_report(self, result: GResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
