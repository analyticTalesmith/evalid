"""Ports that keep application logic independent from file formats and output."""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Protocol

from evalid.domain.agreement import AgreementResult, RatingSet, Scale
from evalid.domain.analysis import (
    ClassificationComparisonResult,
    ClassificationSummary,
    ComparisonResult,
)
from evalid.domain.anova import AnovaResult, AnovaSetup
from evalid.domain.baseline import BaselineRecord
from evalid.domain.bias import (
    CaseFactsSet,
    CentralTendencyResult,
    PositionResult,
    ProbeResult,
    ProbeSetup,
    SelfPreferenceResult,
    VerbosityResult,
)
from evalid.domain.calibration import CalibrationResult
from evalid.domain.categorical import (
    CategoricalData,
    CategoricalResult,
    CategoricalSetup,
)
from evalid.domain.classification import ClassificationDesign, ClassificationRun
from evalid.domain.consistency import ConsistencyResult, ConsistencySetup
from evalid.domain.corrected_rate import CorrectedRate
from evalid.domain.dif import DifResult, DifSetup
from evalid.domain.disparity import DisparityResult, SubgroupRun
from evalid.domain.drift import DriftPending, DriftResult, DriftSeries, DriftSetup
from evalid.domain.drift_series import RecordedRun
from evalid.domain.eval_kinds import KindDeclaration
from evalid.domain.evaluation import EvaluationRun
from evalid.domain.fairness import CounterfactualResult, CounterfactualRun
from evalid.domain.gate import GateOutcome
from evalid.domain.gate_limits import GateLimit, LimitCheck
from evalid.domain.generalizability import GResult, GSetup, ScoreSet
from evalid.domain.holdout import HoldoutManifest, HoldoutResult
from evalid.domain.interaction import InteractionResult
from evalid.domain.invariance import InvarianceResult
from evalid.domain.irt import IrtResult, IrtSetup
from evalid.domain.item_analysis import ItemAnalysisResult, ItemScoreSet, ItemSetup
from evalid.domain.judge import Fingerprint, JudgeCalibrationResult, JudgeSetup
from evalid.domain.labelling import LabelCase, RatingRow
from evalid.domain.means import MeanResult, MeanSetup, MeasurementData, PromptfooMetric
from evalid.domain.preference import ComparisonSet, PreferenceResult
from evalid.domain.reliability import ReliabilityResult, ReliabilitySetup
from evalid.domain.repeatability import (
    RepeatabilityResult,
    RepeatabilitySetup,
    RepeatedRuns,
)
from evalid.domain.repeatability import Scale as RunScale
from evalid.domain.results_table import (
    OutcomeKind,
    RepeatedResult,
    RepeatedSetup,
    ResultsTable,
)
from evalid.domain.review import KeyEntry
from evalid.domain.roc import RocResult
from evalid.domain.thresholds import ErrorCostProfile, ScoredRun, ThresholdResult
from evalid.domain.validity import ValidityRecord, ValidityReview


class EvaluationRunReader(Protocol):
    """Reader whose runs contain unique, stable case identifiers."""

    def read(self, source: Path) -> EvaluationRun:
        """Read one evaluation export into the domain contract."""
        ...


class ComparisonAnalyzer(Protocol):
    def compare(
        self,
        baseline: EvaluationRun,
        candidate: EvaluationRun,
        confidence_level: float,
        bootstrap_iterations: int,
        seed: int,
        margin: float | None,
        repeated: bool,
    ) -> ComparisonResult:
        """Analyze two runs using the selected statistical methods."""
        ...


class ComparisonReportWriter(Protocol):
    def write(self, result: ComparisonResult, destination: Path) -> None:
        """Write a comparison report to a local destination."""
        ...


class ClassificationRunReader(Protocol):
    def read(self, source: Path) -> ClassificationRun:
        """Read reference and predicted labels from one evaluation export."""
        ...


class ClassificationAnalyzer(Protocol):
    def summarize(
        self, run: ClassificationRun, design: ClassificationDesign, confidence_level: float
    ) -> ClassificationSummary:
        """Measure one run against the declared classification task."""
        ...

    def compare(
        self,
        baseline: ClassificationRun,
        candidate: ClassificationRun,
        design: ClassificationDesign,
        confidence_level: float,
        bootstrap_iterations: int,
        seed: int,
        margin: float | None = None,
    ) -> ClassificationComparisonResult:
        """Compare aligned classification cases and class-level metrics."""
        ...


class ClassificationReportWriter(Protocol):
    def write_summary(self, summary: ClassificationSummary, destination: Path) -> None:
        """Write a single-run classification report locally."""
        ...

    def write(
        self,
        result: ClassificationComparisonResult,
        destination: Path,
    ) -> None:
        """Write an aggregate classification report locally."""
        ...


