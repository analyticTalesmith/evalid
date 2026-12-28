"""Propose thresholds for a declared error-cost profile and report them (US-39)."""

from pathlib import Path

from evalid.domain.ports import ScoredRunReader, ThresholdAnalyzer, ThresholdReportWriter
from evalid.domain.thresholds import ThresholdResult, resolve_profile


class ThresholdService:
    def __init__(
        self,
        reader: ScoredRunReader,
        analyzer: ThresholdAnalyzer,
        report_writer: ThresholdReportWriter,
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self,
        source: Path,
        positive_label: str,
        *,
        profile: str | None = None,
        holdout_source: Path | None = None,
        confidence_level: float = 0.95,
    ) -> ThresholdResult:
        run = self._reader.read(source, positive_label)
        holdout = (
            self._reader.read(holdout_source, positive_label)
            if holdout_source is not None
            else None
        )
        declared = run.declared_profiles + (holdout.declared_profiles if holdout else ())
        chosen, origin = resolve_profile(profile, declared)
        return self._analyzer.analyze(
            run,
            chosen,
            profile_source=origin,
            holdout=holdout,
            confidence_level=confidence_level,
        )

    def write_report(self, result: ThresholdResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
