"""A continuous outcome compared between two groups (US-35, DR-0029)."""

from pathlib import Path

from evalid.domain.interpretation import PROMPTFOO_BETTER
from evalid.domain.means import MeanResult, MeanSetup, PromptfooMetric
from evalid.domain.ports import (
    MeanAnalyzer,
    MeanReportWriter,
    MeasurementsReader,
    PairedMetricReader,
)


class MeanComparisonService:
    def __init__(
        self,
        measurements: MeasurementsReader,
        paired_metric: PairedMetricReader,
        analyzer: MeanAnalyzer,
        report_writer: MeanReportWriter,
    ) -> None:
        self._measurements = measurements
        self._paired_metric = paired_metric
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze_file(self, source: Path, metric: str, setup: MeanSetup) -> MeanResult:
        return self._analyzer.analyze(self._measurements.read(source, metric), setup)

    def analyze_promptfoo(
        self,
        baseline: Path,
        candidate: Path,
        metric: PromptfooMetric,
        confidence: float,
        margin: float | None = None,
    ) -> MeanResult:
        """Cases matched by case_id; repeats of one case are averaged (DR-0029). Which
        direction is better follows from the metric (US-37)."""
        data = self._paired_metric.read(baseline, candidate, metric)
        setup = MeanSetup(
            ("baseline", "candidate"),
            "paired",
            confidence,
            average_repeats=True,
            better=PROMPTFOO_BETTER[metric],
            margin=margin,
        )
        return self._analyzer.analyze(data, setup)

    def write_report(self, result: MeanResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