class BaselineStore(Protocol):
    """Accepted baselines and the records of their acceptance (DR-0056)."""

    def exists(self, baseline: Path) -> bool:
        """Whether there is a baseline, or the record of one whose file is gone."""
        ...

    def write(self, baseline: Path, run: EvaluationRun, record: BaselineRecord) -> None:
        """Write the run, without prompts or outputs, and its record: both or neither."""
        ...

    def read_record(self, baseline: Path) -> BaselineRecord | None:
        """The baseline's record, if it has one. Raises ValueError if the baseline is missing
        or changed after it was accepted."""
        ...


class GateReportRenderer(Protocol):
    def render(self, outcome: GateOutcome) -> str:
        """The full human-readable gate report."""
        ...

    def render_brief(self, outcome: GateOutcome) -> str:
        """Settings and decision only, with no case-level detail."""
        ...


class GateSummaryRenderer(Protocol):
    def render(self, outcome: GateOutcome) -> str:
        """An aggregate-only, machine-readable summary."""
        ...


class GateOutputStore(Protocol):
    def remove(self, paths: Sequence[Path]) -> None:
        """Remove outputs if present."""
        ...

    def replace_all(self, files: Sequence[tuple[Path, str]]) -> None:
        """Write every file or none of them."""
        ...


class GatePublisher(Protocol):
    def publish(self, outcome: GateOutcome, brief: str) -> None:
        """Expose the outcome to the surrounding CI system, if any."""
        ...


class CounterfactualRunReader(Protocol):
    def read(self, source: Path, attribute: str | None) -> CounterfactualRun:
        """Read variant rows for one attribute."""
        ...


class CounterfactualAnalyzer(Protocol):
    def analyze(
        self,
        run: CounterfactualRun,
        reference: str,
        *,
        margin: float | None = None,
        confidence_level: float = 0.95,
    ) -> CounterfactualResult:
        """Compare each variant with the declared reference."""
        ...


class CounterfactualReportWriter(Protocol):
    def write(self, result: CounterfactualResult, destination: Path) -> None:
        """Write a human-readable fairness report."""
        ...


class SubgroupRunReader(Protocol):
    def read(self, source: Path, attribute: str) -> SubgroupRun:
        """Read each case's subgroup label for one attribute."""
        ...


class DisparityAnalyzer(Protocol):
    def analyze(
        self, run: SubgroupRun, reference: str, *, confidence_level: float = 0.95
    ) -> DisparityResult:
        """Compare each subgroup with the declared reference group."""
        ...


class DisparityReportWriter(Protocol):
    def write(self, result: DisparityResult, destination: Path) -> None:
        """Write a human-readable disparity report."""
        ...


class ScoredRunReader(Protocol):
    def read(self, source: Path, positive_label: str) -> ScoredRun:
        """Read reference classes and numeric scores."""
        ...


class ThresholdAnalyzer(Protocol):
    def analyze(
        self,
        run: ScoredRun,
        profile: ErrorCostProfile,
        *,
        profile_source: str = "command line",
        holdout: ScoredRun | None = None,
        confidence_level: float = 0.95,
    ) -> ThresholdResult:
        """Propose a threshold for each error-cost profile."""
        ...


class ThresholdReportWriter(Protocol):
    def write(self, result: ThresholdResult, destination: Path) -> None:
        """Write a human-readable threshold report."""
        ...


class RocAnalyzer(Protocol):
    def analyze(
        self,
        run: ScoredRun,
        *,
        thresholds: tuple[float, ...] = (),
        confidence_level: float = 0.95,
    ) -> RocResult:
        """Summarise ranking quality and operating points."""
        ...


class RocReportWriter(Protocol):
    def write(self, result: RocResult, destination: Path) -> None:
        """Write a human-readable ROC and precision-recall report."""
        ...


class CalibrationAnalyzer(Protocol):
    def analyze(
        self, run: ScoredRun, scale: str, bins: int, confidence_level: float
    ) -> CalibrationResult:
        """Score predicted probabilities and check their calibration (DR-0027)."""
        ...


class CalibrationReportWriter(Protocol):
    def write(self, result: CalibrationResult, destination: Path) -> None:
        """Write a human-readable calibration and scoring report."""
        ...


class KindDeclarationReader(Protocol):
    def read(self, source: Path) -> tuple[KindDeclaration, ...]:
        """Read each case's declared eval kind and its kind-specific metadata."""
        ...


