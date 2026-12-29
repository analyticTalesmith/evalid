"""Composition root for the local evaluation application."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from evalid.application.agreement import AgreementService
    from evalid.application.anova import AnovaService
    from evalid.application.baseline import BaselineService
    from evalid.application.bias import BiasProbeService
    from evalid.application.calibration import CalibrationService
    from evalid.application.categorical import CategoricalService
    from evalid.application.compare_classifications import (
        ClassificationComparisonService,
    )
    from evalid.application.compare_runs import ComparisonService
    from evalid.application.consistency import ConsistencyService
    from evalid.application.corrected_rate import CorrectedRateService
    from evalid.application.counterfactual import CounterfactualService
    from evalid.application.dif import DifService
    from evalid.application.disparity import DisparityService
    from evalid.application.drift import DriftService
    from evalid.application.eval_kinds import KindCheckService
    from evalid.application.gate import GateService
    from evalid.application.generalizability import GeneralizabilityService
    from evalid.application.guidance import GuidanceService
    from evalid.application.holdout import HoldoutService
    from evalid.application.invariance import InvarianceService
    from evalid.application.irt import IrtService
    from evalid.application.item_analysis import ItemAnalysisService
    from evalid.application.judge import JudgeCalibrationService
    from evalid.application.means import MeanComparisonService
    from evalid.application.preference import PreferenceService
    from evalid.application.reliability import ReliabilityService
    from evalid.application.repeatability import RepeatabilityService
    from evalid.application.repeated_measures import RepeatedMeasuresService
    from evalid.application.review import ReviewService
    from evalid.application.roc import RocService
    from evalid.application.thresholds import ThresholdService
    from evalid.application.validity import ValidityService
    from evalid.domain.labelling import LabellingSetup


def create_comparison_service(scorer: str | None = None) -> ComparisonService:
    """Wire the run reader (Promptfoo, JSONL or Inspect AI; DR-0047) and report adapter.
    `scorer` picks the score to read from an Inspect log with several."""
    from evalid.adapters.markdown_report import MarkdownReportWriter
    from evalid.adapters.run_formats import AnyRunReader
    from evalid.application.compare_runs import ComparisonService
    from evalid.statistics.analyzer import StatisticalComparisonAnalyzer

    return ComparisonService(
        AnyRunReader(scorer),
        StatisticalComparisonAnalyzer(),
        MarkdownReportWriter(),
    )


def create_holdout_service(scorer: str | None = None) -> HoldoutService:
    """Wire the run reader, comparison analyzer, manifest file and report for a sealed holdout
    (US-71, DR-0052)."""
    from datetime import UTC, datetime

    from evalid.adapters.holdout_manifest_json import JsonHoldoutManifestStore, file_sha256
    from evalid.adapters.markdown_holdout_report import MarkdownHoldoutReportWriter
    from evalid.adapters.run_formats import AnyRunReader
    from evalid.application.holdout import HoldoutService
    from evalid.statistics.analyzer import StatisticalComparisonAnalyzer

    return HoldoutService(
        AnyRunReader(scorer),
        StatisticalComparisonAnalyzer(),
        MarkdownHoldoutReportWriter(),
        JsonHoldoutManifestStore(),
        file_sha256,
        lambda: datetime.now(UTC),
    )


def create_classification_comparison_service() -> ClassificationComparisonService:
    """Wire the replaceable classification reader, analyzer, and report adapter."""
    from evalid.adapters.markdown_classification_report import (
        MarkdownClassificationReportWriter,
    )
    from evalid.adapters.run_formats import AnyClassificationReader
    from evalid.application.compare_classifications import ClassificationComparisonService
    from evalid.statistics.classification import StatisticalClassificationAnalyzer

    return ClassificationComparisonService(
        AnyClassificationReader(),
        StatisticalClassificationAnalyzer(),
        MarkdownClassificationReportWriter(),
    )


def create_gate_service(scorer: str | None = None) -> GateService:
    """Wire the gate; GitHub Actions hooks are active only when Actions sets their files."""
    from evalid.adapters.baseline_store import JsonlBaselineStore
    from evalid.adapters.gate_outputs import (
        AtomicFileStore,
        GitHubActionsPublisher,
        JsonGateSummaryRenderer,
        MarkdownGateReportRenderer,
    )
    from evalid.application.gate import GateService
    from evalid.statistics.gate_limits import StatisticalLimitAnalyzer

    output_file = os.environ.get("GITHUB_OUTPUT")
    step_summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    return GateService(
        create_comparison_service(scorer),
        MarkdownGateReportRenderer(),
        JsonGateSummaryRenderer(),
        AtomicFileStore(),
        GitHubActionsPublisher(
            Path(output_file) if output_file else None,
            Path(step_summary_file) if step_summary_file else None,
            # Standard error, which the runner also reads, so `--json -` stays clean.
            sys.stderr if os.environ.get("GITHUB_ACTIONS") == "true" else None,
        ),
        JsonlBaselineStore(),
        StatisticalLimitAnalyzer(),
    )


def create_baseline_service(scorer: str | None = None) -> BaselineService:
    """Wire accepting a candidate as the gate's new baseline (DR-0056)."""
    from datetime import UTC, datetime

    from evalid.adapters.baseline_store import JsonlBaselineStore, checked_out_commit
    from evalid.adapters.run_formats import AnyRunReader
    from evalid.application.baseline import BaselineService

    return BaselineService(
        AnyRunReader(scorer),
        create_gate_service(scorer),
        JsonlBaselineStore(),
        checked_out_commit,
        lambda: datetime.now(UTC),
    )


