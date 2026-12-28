"""Rasch and 2PL item response theory (rung 5f, DR-0025)."""

from pathlib import Path

from evalid.domain.irt import IrtResult, IrtSetup
from evalid.domain.ports import IrtAnalyzer, IrtReportWriter, ItemScoresReader


class IrtService:
    def __init__(
        self,
        scores_reader: ItemScoresReader,
        analyzer: IrtAnalyzer,
        report_writer: IrtReportWriter,
    ) -> None:
        self._scores_reader = scores_reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(self, scores: Path, setup: IrtSetup) -> IrtResult:
        return self._analyzer.analyze(self._scores_reader.read(scores), setup)

    def write_report(self, result: IrtResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
