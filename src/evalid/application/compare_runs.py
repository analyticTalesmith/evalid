"""Coordinate run loading and pure statistical comparisons."""

from pathlib import Path

from evalid.domain.analysis import ComparisonResult
from evalid.domain.evaluation import EvaluationRun
from evalid.domain.ports import (
    ComparisonAnalyzer,
    ComparisonReportWriter,
    EvaluationRunReader,
)


class ComparisonService:
    def __init__(
        self,
        reader: EvaluationRunReader,
        analyzer: ComparisonAnalyzer,
        report_writer: ComparisonReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def compare(
        self,
        baseline_source: Path,
        candidate_source: Path,
        confidence_level: float = 0.95,
        bootstrap_iterations: int = 10_000,
        seed: int = 0,
        margin: float | None = None,
        repeated: bool = False,
    ) -> ComparisonResult:
        return self.compare_runs(
            self._reader.read(baseline_source),
            self._reader.read(candidate_source),
            confidence_level,
            bootstrap_iterations,
            seed,
            margin,
            repeated,
        )

    def read(self, source: Path) -> EvaluationRun:
        return self._reader.read(source)

    def compare_runs(
        self,
        baseline: EvaluationRun,
        candidate: EvaluationRun,
        confidence_level: float,
        bootstrap_iterations: int,
        seed: int,
        margin: float | None,
        repeated: bool,
    ) -> ComparisonResult:
        return self._analyzer.compare(
            baseline,
            candidate,
            confidence_level,
            bootstrap_iterations,
            seed,
            margin,
            repeated,
        )

    def write_report(self, result: ComparisonResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
