"""Judge bias probes (rung 4b, DR-0019)."""

from pathlib import Path

from evalid.domain.bias import ProbeResult, ProbeSetup
from evalid.domain.ports import (
    BiasProbeAnalyzer,
    BiasReportWriter,
    CaseFactsReader,
    RatingsReader,
)


class BiasProbeService:
    def __init__(
        self,
        ratings_reader: RatingsReader,
        facts_reader: CaseFactsReader,
        analyzer: BiasProbeAnalyzer,
        report_writer: BiasReportWriter,
    ) -> None:
        self._ratings = ratings_reader
        self._facts = facts_reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self,
        ratings_source: Path,
        facts_source: Path | None,
        setup: ProbeSetup,
        confidence_level: float = 0.95,
    ) -> ProbeResult:
        ratings = self._ratings.read(ratings_source)
        if setup.probe == "central-tendency":
            return self._analyzer.central_tendency(ratings, setup, confidence_level)
        if facts_source is None:
            raise ValueError(f"The {setup.probe} probe needs --cases.")
        facts = self._facts.read(facts_source)
        if setup.probe == "position":
            return self._analyzer.position(ratings, facts, setup, confidence_level)
        if setup.probe == "verbosity":
            return self._analyzer.verbosity(ratings, facts, setup, confidence_level)
        if setup.probe == "self-preference":
            return self._analyzer.self_preference(ratings, facts, setup, confidence_level)
        raise ValueError(f"Unknown probe {setup.probe!r}.")

    def write_report(self, result: ProbeResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