def create_counterfactual_service() -> CounterfactualService:
    """Wire the counterfactual reader, analyzer and report adapter."""
    from evalid.adapters.markdown_fairness_report import MarkdownCounterfactualReportWriter
    from evalid.adapters.promptfoo_json import PromptfooCounterfactualReader
    from evalid.application.counterfactual import CounterfactualService
    from evalid.statistics.counterfactual import StatisticalCounterfactualAnalyzer

    return CounterfactualService(
        PromptfooCounterfactualReader(),
        StatisticalCounterfactualAnalyzer(),
        MarkdownCounterfactualReportWriter(),
    )


def create_disparity_service() -> DisparityService:
    """Wire the subgroup reader, disparity analyzer and report adapter."""
    from evalid.adapters.markdown_disparity_report import MarkdownDisparityReportWriter
    from evalid.adapters.promptfoo_json import PromptfooSubgroupReader
    from evalid.application.disparity import DisparityService
    from evalid.statistics.disparity import StatisticalDisparityAnalyzer

    return DisparityService(
        PromptfooSubgroupReader(),
        StatisticalDisparityAnalyzer(),
        MarkdownDisparityReportWriter(),
    )


def create_threshold_service() -> ThresholdService:
    """Wire the scored reader, threshold analyzer and report adapter."""
    from evalid.adapters.markdown_threshold_report import MarkdownThresholdReportWriter
    from evalid.adapters.promptfoo_json import PromptfooScoredReader
    from evalid.application.thresholds import ThresholdService
    from evalid.statistics.thresholds import StatisticalThresholdAnalyzer

    return ThresholdService(
        PromptfooScoredReader(),
        StatisticalThresholdAnalyzer(),
        MarkdownThresholdReportWriter(),
    )


def create_roc_service() -> RocService:
    """Wire the scored reader, ROC analyzer and report adapter."""
    from evalid.adapters.markdown_roc_report import MarkdownRocReportWriter
    from evalid.adapters.promptfoo_json import PromptfooScoredReader
    from evalid.application.roc import RocService
    from evalid.statistics.roc import StatisticalRocAnalyzer

    return RocService(PromptfooScoredReader(), StatisticalRocAnalyzer(), MarkdownRocReportWriter())


