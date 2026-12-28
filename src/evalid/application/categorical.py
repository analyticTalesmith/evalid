"""Categorical outcomes compared across independent groups (US-34, DR-0028)."""

from pathlib import Path

from evalid.domain.categorical import CategoricalResult, CategoricalSetup
from evalid.domain.ports import (
    CategoricalAnalyzer,
    CategoricalReportWriter,
    OutcomesReader,
)


class CategoricalService:
    def __init__(
        self,
        reader: OutcomesReader,
        analyzer: CategoricalAnalyzer,
        report_writer: CategoricalReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(self, source: Path, setup: CategoricalSetup) -> CategoricalResult:
        return self._analyzer.analyze(self._reader.read(source), setup)

    def write_report(self, result: CategoricalResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
