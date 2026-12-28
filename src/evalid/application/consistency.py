"""Is an asset's effect consistent across models? (US-47, DR-0051)"""

from pathlib import Path

from evalid.domain.consistency import ConsistencyResult, ConsistencySetup
from evalid.domain.means import PromptfooMetric
from evalid.domain.ports import (
    ConsistencyAnalyzer,
    ConsistencyReportWriter,
    PromptfooResultsTableReader,
    ResultsTableReader,
)
from evalid.domain.results_table import OutcomeKind, ResultsTable


class ConsistencyService:
    def __init__(
        self,
        csv_reader: ResultsTableReader,
        promptfoo_reader: PromptfooResultsTableReader,
        analyzer: ConsistencyAnalyzer,
        report_writer: ConsistencyReportWriter,
    ) -> None:
        self._csv = csv_reader
        self._promptfoo = promptfoo_reader
        self._analyzer = analyzer
        self._report_writer = report_writer

    def read_csv(
        self, source: Path, factors: tuple[str, ...], outcome: OutcomeKind, metric: str
    ) -> ResultsTable:
        return self._csv.read(source, factors, outcome, metric)

    def read_promptfoo(
        self,
        files: tuple[tuple[str | None, Path], ...],
        file_factor: str | None,
        factors: tuple[str, ...],
        outcome: OutcomeKind,
        metric: PromptfooMetric | None,
    ) -> ResultsTable:
        return self._promptfoo.read(files, file_factor, factors, outcome, metric)

    def analyze(self, table: ResultsTable, setup: ConsistencySetup) -> ConsistencyResult:
        return self._analyzer.analyze(table, setup)

    def write_report(self, result: ConsistencyResult, destination: Path) -> None:
        self._report_writer.write(result, destination)