def create_kind_check_service() -> KindCheckService:
    """Wire the eval-kind declaration reader."""
    from evalid.adapters.promptfoo_json import PromptfooKindReader
    from evalid.application.eval_kinds import KindCheckService

    return KindCheckService(PromptfooKindReader())


def create_agreement_service() -> AgreementService:
    """Wire the ratings CSV reader, agreement analyzer and report adapter."""
    from evalid.adapters.markdown_agreement_report import MarkdownAgreementReportWriter
    from evalid.adapters.ratings_csv import CsvRatingsReader
    from evalid.application.agreement import AgreementService
    from evalid.statistics.agreement import StatisticalAgreementAnalyzer

    return AgreementService(
        CsvRatingsReader(), StatisticalAgreementAnalyzer(), MarkdownAgreementReportWriter()
    )


def create_review_service() -> ReviewService:
    """Wire the outputs and ratings readers and the review files (DR-0060)."""
    from evalid.adapters.labelling_csv import CsvCasesReader
    from evalid.adapters.ratings_csv import CsvRatingsReader
    from evalid.adapters.review_files import ReviewFiles
    from evalid.application.review import ReviewService

    return ReviewService(CsvCasesReader(), CsvRatingsReader(), ReviewFiles())


def create_judge_calibration_service() -> JudgeCalibrationService:
    """Wire the ratings reader, file fingerprinter, judge analyzer and report adapter."""
    from evalid.adapters.fingerprint import Sha256Fingerprinter
    from evalid.adapters.markdown_judge_report import MarkdownJudgeReportWriter
    from evalid.adapters.ratings_csv import CsvRatingsReader
    from evalid.application.judge import JudgeCalibrationService
    from evalid.statistics.judge import StatisticalJudgeAnalyzer

    return JudgeCalibrationService(
        CsvRatingsReader(),
        Sha256Fingerprinter(),
        StatisticalJudgeAnalyzer(),
        MarkdownJudgeReportWriter(),
    )


def create_corrected_rate_service() -> CorrectedRateService:
    """Wire the ratings reader, fingerprinter, corrected-rate analyzer and report adapter."""
    from evalid.adapters.fingerprint import Sha256Fingerprinter
    from evalid.adapters.markdown_corrected_rate_report import (
        MarkdownCorrectedRateReportWriter,
    )
    from evalid.adapters.ratings_csv import CsvRatingsReader
    from evalid.application.corrected_rate import CorrectedRateService
    from evalid.statistics.corrected_rate import StatisticalCorrectedRateAnalyzer

    return CorrectedRateService(
        CsvRatingsReader(),
        Sha256Fingerprinter(),
        StatisticalCorrectedRateAnalyzer(),
        MarkdownCorrectedRateReportWriter(),
    )


def create_reliability_service() -> ReliabilityService:
    """Wire the ratings reader, reliability analyzer and report adapter (DR-0018)."""
    from evalid.adapters.markdown_reliability_report import MarkdownReliabilityReportWriter
    from evalid.adapters.ratings_csv import CsvRatingsReader
    from evalid.application.reliability import ReliabilityService
    from evalid.statistics.reliability import StatisticalReliabilityAnalyzer

    return ReliabilityService(
        CsvRatingsReader(), StatisticalReliabilityAnalyzer(), MarkdownReliabilityReportWriter()
    )


def create_bias_probe_service() -> BiasProbeService:
    """Wire the ratings and case-facts readers, probe analyzer and report adapter (DR-0019)."""
    from evalid.adapters.case_facts_csv import CsvCaseFactsReader
    from evalid.adapters.markdown_bias_report import MarkdownBiasReportWriter
    from evalid.adapters.ratings_csv import CsvRatingsReader
    from evalid.application.bias import BiasProbeService
    from evalid.statistics.bias import StatisticalBiasProbeAnalyzer

    return BiasProbeService(
        CsvRatingsReader(),
        CsvCaseFactsReader(),
        StatisticalBiasProbeAnalyzer(),
        MarkdownBiasReportWriter(),
    )


