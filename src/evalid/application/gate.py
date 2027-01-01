"""Run a consumer's gate: compare, then write the report, summary and CI outputs."""

from evalid.application.compare_runs import ComparisonService
from evalid.domain.analysis import ComparisonResult
from evalid.domain.critical_checks import find_critical_checks
from evalid.domain.evaluation import EvaluationRun
from evalid.domain.gate import (
    GateConfig,
    GateOutcome,
    check_critical_cases,
    check_suite_changes,
    decide_gate,
    model_changes,
)
from evalid.domain.ports import (
    BaselineStore,
    GateOutputStore,
    GatePublisher,
    GateReportRenderer,
    GateSummaryRenderer,
    LimitAnalyzer,
)
from evalid.domain.recount import count_gaps_as_failures, missing_runs
from evalid.domain.suite_changes import require_whole_run, shared_cases


class GateService:
    def __init__(
        self,
        comparison: ComparisonService,
        report_renderer: GateReportRenderer,
        summary_renderer: GateSummaryRenderer,
        store: GateOutputStore,
        publisher: GatePublisher,
        baselines: BaselineStore,
        limits: LimitAnalyzer,
    ) -> None:
        self._comparison = comparison
        self._report_renderer = report_renderer
        self._summary_renderer = summary_renderer
        self._store = store
        self._publisher = publisher
        self._baselines = baselines
        self._limits = limits

    def run(self, config: GateConfig) -> GateOutcome:
        """Leave either complete, current outputs or none: never a stale or partial set."""
        outputs = (config.report, config.summary)
        self._store.remove(outputs)
        outcome = self.decide(config)
        self._store.replace_all(
            (
                (config.report, self._report_renderer.render(outcome)),
                (config.summary, self._summary_renderer.render(outcome)),
            )
        )
        try:
            self._publisher.publish(outcome, self._report_renderer.render_brief(outcome))
        except Exception:
            self._store.remove(outputs)
            raise
        return outcome

    def decide(self, config: GateConfig) -> GateOutcome:
        """The gate's decision, without writing anything."""
        record = self._baselines.read_record(config.baseline)
        whole_baseline = self._comparison.read(config.baseline)
        whole_candidate = self._comparison.read(config.candidate)
        require_whole_run(whole_baseline, "baseline")
        require_whole_run(whole_candidate, "candidate")
        shared = shared_cases(whole_baseline, whole_candidate)
        baseline, candidate, changes = shared.baseline, shared.candidate, shared.changes
        check_suite_changes(changes, config.allow_case_changes)
        recount = count_gaps_as_failures(baseline, candidate, config.candidate_repeats)
        result = self._compare(config, baseline, candidate)
        critical = (
            check_critical_cases(
                whole_baseline,
                whole_candidate,
                config.critical_tags,
                config.candidate_repeats,
                shared.edited_case_ids,
                shared.lost_check_case_ids,
            )
            if config.critical_tags
            else None
        )
        checks = find_critical_checks(
            whole_baseline,
            whole_candidate,
            config.critical_checks,
            missing_runs(whole_baseline, whole_candidate, config.candidate_repeats),
        )
        recounted = (
            self._compare(config, baseline, recount.run)
            if recount.new_errors or recount.missing_runs
            else None
        )
        missing = missing_runs(baseline, candidate, config.candidate_repeats).total()
        limits = tuple(
            self._limits.check(limit, baseline, candidate, config.confidence_level)
            for limit in config.limits
        )
        return decide_gate(
            config,
            result,
            critical,
            recount,
            recounted,
            missing,
            changes,
            sum(case.cached for case in whole_candidate.cases),
            len(whole_candidate.cases),
            record,
            limits,
            checks,
            model_changes(record or whole_baseline, whole_candidate),
            whole_candidate.models,
        )

    def _compare(
        self, config: GateConfig, baseline: EvaluationRun, candidate: EvaluationRun
    ) -> ComparisonResult:
        return self._comparison.compare_runs(
            baseline,
            candidate,
            config.confidence_level,
            config.bootstrap_iterations,
            config.seed,
            config.margin,
            config.repeated,
        )
