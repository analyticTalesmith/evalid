"""Classical item analysis of summed scores (rung 5c, DR-0022)."""

from pathlib import Path

from evalid.domain.item_analysis import ItemAnalysisResult, ItemSetup
from evalid.domain.ports import ItemAnalyzer, ItemReportWriter, ItemScoresReader


class ItemAnalysisService:
    def __init__(
        self, reader: ItemScoresReader, analyzer: ItemAnalyzer, report_writer: ItemReportWriter
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self, source: Path, setup: ItemSetup, confidence_level: float = 0.95
    ) -> ItemAnalysisResult:
        return self._analyzer.analyze(self._reader.read(source), setup, confidence_level)

    def write_report(self, result: ItemAnalysisResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