def create_preference_service() -> PreferenceService:
    """Wire the comparisons reader, Bradley-Terry analyzer and report adapter (DR-0020)."""
    from evalid.adapters.comparisons_csv import CsvComparisonsReader
    from evalid.adapters.markdown_preference_report import MarkdownPreferenceReportWriter
    from evalid.application.preference import PreferenceService
    from evalid.statistics.preference import StatisticalPreferenceAnalyzer

    return PreferenceService(
        CsvComparisonsReader(), StatisticalPreferenceAnalyzer(), MarkdownPreferenceReportWriter()
    )


def create_generalizability_service() -> GeneralizabilityService:
    """Wire the scores reader, G-study analyzer and report adapter (DR-0021)."""
    from evalid.adapters.markdown_generalizability_report import (
        MarkdownGeneralizabilityReportWriter,
    )
    from evalid.adapters.scores_csv import CsvScoresReader
    from evalid.application.generalizability import GeneralizabilityService
    from evalid.statistics.generalizability import StatisticalGeneralizabilityAnalyzer

    return GeneralizabilityService(
        CsvScoresReader(),
        StatisticalGeneralizabilityAnalyzer(),
        MarkdownGeneralizabilityReportWriter(),
    )


def create_item_analysis_service() -> ItemAnalysisService:
    """Wire the item scores reader, item analyzer and report adapter (DR-0022)."""
    from evalid.adapters.item_scores_csv import CsvItemScoresReader
    from evalid.adapters.markdown_item_report import MarkdownItemReportWriter
    from evalid.application.item_analysis import ItemAnalysisService
    from evalid.statistics.item_analysis import StatisticalItemAnalyzer

    return ItemAnalysisService(
        CsvItemScoresReader(), StatisticalItemAnalyzer(), MarkdownItemReportWriter()
    )


def create_validity_service() -> ValidityService:
    """Wire the validity record reader and report adapter (DR-0023)."""
    from evalid.adapters.markdown_validity_report import MarkdownValidityReportWriter
    from evalid.adapters.validity_toml import TomlValidityRecordReader
    from evalid.application.validity import ValidityService

    return ValidityService(TomlValidityRecordReader(), MarkdownValidityReportWriter())


def create_dif_service() -> DifService:
    """Wire the item scores and groups readers, DIF analyzer and report adapter (DR-0024)."""
    from evalid.adapters.item_scores_csv import CsvItemScoresReader
    from evalid.adapters.markdown_dif_report import MarkdownDifReportWriter
    from evalid.adapters.subject_groups_csv import CsvSubjectGroupsReader
    from evalid.application.dif import DifService
    from evalid.statistics.dif import StatisticalDifAnalyzer

    return DifService(
        CsvItemScoresReader(),
        CsvSubjectGroupsReader(),
        StatisticalDifAnalyzer(),
        MarkdownDifReportWriter(),
    )


def create_irt_service() -> IrtService:
    """Wire the item scores reader, IRT analyzer and report adapter (DR-0025)."""
    from evalid.adapters.item_scores_csv import CsvItemScoresReader
    from evalid.adapters.markdown_irt_report import MarkdownIrtReportWriter
    from evalid.application.irt import IrtService
    from evalid.statistics.irt import StatisticalIrtAnalyzer

    return IrtService(CsvItemScoresReader(), StatisticalIrtAnalyzer(), MarkdownIrtReportWriter())


def create_invariance_service() -> InvarianceService:
    """Wire the item scores and groups readers, invariance analyzer and report (DR-0026)."""
    from evalid.adapters.item_scores_csv import CsvItemScoresReader
    from evalid.adapters.markdown_invariance_report import MarkdownInvarianceReportWriter
    from evalid.adapters.subject_groups_csv import CsvSubjectGroupsReader
    from evalid.application.invariance import InvarianceService
    from evalid.statistics.invariance import StatisticalInvarianceAnalyzer

    return InvarianceService(
        CsvItemScoresReader(),
        CsvSubjectGroupsReader(),
        StatisticalInvarianceAnalyzer(),
        MarkdownInvarianceReportWriter(),
    )


