"""Drift across scheduled runs of a fixed suite (US-46, US-76, DR-0049, DR-0058)."""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from evalid.domain.drift import (
    AlertSide,
    DriftPending,
    DriftResult,
    DriftSetup,
    latest_run_alert,
    pending,
)
from evalid.domain.drift_series import RecordedRun, SeriesMetric, add_runs, summarize_run
from evalid.domain.ports import (
    DriftAnalyzer,
    DriftReportWriter,
    DriftSeriesStore,
    EvaluationRunReader,
)


class DriftService:
    def __init__(
        self,
        store: DriftSeriesStore,
        runs: EvaluationRunReader,
        analyzer: DriftAnalyzer,
        report_writer: DriftReportWriter,
    ) -> None:
        self._store = store
        self._runs = runs
        self._analyzer = analyzer
        self._report_writer = report_writer

    def add_runs(
        self, series: Path, sources: Sequence[Path], metric: SeriesMetric, run_at: str | None
    ) -> int:
        """Record each run as one row, or none if any is refused; how many were new."""
        new = [self._summarize(source, metric, run_at) for source in sources]
        rows, added = add_runs(self._store.read_recorded(series), new)
        if added:
            self._store.write(series, rows)
        return added

    def analyze_file(
        self,
        source: Path,
        metric: str | None,
        setup: DriftSetup,
        alert_on: AlertSide | None = None,
        collecting: bool = False,
    ) -> DriftResult | DriftPending:
        """Chart the series. With an alert, or while `collecting` runs, a series that can't be
        charted yet is described instead of refused."""
        series = self._store.read(source, metric)
        if alert_on is not None or collecting:
            waiting = pending(series, setup, alert_on)
            if waiting is not None:
                return waiting
        if alert_on is None:
            return self._analyzer.analyze(series, setup)
        result = self._analyzer.analyze(series, replace(setup, cap_ewma=True))
        return replace(result, alert=latest_run_alert(result, alert_on))

    def write_report(self, result: DriftResult | DriftPending, destination: Path) -> None:
        self._report_writer.write(result, destination)

    def _summarize(self, source: Path, metric: SeriesMetric, given: str | None) -> RecordedRun:
        run = self._runs.read(source)
        if run.run_at is not None and given is not None:
            raise ValueError(f"{source.name} records when it ran, so leave --run-at out.")
        text = run.run_at or given
        if text is None:
            raise ValueError(f"{source.name} doesn't record when it ran. Give it with --run-at.")
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            moment = None
        if moment is None or moment.utcoffset() is None:
            raise ValueError(
                f"The time of {source.name} must be ISO 8601 with a time zone, such as "
                "2026-11-30T06:00:00Z."
            )
        return summarize_run(run, metric, moment)
