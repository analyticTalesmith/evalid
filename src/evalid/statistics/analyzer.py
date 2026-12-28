"""Default analysis strategy built from pure statistical functions."""

from statistics import fmean

from evalid.domain.analysis import (
    ComparisonResult,
    DifferenceInterval,
    PairedBootstrapInterval,
    RepeatSummary,
    RunSummary,
)
from evalid.domain.evaluation import CaseResult, EvaluationRun
from evalid.statistics.bounds import failure_rate_upper_bound
from evalid.statistics.decision import (
    insufficient_evidence,
    margin_verdict,
    newcombe_paired_difference,
)
from evalid.statistics.drilldown import locate_changes
from evalid.statistics.paired import (
    exact_mcnemar,
    paired_bootstrap_interval,
    paired_t_interval,
)
from evalid.statistics.pass_rate import wilson_interval

CaseObservations = dict[str, tuple[CaseResult, ...]]

MINIMUM_REPEATED_CASES = 20
"""Fewest cases for a repeated-run verdict. Below this the paired t interval on per-case
pass rates is too sensitive to skew to support one (DR-0054)."""


class StatisticalComparisonAnalyzer:
    def compare(
        self,
        baseline: EvaluationRun,
        candidate: EvaluationRun,
        confidence_level: float,
        bootstrap_iterations: int,
        seed: int,
        margin: float | None = None,
        repeated: bool = False,
    ) -> ComparisonResult:
        if not 0 < confidence_level < 1:
            raise ValueError("Confidence level must be greater than zero and less than one.")
        if bootstrap_iterations < 1:
            raise ValueError("Bootstrap iterations must be positive.")
        baseline_cases = _group_by_case(baseline)
        candidate_cases = _group_by_case(candidate)
        if baseline_cases.keys() != candidate_cases.keys():
            missing_candidate = baseline_cases.keys() - candidate_cases.keys()
            missing_baseline = candidate_cases.keys() - baseline_cases.keys()
            raise ValueError(
                "Runs have different case IDs. "
                f"Missing from candidate: {len(missing_candidate)}; "
                f"missing from baseline: {len(missing_baseline)}."
            )
        has_repeats = any(
            len(observations) > 1
            for grouped in (baseline_cases, candidate_cases)
            for observations in grouped.values()
        )
        if has_repeats and not repeated:
            raise ValueError(
                "Some case IDs appear more than once in a run. If the suite ran each case "
                "several times (promptfoo --repeat), pass --repeated so uncertainty is "
                "estimated per case instead of treating repeats as independent."
            )
        if repeated and not has_repeats:
            raise ValueError(
                "--repeated was given, but no case ran more than once. Drop --repeated to "
                "use the single-run analysis."
            )
        if repeated:
            return self._compare_repeated(
                baseline,
                candidate,
                baseline_cases,
                candidate_cases,
                confidence_level,
                bootstrap_iterations,
                seed,
                margin,
            )
        return self._compare_single(
            baseline,
            candidate,
            baseline_cases,
            candidate_cases,
            confidence_level,
            bootstrap_iterations,
            seed,
            margin,
        )

    def _compare_single(
        self,
        baseline: EvaluationRun,
        candidate: EvaluationRun,
        baseline_cases: CaseObservations,
        candidate_cases: CaseObservations,
        confidence_level: float,
        bootstrap_iterations: int,
        seed: int,
        margin: float | None,
    ) -> ComparisonResult:
        complete_pairs = tuple(
            (baseline_cases[case_id][0], candidate_cases[case_id][0])
            for case_id in sorted(baseline_cases)
            if baseline_cases[case_id][0].status != "error"
            and candidate_cases[case_id][0].status != "error"
        )
        if not complete_pairs:
            raise ValueError("No aligned non-error case pairs are available for comparison.")
        if len(complete_pairs) < 2:
            raise ValueError(
                "At least two aligned non-error case pairs are required for comparison."
            )

        baseline_outcomes = tuple(old.status == "pass" for old, _ in complete_pairs)
        candidate_outcomes = tuple(new.status == "pass" for _, new in complete_pairs)
        pass_rate_interval = newcombe_paired_difference(
            baseline_outcomes, candidate_outcomes, confidence_level
        )
        score_pairs = tuple(
            (old.score, new.score)
            for old, new in complete_pairs
            if old.score is not None and new.score is not None
        )
        score_interval, score_reason = _score_interval(
            score_pairs, confidence_level, bootstrap_iterations, seed
        )

        return ComparisonResult(
            baseline=_summarize(baseline, confidence_level, per_observation_interval=True),
            candidate=_summarize(candidate, confidence_level, per_observation_interval=True),
            paired_count=len(complete_pairs),
            excluded_error_pairs=len(baseline_cases) - len(complete_pairs),
            mcnemar=exact_mcnemar(baseline_outcomes, candidate_outcomes),
            pass_rate_difference_interval=pass_rate_interval,
            decision=margin_verdict(pass_rate_interval, margin),
            candidate_failure_bound=failure_rate_upper_bound(
                sum(not outcome for outcome in candidate_outcomes),
                len(candidate_outcomes),
                confidence_level,
            ),
            score_interval=score_interval,
            score_unavailable_reason=score_reason,
            drilldown=locate_changes(
                tuple(
                    (
                        old.case_id,
                        old.tags,
                        float(old.status == "pass"),
                        float(new.status == "pass"),
                    )
                    for old, new in complete_pairs
                )
            ),
        )

    def _compare_repeated(
        self,
        baseline: EvaluationRun,
        candidate: EvaluationRun,
        baseline_cases: CaseObservations,
        candidate_cases: CaseObservations,
        confidence_level: float,
        bootstrap_iterations: int,
        seed: int,
        margin: float | None,
    ) -> ComparisonResult:
        included = tuple(
            case_id
            for case_id in sorted(baseline_cases)
            if _evaluated(baseline_cases[case_id]) and _evaluated(candidate_cases[case_id])
        )
        if len(included) < 2:
            raise ValueError(
                "At least two cases with non-error observations in both runs are required."
            )
        baseline_rates = tuple(_pass_rate(baseline_cases[case_id]) for case_id in included)
        candidate_rates = tuple(_pass_rate(candidate_cases[case_id]) for case_id in included)
        t_interval = paired_t_interval(baseline_rates, candidate_rates, confidence_level)
        pass_rate_interval = DifferenceInterval(
            estimate=t_interval.estimate,
            lower=max(-1.0, t_interval.lower),
            upper=min(1.0, t_interval.upper),
            confidence_level=confidence_level,
            method=t_interval.method,
        )
        if len(included) < MINIMUM_REPEATED_CASES:
            decision = insufficient_evidence(
                pass_rate_interval,
                margin,
                f"only {len(included)} cases; a repeated-run verdict needs at least "
                f"{MINIMUM_REPEATED_CASES} cases because the case-level interval is "
                "unreliable below that.",
            )
        elif _same_change(baseline_rates, candidate_rates):
            decision = insufficient_evidence(
                pass_rate_interval,
                margin,
                "every case changed by the same amount, so there is no variation to measure "
                "uncertainty from.",
            )
        else:
            decision = margin_verdict(pass_rate_interval, margin)
        score_pairs = tuple(
            (old, new)
            for case_id in included
            if (old := _mean_score(baseline_cases[case_id])) is not None
            and (new := _mean_score(candidate_cases[case_id])) is not None
        )
        score_interval, score_reason = _score_interval(
            score_pairs, confidence_level, bootstrap_iterations, seed
        )
        candidate_cases_with_failure = sum(
            any(observation.status == "fail" for observation in candidate_cases[case_id])
            for case_id in included
        )
        return ComparisonResult(
            baseline=_summarize(baseline, confidence_level, per_observation_interval=False),
            candidate=_summarize(candidate, confidence_level, per_observation_interval=False),
            paired_count=len(included),
            excluded_error_pairs=len(baseline_cases) - len(included),
            mcnemar=None,
            pass_rate_difference_interval=pass_rate_interval,
            decision=decision,
            candidate_failure_bound=failure_rate_upper_bound(
                candidate_cases_with_failure, len(included), confidence_level
            ),
            score_interval=score_interval,
            score_unavailable_reason=score_reason,
            repeats=RepeatSummary(
                case_count=len(included),
                excluded_cases=len(baseline_cases) - len(included),
                baseline_observations=_observation_count(baseline_cases, included),
                candidate_observations=_observation_count(candidate_cases, included),
                baseline_flaky_case_ids=_flaky_case_ids(baseline_cases, included),
                candidate_flaky_case_ids=_flaky_case_ids(candidate_cases, included),
                baseline_flaky_rate=_flaky_rate(baseline_cases, included),
                candidate_flaky_rate=_flaky_rate(candidate_cases, included),
            ),
            drilldown=locate_changes(
                tuple(
                    (case_id, baseline_cases[case_id][0].tags, old, new)
                    for case_id, old, new in zip(
                        included, baseline_rates, candidate_rates, strict=True
                    )
                )
            ),
        )