def create_calibration_service() -> CalibrationService:
    """Wire the scored reader, calibration analyzer and report adapter (DR-0027)."""
    from evalid.adapters.markdown_calibration_report import MarkdownCalibrationReportWriter
    from evalid.adapters.promptfoo_json import PromptfooScoredReader
    from evalid.application.calibration import CalibrationService
    from evalid.statistics.calibration import StatisticalCalibrationAnalyzer

    return CalibrationService(
        PromptfooScoredReader(),
        StatisticalCalibrationAnalyzer(),
        MarkdownCalibrationReportWriter(),
    )


def create_categorical_service() -> CategoricalService:
    """Wire the outcomes CSV reader, categorical analyzer and report adapter (DR-0028)."""
    from evalid.adapters.markdown_categorical_report import MarkdownCategoricalReportWriter
    from evalid.adapters.outcomes_csv import CsvOutcomesReader
    from evalid.application.categorical import CategoricalService
    from evalid.statistics.categorical import StatisticalCategoricalAnalyzer

    return CategoricalService(
        CsvOutcomesReader(), StatisticalCategoricalAnalyzer(), MarkdownCategoricalReportWriter()
    )


def create_mean_comparison_service(scorer: str | None = None) -> MeanComparisonService:
    """Wire the measurement readers, mean analyzer and report adapter (DR-0029)."""
    from evalid.adapters.markdown_means_report import MarkdownMeanReportWriter
    from evalid.adapters.measurements_csv import CsvMeasurementsReader
    from evalid.adapters.run_formats import AnyMetricReader
    from evalid.application.means import MeanComparisonService
    from evalid.statistics.means import StatisticalMeanAnalyzer

    return MeanComparisonService(
        CsvMeasurementsReader(),
        AnyMetricReader(scorer),
        StatisticalMeanAnalyzer(),
        MarkdownMeanReportWriter(),
    )


def create_guidance_service() -> GuidanceService:
    """The analysis catalogue and its matcher (DR-0031)."""
    from evalid.application.guidance import GuidanceService
    from evalid.domain.analysis_catalog import CATALOG, DIMENSIONS

    return GuidanceService(DIMENSIONS, CATALOG)


def create_repeated_measures_service() -> RepeatedMeasuresService:
    """Wire the results-table readers, repeated-measures analyzer and report (DR-0034/35)."""
    from evalid.adapters.markdown_interaction_report import MarkdownInteractionReportWriter
    from evalid.adapters.markdown_repeated_measures_report import (
        MarkdownRepeatedMeasuresReportWriter,
    )
    from evalid.adapters.promptfoo_json import PromptfooResultsReader
    from evalid.adapters.results_csv import CsvResultsReader
    from evalid.application.repeated_measures import RepeatedMeasuresService
    from evalid.statistics.interaction import StatisticalInteractionAnalyzer
    from evalid.statistics.repeated_measures import StatisticalRepeatedMeasuresAnalyzer

    return RepeatedMeasuresService(
        CsvResultsReader(),
        PromptfooResultsReader(),
        StatisticalRepeatedMeasuresAnalyzer(),
        StatisticalInteractionAnalyzer(),
        MarkdownRepeatedMeasuresReportWriter(),
        MarkdownInteractionReportWriter(),
    )


def create_anova_service() -> AnovaService:
    """Wire the measurements reader, ANOVA analyzer and report adapter (DR-0030)."""
    from evalid.adapters.markdown_anova_report import MarkdownAnovaReportWriter
    from evalid.adapters.measurements_csv import CsvMeasurementsReader
    from evalid.application.anova import AnovaService
    from evalid.statistics.anova import StatisticalAnovaAnalyzer

    return AnovaService(
        CsvMeasurementsReader(), StatisticalAnovaAnalyzer(), MarkdownAnovaReportWriter()
    )


