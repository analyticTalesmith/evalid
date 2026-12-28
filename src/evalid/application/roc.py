"""ROC and precision-recall evidence for a scored classifier (US-07)."""

from pathlib import Path

from evalid.domain.ports import RocAnalyzer, RocReportWriter, ScoredRunReader
from evalid.domain.roc import RocResult


class RocService:
    def __init__(
        self, reader: ScoredRunReader, analyzer: RocAnalyzer, report_writer: RocReportWriter
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self,
        source: Path,
        positive_label: str,
        *,
        thresholds: tuple[float, ...] = (),
        confidence_level: float = 0.95,
    ) -> RocResult:
        run = self._reader.read(source, positive_label)
        return self._analyzer.analyze(run, thresholds=thresholds, confidence_level=confidence_level)

    def write_report(self, result: RocResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
