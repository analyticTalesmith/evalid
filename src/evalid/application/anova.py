"""A continuous outcome compared across three or more independent groups (US-36, DR-0030)."""

from pathlib import Path

from evalid.domain.anova import AnovaResult, AnovaSetup
from evalid.domain.ports import AnovaAnalyzer, AnovaReportWriter, MeasurementsReader


class AnovaService:
    def __init__(
        self,
        measurements: MeasurementsReader,
        analyzer: AnovaAnalyzer,
        report_writer: AnovaReportWriter,
    ) -> None:
        self._measurements = measurements
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze_file(self, source: Path, metric: str, setup: AnovaSetup) -> AnovaResult:
        return self._analyzer.analyze(self._measurements.read(source, metric), setup)

    def write_report(self, result: AnovaResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