class RatingsReader(Protocol):
    def read(self, source: Path) -> RatingSet:
        """Read one row per rating; free-text notes are discarded."""
        ...


class AgreementAnalyzer(Protocol):
    def analyze(
        self,
        ratings: RatingSet,
        scale: Scale,
        *,
        confidence_level: float = 0.95,
        adjudication: str | None = None,
        seed: int = 0,
    ) -> AgreementResult:
        """Rater agreement for each dimension."""
        ...


class AgreementReportWriter(Protocol):
    def write(self, result: AgreementResult, destination: Path) -> None:
        """Write a human-readable agreement report."""
        ...


class FileFingerprinter(Protocol):
    def fingerprint(self, source: Path) -> Fingerprint:
        """Name, size and SHA-256 of a file; its text is not kept."""
        ...


class JudgeAnalyzer(Protocol):
    def analyze(
        self,
        holdout: RatingSet,
        setup: JudgeSetup,
        *,
        calibration: RatingSet | None = None,
        confidence_level: float = 0.95,
    ) -> JudgeCalibrationResult:
        """Held-out accuracy of a binary judge against a human reference."""
        ...


class JudgeReportWriter(Protocol):
    def write(self, result: JudgeCalibrationResult, destination: Path) -> None:
        """Write a human-readable judge calibration report."""
        ...


class CorrectedRateAnalyzer(Protocol):
    def analyze(
        self,
        holdout: RatingSet,
        setup: JudgeSetup,
        suite: RatingSet,
        *,
        calibration: RatingSet | None = None,
        confidence_level: float = 0.95,
    ) -> CorrectedRate:
        """Suite pass rate corrected for the judge's held-out errors."""
        ...


class CorrectedRateReportWriter(Protocol):
    def write(self, result: CorrectedRate, destination: Path) -> None:
        """Write a human-readable corrected pass-rate report."""
        ...


class CasesReader(Protocol):
    def read(self, source: Path) -> tuple[LabelCase, ...]:
        """Read the cases to label, in file order."""
        ...


class ReviewStore(Protocol):
    def write_items(
        self, cases: Path, key: Path, items: Sequence[LabelCase], entries: Sequence[KeyEntry]
    ) -> None:
        """Write the items to label and their key, never over existing files."""
        ...

    def read_key(self, source: Path) -> tuple[KeyEntry, ...]: ...

    def write_runs(self, runs: Mapping[Path, Mapping[str, str]]) -> None:
        """Write each version's verdicts as a run file, never over an existing one."""
        ...


class RatingsStore(Protocol):
    def load(self) -> tuple[RatingRow, ...]:
        """Every row of the ratings file, or none when it does not exist yet."""
        ...

    def save(self, rows: tuple[RatingRow, ...]) -> None:
        """Replace the file with these rows all at once, or raise OSError and change nothing."""
        ...


class ReliabilityAnalyzer(Protocol):
    def analyze(
        self, ratings: RatingSet, setup: ReliabilitySetup, *, confidence_level: float = 0.95
    ) -> ReliabilityResult:
        """ICC and SEM for the declared use of the scores."""
        ...


class ReliabilityReportWriter(Protocol):
    def write(self, result: ReliabilityResult, destination: Path) -> None:
        """Write a human-readable reliability report."""
        ...


class CaseFactsReader(Protocol):
    def read(self, source: Path) -> CaseFactsSet:
        """Read one row per case: base item, variant and source (DR-0019)."""
        ...


class BiasProbeAnalyzer(Protocol):
    def position(
        self, ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
    ) -> PositionResult: ...

    def verbosity(
        self, ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
    ) -> VerbosityResult: ...

    def self_preference(
        self, ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
    ) -> SelfPreferenceResult: ...

    def central_tendency(
        self, ratings: RatingSet, setup: ProbeSetup, confidence_level: float
    ) -> CentralTendencyResult: ...


class BiasReportWriter(Protocol):
    def write(self, result: ProbeResult, destination: Path) -> None:
        """Write a human-readable bias probe report."""
        ...


class ComparisonsReader(Protocol):
    def read(self, source: Path) -> ComparisonSet:
        """Read one row per pairwise judgment (DR-0020)."""
        ...


class PreferenceAnalyzer(Protocol):
    def analyze(
        self, data: ComparisonSet, reference: str, confidence_level: float = 0.95
    ) -> PreferenceResult:
        """Bradley-Terry strengths relative to the reference."""
        ...


class PreferenceReportWriter(Protocol):
    def write(self, result: PreferenceResult, destination: Path) -> None:
        """Write a human-readable preference report."""
        ...


class ScoresReader(Protocol):
    def read(self, source: Path) -> ScoreSet:
        """Read one row per score by a rater in a run (DR-0021)."""
        ...


