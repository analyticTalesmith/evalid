"""Measurement invariance between two groups (rung 5g, DR-0026)."""

from pathlib import Path

from evalid.domain.dif import DifSetup
from evalid.domain.invariance import InvarianceResult
from evalid.domain.ports import (
    InvarianceAnalyzer,
    InvarianceReportWriter,
    ItemScoresReader,
    SubjectGroupsReader,
)


class InvarianceService:
    def __init__(
        self,
        scores_reader: ItemScoresReader,
        groups_reader: SubjectGroupsReader,
        analyzer: InvarianceAnalyzer,
        report_writer: InvarianceReportWriter,
    ) -> None:
        self._scores_reader = scores_reader
        self._groups_reader = groups_reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(self, scores: Path, groups: Path, setup: DifSetup) -> InvarianceResult:
        return self._analyzer.analyze(
            self._scores_reader.read(scores), self._groups_reader.read(groups), setup
        )

    def write_report(self, result: InvarianceResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