def _group_by_case(run: EvaluationRun) -> CaseObservations:
    grouped: dict[str, list[CaseResult]] = {}
    for case in run.cases:
        grouped.setdefault(case.case_id, []).append(case)
    return {case_id: tuple(observations) for case_id, observations in grouped.items()}


def _evaluated(observations: tuple[CaseResult, ...]) -> tuple[CaseResult, ...]:
    return tuple(observation for observation in observations if observation.status != "error")


def _pass_rate(observations: tuple[CaseResult, ...]) -> float:
    evaluated = _evaluated(observations)
    return sum(observation.status == "pass" for observation in evaluated) / len(evaluated)


def _mean_score(observations: tuple[CaseResult, ...]) -> float | None:
    scores = [
        observation.score
        for observation in _evaluated(observations)
        if observation.score is not None
    ]
    return fmean(scores) if scores else None


def _observation_count(grouped: CaseObservations, included: tuple[str, ...]) -> int:
    return sum(len(_evaluated(grouped[case_id])) for case_id in included)


def _flaky_case_ids(grouped: CaseObservations, included: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        case_id
        for case_id in included
        if len(_evaluated(grouped[case_id])) > 1 and 0 < _pass_rate(grouped[case_id]) < 1
    )


def _flaky_rate(grouped: CaseObservations, included: tuple[str, ...]) -> float | None:
    repeated_cases = [case_id for case_id in included if len(_evaluated(grouped[case_id])) > 1]
    if not repeated_cases:
        return None
    return len(_flaky_case_ids(grouped, included)) / len(repeated_cases)