class GeneralizabilityAnalyzer(Protocol):
    def analyze(self, data: ScoreSet, setup: GSetup, confidence_level: float = 0.95) -> GResult:
        """G-study variance components and D-study coefficients."""
        ...


class GeneralizabilityReportWriter(Protocol):
    def write(self, result: GResult, destination: Path) -> None:
        """Write a human-readable generalizability report."""
        ...


class ItemScoresReader(Protocol):
    def read(self, source: Path) -> ItemScoreSet:
        """Read one row per score of a subject on an item (DR-0022)."""
        ...


class ItemAnalyzer(Protocol):
    def analyze(
        self, data: ItemScoreSet, setup: ItemSetup, confidence_level: float = 0.95
    ) -> ItemAnalysisResult:
        """Cronbach's alpha and item statistics."""
        ...


class ItemReportWriter(Protocol):
    def write(self, result: ItemAnalysisResult, destination: Path) -> None:
        """Write a human-readable item analysis report."""
        ...


class ValidityRecordReader(Protocol):
    def read(self, source: Path) -> ValidityRecord:
        """Read a validity evidence record (DR-0023)."""
        ...


class ValidityReportWriter(Protocol):
    def write(self, review: ValidityReview, destination: Path) -> None:
        """Write a human-readable validity record report."""
        ...


class SubjectGroupsReader(Protocol):
    def read(self, source: Path) -> dict[str, str]:
        """Read one group per subject (DR-0024)."""
        ...


class DifAnalyzer(Protocol):
    def analyze(
        self,
        data: ItemScoreSet,
        groups: Mapping[str, str],
        setup: DifSetup,
        confidence_level: float = 0.95,
    ) -> DifResult:
        """Mantel-Haenszel DIF for each 0/1 item."""
        ...


class DifReportWriter(Protocol):
    def write(self, result: DifResult, destination: Path) -> None:
        """Write a human-readable DIF report."""
        ...


class IrtAnalyzer(Protocol):
    def analyze(self, data: ItemScoreSet, setup: IrtSetup) -> IrtResult:
        """Fit Rasch and 2PL models to 0/1 items (DR-0025)."""
        ...


class IrtReportWriter(Protocol):
    def write(self, result: IrtResult, destination: Path) -> None:
        """Write a human-readable IRT report."""
        ...


class OutcomesReader(Protocol):
    def read(self, source: Path) -> CategoricalData:
        """Read one group and outcome per independent unit (DR-0028)."""
        ...


class CategoricalAnalyzer(Protocol):
    def analyze(self, data: CategoricalData, setup: CategoricalSetup) -> CategoricalResult:
        """Compare outcome distributions across independent groups (DR-0028)."""
        ...


class CategoricalReportWriter(Protocol):
    def write(self, result: CategoricalResult, destination: Path) -> None:
        """Write a human-readable categorical comparison report."""
        ...


class MeasurementsReader(Protocol):
    def read(self, source: Path, metric: str) -> MeasurementData:
        """Read one value of a metric per unit and group (DR-0029)."""
        ...


class PairedMetricReader(Protocol):
    def read(self, baseline: Path, candidate: Path, metric: PromptfooMetric) -> MeasurementData:
        """Read one metric per case from two runs of the same cases (DR-0029)."""
        ...


class LimitAnalyzer(Protocol):
    def check(
        self,
        limit: GateLimit,
        baseline: EvaluationRun,
        candidate: EvaluationRun,
        confidence: float,
    ) -> LimitCheck:
        """Compare a metric with its declared limit. Raises ValueError if it can't be checked."""
        ...


class MeanAnalyzer(Protocol):
    def analyze(self, data: MeasurementData, setup: MeanSetup) -> MeanResult:
        """Compare two groups' means with the test the declared design calls for."""
        ...


class MeanReportWriter(Protocol):
    def write(self, result: MeanResult, destination: Path) -> None:
        """Write a human-readable mean comparison report."""
        ...


class AnovaAnalyzer(Protocol):
    def analyze(self, data: MeasurementData, setup: AnovaSetup) -> AnovaResult:
        """Compare three or more independent groups' means (DR-0030)."""
        ...


class AnovaReportWriter(Protocol):
    def write(self, result: AnovaResult, destination: Path) -> None:
        """Write a human-readable multi-group mean comparison report."""
        ...


class ResultsTableReader(Protocol):
    def read(
        self, source: Path, factors: tuple[str, ...], outcome: OutcomeKind, metric: str
    ) -> ResultsTable:
        """Read a long-format results table with declared factors (DR-0034)."""
        ...


