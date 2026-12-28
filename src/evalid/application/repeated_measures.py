"""Conditions compared on the same cases, read from a results table (DR-0034, DR-0035,
DR-0036)."""

from pathlib import Path

from evalid.domain.interaction import InteractionResult
from evalid.domain.means import PromptfooMetric
from evalid.domain.ports import (
    InteractionAnalyzer,
    InteractionReportWriter,
    PromptfooResultsTableReader,
    RepeatedMeasuresAnalyzer,
    RepeatedMeasuresReportWriter,
    ResultsTableReader,
)
from evalid.domain.results_table import (
    OutcomeKind,
    RepeatedResult,
    RepeatedSetup,
    ResultsTable,
)


class RepeatedMeasuresService:
    def __init__(
        self,
        csv_reader: ResultsTableReader,
        promptfoo_reader: PromptfooResultsTableReader,
        analyzer: RepeatedMeasuresAnalyzer,
        interaction_analyzer: InteractionAnalyzer,
        report_writer: RepeatedMeasuresReportWriter,
        interaction_writer: InteractionReportWriter,
    ) -> None:
        self._csv = csv_reader
        self._promptfoo = promptfoo_reader
        self._analyzer = analyzer
        self._interaction = interaction_analyzer
        self._report_writer = report_writer
        self._interaction_writer = interaction_writer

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

    def analyze(self, table: ResultsTable, setup: RepeatedSetup) -> RepeatedResult:
        return self._analyzer.analyze(table, setup)

    def analyze_interaction(self, table: ResultsTable, setup: RepeatedSetup) -> InteractionResult:
        return self._interaction.analyze(table, setup)

    def analyze_csv(
        self, source: Path, outcome: OutcomeKind, metric: str, setup: RepeatedSetup
    ) -> RepeatedResult:
        return self.analyze(self.read_csv(source, setup.factors, outcome, metric), setup)

    def analyze_promptfoo(
        self,
        files: tuple[tuple[str | None, Path], ...],
        file_factor: str | None,
        outcome: OutcomeKind,
        metric: PromptfooMetric | None,
        setup: RepeatedSetup,
    ) -> RepeatedResult:
        table = self.read_promptfoo(files, file_factor, setup.factors, outcome, metric)
        return self.analyze(table, setup)

    def write_report(self, result: RepeatedResult, destination: Path) -> None:
        self._report_writer.write(result, destination)

    def write_interaction_report(self, result: InteractionResult, destination: Path) -> None:
        self._interaction_writer.write(result, destination)
