"""Coordinate run loading and pure statistical comparisons."""

from dataclasses import replace
from pathlib import Path

from evalid.domain.analysis import ComparisonResult, NewErrors
from evalid.domain.evaluation import EvaluationRun
from evalid.domain.ports import (
    ComparisonAnalyzer,
    ComparisonReportWriter,
    EvaluationRunReader,
)
from evalid.domain.recount import count_new_errors_as_failures, missing_runs
from evalid.domain.suite_changes import require_unedited, require_whole_run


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
        """Compare two saved runs under the gate's rules for stopped runs, edited cases and new
        errors (DR-0062). Raises ValueError for a stopped run or runs whose cases differ."""
        baseline = self._reader.read(baseline_source)
        candidate = self._reader.read(candidate_source)
        require_whole_run(baseline, "baseline")
        require_whole_run(candidate, "candidate")

        def analyze(run: EvaluationRun) -> ComparisonResult:
            return self.compare_runs(
                baseline, run, confidence_level, bootstrap_iterations, seed, margin, repeated
            )

        result = analyze(candidate)
        unchecked = require_unedited(baseline, candidate)
        missing = missing_runs(baseline, candidate, None).total()
        if unchecked or missing:
            result = replace(result, unchecked_for_edits=unchecked, missing_runs=missing)
        recount = count_new_errors_as_failures(baseline, candidate)
        if recount.new_errors:
            recounted = analyze(recount.run).decision
            result = replace(result, new_errors=NewErrors(recount.new_errors, recounted))
        return result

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
