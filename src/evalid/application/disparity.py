"""Analyse subgroup outcome rates from one run and report them (US-43)."""

from pathlib import Path

from evalid.domain.disparity import DisparityResult
from evalid.domain.ports import DisparityAnalyzer, DisparityReportWriter, SubgroupRunReader


class DisparityService:
    def __init__(
        self,
        reader: SubgroupRunReader,
        analyzer: DisparityAnalyzer,
        report_writer: DisparityReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self, source: Path, attribute: str, reference: str, *, confidence_level: float = 0.95
    ) -> DisparityResult:
        run = self._reader.read(source, attribute)
        return self._analyzer.analyze(run, reference, confidence_level=confidence_level)

    def write_report(self, result: DisparityResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
