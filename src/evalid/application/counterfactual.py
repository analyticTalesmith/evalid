"""Analyse counterfactual pairs from one run and report them (US-42)."""

from pathlib import Path

from evalid.domain.fairness import CounterfactualResult
from evalid.domain.ports import (
    CounterfactualAnalyzer,
    CounterfactualReportWriter,
    CounterfactualRunReader,
)


class CounterfactualService:
    def __init__(
        self,
        reader: CounterfactualRunReader,
        analyzer: CounterfactualAnalyzer,
        report_writer: CounterfactualReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self,
        source: Path,
        reference: str,
        *,
        attribute: str | None = None,
        margin: float | None = None,
        confidence_level: float = 0.95,
    ) -> CounterfactualResult:
        run = self._reader.read(source, attribute)
        return self._analyzer.analyze(
            run, reference, margin=margin, confidence_level=confidence_level
        )

    def write_report(self, result: CounterfactualResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
