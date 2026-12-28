"""Coordinate classification export reading, analysis, and reporting (DR-0032)."""

from pathlib import Path

from evalid.domain.analysis import ClassificationComparisonResult, ClassificationSummary
from evalid.domain.classification import ClassificationDesign
from evalid.domain.ports import (
    ClassificationAnalyzer,
    ClassificationReportWriter,
    ClassificationRunReader,
)


class ClassificationComparisonService:
    def __init__(
        self,
        reader: ClassificationRunReader,
        analyzer: ClassificationAnalyzer,
        report_writer: ClassificationReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def summarize(
        self, source: Path, design: ClassificationDesign, confidence_level: float = 0.95
    ) -> ClassificationSummary:
        return self._analyzer.summarize(self._reader.read(source), design, confidence_level)

    def compare(
        self,
        baseline_source: Path,
        candidate_source: Path,
        design: ClassificationDesign,
        confidence_level: float = 0.95,
        bootstrap_iterations: int = 10_000,
        seed: int = 0,
        margin: float | None = None,
    ) -> ClassificationComparisonResult:
        baseline = self._reader.read(baseline_source)
        candidate = self._reader.read(candidate_source)
        return self._analyzer.compare(
            baseline, candidate, design, confidence_level, bootstrap_iterations, seed, margin
        )

    def write_summary(self, summary: ClassificationSummary, destination: Path) -> None:
        self._report_writer.write_summary(summary, destination)

    def write_report(self, result: ClassificationComparisonResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