def _score_interval(
    score_pairs: tuple[tuple[float, float], ...],
    confidence_level: float,
    bootstrap_iterations: int,
    seed: int,
) -> tuple[PairedBootstrapInterval | None, str | None]:
    if len(score_pairs) >= 2:
        return (
            paired_bootstrap_interval(
                tuple(old for old, _ in score_pairs),
                tuple(new for _, new in score_pairs),
                confidence_level,
                bootstrap_iterations,
                seed,
            ),
            None,
        )
    return None, (
        "A paired score interval needs at least two cases with numeric scores in both runs; "
        f"found {len(score_pairs)}."
    )


def _summarize(
    run: EvaluationRun, confidence_level: float, *, per_observation_interval: bool
) -> RunSummary:
    passes = sum(case.status == "pass" for case in run.cases)
    failures = sum(case.status == "fail" for case in run.cases)
    errors = sum(case.status == "error" for case in run.cases)
    evaluated = passes + failures
    interval = (
        wilson_interval(passes, evaluated, confidence_level)
        if evaluated and per_observation_interval
        else None
    )
    return RunSummary(
        label=run.label,
        case_count=len(run.cases),
        evaluated_count=evaluated,
        passes=passes,
        failures=failures,
        errors=errors,
        pass_rate=interval,
    )


def _same_change(baseline: tuple[float, ...], candidate: tuple[float, ...]) -> bool:
    """Whether every case changed by the same amount, allowing for rounding in pass rates
    such as thirds (1/3 to 2/3 and 2/3 to 1 differ in the last bit)."""
    differences = [new - old for old, new in zip(baseline, candidate, strict=True)]
    return max(differences) - min(differences) <= 1e-12