def create_consistency_service() -> ConsistencyService:
    """Wire the results-table readers, consistency analyzer and report (DR-0051)."""
    from evalid.adapters.markdown_consistency_report import MarkdownConsistencyReportWriter
    from evalid.adapters.promptfoo_json import PromptfooResultsReader
    from evalid.adapters.results_csv import CsvResultsReader
    from evalid.application.consistency import ConsistencyService
    from evalid.statistics.consistency import StatisticalConsistencyAnalyzer

    return ConsistencyService(
        CsvResultsReader(),
        PromptfooResultsReader(),
        StatisticalConsistencyAnalyzer(),
        MarkdownConsistencyReportWriter(),
    )


def create_drift_service(scorer: str | None = None) -> DriftService:
    """Wire the series store, run reader, drift analyzer and report adapter (DR-0058)."""
    from evalid.adapters.drift_csv import CsvDriftSeriesStore
    from evalid.adapters.markdown_drift_report import MarkdownDriftReportWriter
    from evalid.adapters.run_formats import AnyRunReader
    from evalid.application.drift import DriftService
    from evalid.statistics.drift import StatisticalDriftAnalyzer

    return DriftService(
        CsvDriftSeriesStore(),
        AnyRunReader(scorer),
        StatisticalDriftAnalyzer(),
        MarkdownDriftReportWriter(),
    )


def create_repeatability_service() -> RepeatabilityService:
    """Wire the repeated-runs reader, repeatability analyzer and report adapter (DR-0048)."""
    from evalid.adapters.markdown_repeatability_report import MarkdownRepeatabilityReportWriter
    from evalid.adapters.repeated_runs import RepeatedRunsFileReader
    from evalid.application.repeatability import RepeatabilityService
    from evalid.statistics.repeatability import StatisticalRepeatabilityAnalyzer

    return RepeatabilityService(
        RepeatedRunsFileReader(),
        StatisticalRepeatabilityAnalyzer(),
        MarkdownRepeatabilityReportWriter(),
    )


if TYPE_CHECKING:
    from fastapi import FastAPI

LABELLING_WEB = Path(__file__).parent / "adapters" / "labelling_web"
LABELLING_EXTRA = (
    'The labelling tool needs the optional extra: `pip install "evalid[labelling]"`, '
    "or in a checkout of the repository `uv sync --extra labelling`."
)
LABELLING_PAGE_MISSING = (
    "The labelling page has not been built. In a checkout of the repository run "
    "`npm ci --prefix labelling-ui` and `npm run build --prefix labelling-ui`, then try again "
    "(DR-0039)."
)


def create_labelling_app(cases: Path, ratings: Path, setup: LabellingSetup, port: int) -> FastAPI:
    """Read and check the files, then wire the local labelling API and interface (DR-0017)."""
    from evalid.adapters.labelling_csv import CsvCasesReader, CsvRatingsStore
    from evalid.application.labelling import LabellingService

    service = LabellingService(
        CsvCasesReader().read(cases),
        CsvRatingsStore(ratings, dimension=setup.dimension),
        setup,
    )
    try:
        from evalid.adapters.labelling_api import create_labelling_app as create_app
    except ImportError as error:
        raise RuntimeError(LABELLING_EXTRA) from error
    if not (LABELLING_WEB / "index.html").is_file():
        raise RuntimeError(LABELLING_PAGE_MISSING)
    return create_app(service, static_dir=LABELLING_WEB, port=port)


def serve_labelling(app: FastAPI, port: int) -> None:
    """Serve on the loopback address only; never on a network interface."""
    try:
        import uvicorn
    except ImportError as error:
        raise RuntimeError(LABELLING_EXTRA) from error
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
