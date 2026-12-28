"""Run-to-run repeatability of one configuration (US-45, DR-0048)."""

from pathlib import Path

from evalid.domain.ports import (
    RepeatabilityAnalyzer,
    RepeatabilityReportWriter,
    RepeatedRunsReader,
)
from evalid.domain.repeatability import RepeatabilityResult, RepeatabilitySetup, Scale


class RepeatabilityService:
    def __init__(
        self,
        reader: RepeatedRunsReader,
        analyzer: RepeatabilityAnalyzer,
        report_writer: RepeatabilityReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze_run(
        self, source: Path, metric: str, scorer: str | None, setup: RepeatabilitySetup
    ) -> RepeatabilityResult:
        return self._analyzer.analyze(self._reader.read_run(source, metric, scorer), setup)

    def analyze_csv(
        self, source: Path, scale: Scale, metric: str, setup: RepeatabilitySetup
    ) -> RepeatabilityResult:
        return self._analyzer.analyze(self._reader.read_csv(source, scale, metric), setup)

    def write_report(self, result: RepeatabilityResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