class PromptfooResultsTableReader(Protocol):
    def read(
        self,
        files: tuple[tuple[str | None, Path], ...],
        file_factor: str | None,
        factors: tuple[str, ...],
        outcome: OutcomeKind,
        metric: PromptfooMetric | None,
    ) -> ResultsTable:
        """Read Promptfoo exports as a results table; files may be levels of a factor."""
        ...


class RepeatedMeasuresAnalyzer(Protocol):
    def analyze(self, table: ResultsTable, setup: RepeatedSetup) -> RepeatedResult:
        """Compare the levels of a within-case factor on the same cases (DR-0035)."""
        ...


class RepeatedMeasuresReportWriter(Protocol):
    def write(self, result: RepeatedResult, destination: Path) -> None:
        """Write a human-readable repeated-measures report."""
        ...


class InteractionAnalyzer(Protocol):
    def analyze(self, table: ResultsTable, setup: RepeatedSetup) -> InteractionResult:
        """Analyse two crossed within-case factors and their interaction (DR-0036)."""
        ...


class InteractionReportWriter(Protocol):
    def write(self, result: InteractionResult, destination: Path) -> None:
        """Write a human-readable two-factor report."""
        ...


class InvarianceAnalyzer(Protocol):
    def analyze(
        self, data: ItemScoreSet, groups: Mapping[str, str], setup: DifSetup
    ) -> InvarianceResult:
        """Test measurement invariance of 0/1 items between two groups (DR-0026)."""
        ...


class InvarianceReportWriter(Protocol):
    def write(self, result: InvarianceResult, destination: Path) -> None:
        """Write a human-readable invariance report."""
        ...


class RepeatedRunsReader(Protocol):
    def read_run(self, source: Path, metric: str, scorer: str | None) -> RepeatedRuns:
        """Read repeated runs of each case from a run file (DR-0048)."""
        ...

    def read_csv(self, source: Path, scale: RunScale, metric: str) -> RepeatedRuns:
        """Read repeated runs from a CSV of case_id and value (DR-0048)."""
        ...


class RepeatabilityAnalyzer(Protocol):
    def analyze(self, runs: RepeatedRuns, setup: RepeatabilitySetup) -> RepeatabilityResult:
        """Measure run-to-run repeatability of one configuration (DR-0048)."""
        ...


class RepeatabilityReportWriter(Protocol):
    def write(self, result: RepeatabilityResult, destination: Path) -> None:
        """Write a human-readable repeatability report."""
        ...


class DriftSeriesStore(Protocol):
    def read(self, source: Path, metric: str | None) -> DriftSeries:
        """Read a series of scheduled runs' summaries, in time order (DR-0049)."""
        ...

    def read_recorded(self, source: Path) -> tuple[RecordedRun, ...]:
        """Read the rows recorded from runs, or none if there is no series yet (DR-0058)."""
        ...

    def write(self, destination: Path, runs: Sequence[RecordedRun]) -> None:
        """Replace the series with these rows, all or nothing."""
        ...


class DriftAnalyzer(Protocol):
    def analyze(self, series: DriftSeries, setup: DriftSetup) -> DriftResult:
        """Chart a series against its baseline and test it for a trend (DR-0049)."""
        ...


class DriftReportWriter(Protocol):
    def write(self, result: DriftResult | DriftPending, destination: Path) -> None:
        """Write a human-readable drift report."""
        ...


class ConsistencyAnalyzer(Protocol):
    def analyze(self, table: ResultsTable, setup: ConsistencySetup) -> ConsistencyResult:
        """Test whether an asset's effect is the same on every model (DR-0051)."""
        ...


class ConsistencyReportWriter(Protocol):
    def write(self, result: ConsistencyResult, destination: Path) -> None:
        """Write a human-readable consistency report."""
        ...


class HoldoutManifestStore(Protocol):
    def read(self, source: Path) -> HoldoutManifest:
        """Read a manifest; refuse a file that is not one, or whose split no longer matches
        its seal (DR-0052)."""
        ...

    def create(self, destination: Path, manifest: HoldoutManifest) -> None:
        """Write a new manifest; refuse if the file exists."""
        ...

    def save(self, destination: Path, manifest: HoldoutManifest) -> None:
        """Replace a manifest that `read` accepted with its updated log."""
        ...

    def lock(self, source: Path) -> AbstractContextManager[None]:
        """Hold the manifest for one use, from read to save; refuse if another use holds it."""
        ...


class HoldoutReportWriter(Protocol):
    def write(self, result: HoldoutResult, destination: Path) -> None:
        """Write a human-readable attempt or verdict report."""
        ...
