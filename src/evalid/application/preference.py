"""Pairwise preference across systems (rung 5a, DR-0020)."""

from pathlib import Path

from evalid.domain.ports import (
    ComparisonsReader,
    PreferenceAnalyzer,
    PreferenceReportWriter,
)
from evalid.domain.preference import PreferenceResult


class PreferenceService:
    def __init__(
        self,
        reader: ComparisonsReader,
        analyzer: PreferenceAnalyzer,
        report_writer: PreferenceReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self, source: Path, reference: str, confidence_level: float = 0.95
    ) -> PreferenceResult:
        return self._analyzer.analyze(self._reader.read(source), reference, confidence_level)

    def write_report(self, result: PreferenceResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
