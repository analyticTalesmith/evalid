"""Differential item functioning between two groups (rung 5e, DR-0024)."""

from pathlib import Path

from evalid.domain.dif import DifResult, DifSetup
from evalid.domain.ports import (
    DifAnalyzer,
    DifReportWriter,
    ItemScoresReader,
    SubjectGroupsReader,
)


class DifService:
    def __init__(
        self,
        scores_reader: ItemScoresReader,
        groups_reader: SubjectGroupsReader,
        analyzer: DifAnalyzer,
        report_writer: DifReportWriter,
    ) -> None:
        self._scores_reader = scores_reader
        self._groups_reader = groups_reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def analyze(
        self, scores: Path, groups: Path, setup: DifSetup, confidence_level: float = 0.95
    ) -> DifResult:
        return self._analyzer.analyze(
            self._scores_reader.read(scores),
            self._groups_reader.read(groups),
            setup,
            confidence_level,
        )

    def write_report(self, result: DifResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
