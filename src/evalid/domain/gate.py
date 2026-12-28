"""A consumer's declared gate settings, the gate's policy and its outcome (DR-0007, DR-0055)."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from evalid.domain.analysis import ComparisonResult, MarginDecision
from evalid.domain.baseline import BaselineRecord
from evalid.domain.critical_checks import CriticalCheckResult, critical_check_reason
from evalid.domain.evaluation import CaseResult, EvaluationRun, ResultStatus
from evalid.domain.gate_limits import (
    GateLimit,
    LimitCheck,
    exceeded_reasons,
    unsettled_reasons,
)
from evalid.domain.interpretation import confidence_text
from evalid.domain.suite_changes import SuiteChanges

BlockOn = Literal["regression", "not_shown_safe"]
BLOCK_ON: tuple[BlockOn, ...] = ("regression", "not_shown_safe")
GateStatus = Literal["passed", "warning", "blocked"]
GATE_RESULTS = {
    "passed": "passed",
    "warning": "passed with a warning",
    "blocked": "blocked",
}
"""How reports and comments word each status."""


@dataclass(frozen=True, slots=True)
class GateConfig:
    """Settings a consumer commits before results exist (DR-0007)."""

    name: str
    source: Path
    baseline: Path
    candidate: Path
    report: Path
    summary: Path
    margin: float
    repeated: bool = False
    confidence_level: float = 0.95
    bootstrap_iterations: int = 10_000
    seed: int = 0
    scorer: str | None = None
    """For an Inspect AI log with several scorers, the one to read (DR-0047)."""
    block_on: BlockOn = "regression"
    """Whether an inconclusive comparison warns (`regression`) or blocks (`not_shown_safe`)."""
    critical_tags: tuple[str, ...] = ()
    """Any candidate failure, error or missing run on a case with one of these tags blocks."""
    critical_checks: tuple[str, ...] = ()
    """Named checks that must pass on every case that runs them (DR-0059)."""
    candidate_repeats: int | None = None
    """Runs per case the candidate was meant to have, when fewer than the baseline's."""
    allow_case_changes: bool = False
    """Leave removed and edited cases out, with a warning, instead of refusing (DR-0056)."""
    limits: tuple[GateLimit, ...] = ()
    """How much worse latency, cost or score may be (DR-0057)."""
    baseline_is_link: bool = False
    """The baseline path is a symbolic link, which can be read but not accepted over."""


@dataclass(frozen=True, slots=True)
class CriticalCheck:
    """How the candidate did on the cases that must all pass."""

    tags: tuple[str, ...]
    case_count: int
    failed_case_ids: tuple[str, ...]
    errored_case_ids: tuple[str, ...]
    """Cases with an error and no failure."""
    missing_run_case_ids: tuple[str, ...]
    """Cases with a missing run, and no failure or error in the runs there are."""
    removed_case_ids: tuple[str, ...]
    """Cases the baseline has and the candidate doesn't."""
    edited_case_ids: tuple[str, ...]
    """Cases whose definition changed, and that didn't fail or have an error."""
    lost_check_case_ids: tuple[str, ...]
    """Cases otherwise clean, but whose candidate lacks what an edit check needs."""
    baseline_failed_or_errored: int
    """How many of those cases the baseline also failed or had an error on."""

    @property
    def clean(self) -> bool:
        return not (
            self.failed_case_ids
            or self.errored_case_ids
            or self.missing_run_case_ids
            or self.removed_case_ids
            or self.edited_case_ids
            or self.lost_check_case_ids
        )


@dataclass(frozen=True, slots=True)
class GateOutcome:
    config: GateConfig
    result: ComparisonResult
    status: GateStatus
    reasons: tuple[str, ...]
    """Why the gate blocked or warned. Never names a case, so it is safe for a CI summary."""
    critical: CriticalCheck | None = None
    missing_candidate_runs: int = 0
    """Repeats the candidate should have and doesn't (see `missing_runs`)."""
    changes: SuiteChanges = SuiteChanges()
    cached_candidate_runs: int = 0
    baseline_record: BaselineRecord | None = None
    """None for a baseline that wasn't accepted with `evalid baseline accept`."""
    limits: tuple[LimitCheck, ...] = ()
    critical_checks: tuple[CriticalCheckResult, ...] = ()
    candidate_models: tuple[str, ...] = ()
    """Empty when the run doesn't record them."""

    @property
    def passed(self) -> bool:
        """A warning passes: only `blocked` stops the change."""
        return self.status != "blocked"


@dataclass(frozen=True, slots=True)
class Recount:
    """The candidate with its new errors and missing runs counted as failures."""

    run: EvaluationRun
    new_errors: int
    missing_runs: int


def missing_runs(
    baseline: EvaluationRun, candidate: EvaluationRun, candidate_repeats: int | None
) -> Counter[str]:
    """How many runs each case lacks in the candidate, such as runs that crashed before they
    were saved. A case should have as many runs as in the baseline, or `candidate_repeats` if
    the config declares fewer."""
    expected = Counter(case.case_id for case in baseline.cases)
    if candidate_repeats is not None:
        for case_id, runs in expected.items():
            expected[case_id] = min(runs, candidate_repeats)
    return expected - Counter(case.case_id for case in candidate.cases)


def check_critical_cases(
    baseline: EvaluationRun,
    candidate: EvaluationRun,
    tags: tuple[str, ...],
    candidate_repeats: int | None = None,
    edited_case_ids: frozenset[str] = frozenset(),
    lost_check_case_ids: frozenset[str] = frozenset(),
) -> CriticalCheck:
    """Find the candidate's failures, errors and missing runs on critical cases. A tag in
    either run makes a case critical, so a candidate can't drop the tag to escape the check.
    Raises ValueError for a tag no case carries."""
    tags_by_case: dict[str, set[str]] = defaultdict(set)
    for case in (*baseline.cases, *candidate.cases):
        tags_by_case[case.case_id].update(case.tags)
    unused = [tag for tag in tags if not any(tag in found for found in tags_by_case.values())]
    if unused:
        raise ValueError(
            f"No case carries the critical tag {', '.join(map(repr, unused))}. Check the "
            "spelling in `critical_tags`, and that the runs record tags."
        )
    critical = {case_id for case_id, found in tags_by_case.items() if found & set(tags)}
    before, after = _statuses(baseline), _statuses(candidate)
    failed = tuple(sorted(c for c in critical if "fail" in after.get(c, ())))
    errored = tuple(
        sorted(c for c in critical if "error" in after.get(c, ()) and "fail" not in after[c])
    )
    gaps = missing_runs(baseline, candidate, candidate_repeats)
    missing = tuple(sorted(c for c in critical if gaps[c] and after.get(c) == {"pass"}))
    removed = tuple(sorted(c for c in critical if c not in after))
    reported = {*failed, *errored, *missing, *removed}
    edited = tuple(sorted((critical & edited_case_ids) - reported))
    lost = tuple(sorted((critical & lost_check_case_ids) - reported))
    not_clean = (*reported, *edited, *lost)
    shared = sum(bool(before.get(c, set()) - {"pass"}) for c in not_clean)
    return CriticalCheck(
        tags, len(critical), failed, errored, missing, removed, edited, lost, shared
    )


def _statuses(run: EvaluationRun) -> dict[str, set[ResultStatus]]:
    statuses: dict[str, set[ResultStatus]] = defaultdict(set)
    for case in run.cases:
        statuses[case.case_id].add(case.status)
    return dict(statuses)


def count_gaps_as_failures(
    baseline: EvaluationRun, candidate: EvaluationRun, candidate_repeats: int | None
) -> Recount:
    """Count the candidate's new errors and missing runs as failures: those beyond what the
    baseline's error rate on the same case accounts for."""
    gaps = missing_runs(baseline, candidate, candidate_repeats)
    allowance = _expected_errors(baseline, candidate, gaps)
    new_errors = 0
    cases: list[CaseResult] = []
    for case in candidate.cases:
        if case.status == "error" and case.case_id in allowance:
            if allowance[case.case_id]:
                allowance[case.case_id] -= 1
            else:
                new_errors += 1
                case = replace(case, status="fail")
        cases.append(case)
    new_gaps = 0
    for case_id, missing in gaps.items():
        new = max(0, missing - allowance[case_id]) if case_id in allowance else 0
        new_gaps += new
        cases.extend([CaseResult(case_id, "fail", None)] * new)
    return Recount(replace(candidate, cases=tuple(cases)), new_errors, new_gaps)


def _expected_errors(
    baseline: EvaluationRun, candidate: EvaluationRun, gaps: Counter[str]
) -> dict[str, int]:
    """For each case the baseline evaluated, how many of the candidate's runs could error at
    the baseline's rate, rounded up, always leaving one that should have been evaluated."""
    runs = Counter(case.case_id for case in baseline.cases)
    errors = Counter(case.case_id for case in baseline.cases if case.status == "error")
    after = Counter(case.case_id for case in candidate.cases) + gaps
    return {
        case_id: min(-(-errors[case_id] * after[case_id] // total), after[case_id] - 1)
        for case_id, total in runs.items()
        if errors[case_id] < total
    }


def decide_gate(
    config: GateConfig,
    result: ComparisonResult,
    critical: CriticalCheck | None,
    recount: Recount,
    recounted: ComparisonResult | None,
    missing_candidate_runs: int,
    changes: SuiteChanges,
    cached_candidate_runs: int,
    candidate_runs: int,
    baseline_record: BaselineRecord | None,
    limits: tuple[LimitCheck, ...],
    critical_checks: tuple[CriticalCheckResult, ...],
    model_changes: Sequence[str],
    candidate_models: tuple[str, ...],
) -> GateOutcome:
    """Apply the gate's policy (DR-0055, DR-0056, DR-0057, DR-0059). `recounted` is the
    comparison on `recount`, when the candidate has new errors or missing runs."""
    blocks: list[str] = []
    if critical is not None and not critical.clean:
        blocks.append(_critical_reason(critical))
    blocks.extend(critical_check_reason(check) for check in critical_checks if not check.clean)
    declines = _decline_reason(result.decision, config.margin)
    unsettled = [_unsettled_reason(result)] if _inconclusive(result) else []
    if recounted is not None:
        gaps = [
            _count(number, noun)
            for number, noun in (
                (recount.new_errors, "new error"),
                (recount.missing_runs, "missing run"),
            )
            if number
        ]
        counted = f"Counting the candidate's {' and '.join(gaps)} as failures: "
        declines = declines or _prefixed(
            counted, _decline_reason(recounted.decision, config.margin)
        )
        if _inconclusive(recounted):
            unsettled.append(counted + _unsettled_reason(recounted))
    if declines:
        blocks.append(declines)
    blocks.extend(exceeded_reasons(limits))
    unsettled.extend(unsettled_reasons(limits))
    not_shown = ("The change has not been shown safe.", *unsettled) if unsettled else ()
    if config.block_on == "not_shown_safe" and not declines:
        blocks.extend(not_shown)
    unverified = _unverified_reasons(changes)
    if config.block_on == "not_shown_safe":
        blocks.extend(unverified)
    notices = (
        *unverified,
        *_notices(changes, cached_candidate_runs, candidate_runs),
        *model_changes,
    )
    warnings = (*not_shown, *notices)
    status: GateStatus = "blocked" if blocks else "warning" if warnings else "passed"
    return GateOutcome(
        config,
        result,
        status,
        tuple(blocks) or warnings,
        critical,
        missing_candidate_runs,
        changes,
        cached_candidate_runs,
        baseline_record,
        limits,
        critical_checks,
        candidate_models,
    )


def check_suite_changes(changes: SuiteChanges, allowed: bool) -> None:
    """Refuse removed and edited cases unless the config allows them (DR-0056)."""
    if allowed or not (changes.removed or changes.edited):
        return
    raise ValueError(
        f"The suite changed since the baseline: {changes.removed} removed, {changes.edited} "
        "edited (same case ID, different inputs or checks). Dropping or loosening a failing "
        "case would raise the pass rate, so the gate doesn't compare them. If the run stopped "
        "early, run it again. Otherwise run the baseline again on the new suite, or set "
        "`allow_case_changes = true` to leave these cases out of the comparison."
    )


_LOST_CHECK = "couldn't be checked for edits"


def _unverified_reasons(changes: SuiteChanges) -> list[str]:
    """Baseline cases the comparison leaves out or can't vouch for. These block in strict
    mode, because they haven't been shown safe."""
    reasons: list[str] = []
    if changes.removed or changes.edited:
        reasons.append(
            "The comparison leaves out cases that changed since the baseline: "
            f"{changes.removed} removed, {changes.edited} edited."
        )
    if changes.lost_check:
        reasons.append(
            f"{_count(changes.lost_check, 'case')} {_LOST_CHECK}: the baseline records what "
            "each asked or expected, and the candidate doesn't in the same form."
        )
    return reasons


def _notices(changes: SuiteChanges, cached: int, runs: int) -> list[str]:
    """What else the comparison doesn't cover. These only warn."""
    notices: list[str] = []
    if changes.added_not_passing:
        notices.append(
            f"{changes.added_not_passing} of {_count(changes.added, 'added case')} failed or had "
            "an error. The baseline doesn't have them, so they aren't in the comparison."
        )
    if cached:
        notices.append(
            f"{cached} of {_count(runs, 'candidate response')} came from a cache, so they may "
            "be from an earlier model version. Rerun without the cache to be sure."
        )
    return notices


def model_changes(
    baseline: EvaluationRun | BaselineRecord, candidate: EvaluationRun
) -> tuple[str, ...]:
    """A notice if the two ran on different models, as far as both record them (DR-0059)."""
    before, after = baseline.models, candidate.models
    if before and after and set(before) != set(after):
        found = f"The baseline ran on {', '.join(before)} and the candidate on {', '.join(after)}."
    elif (
        baseline.models_sha256 is not None
        and candidate.models_sha256 is not None
        and baseline.models_sha256 != candidate.models_sha256
    ):
        found = "The model changed since the baseline; a name that isn't safe to show is left out."
    else:
        return ()
    return (f"{found} If you didn't mean to change the model, check the run.",)


def _inconclusive(result: ComparisonResult) -> bool:
    return result.decision.verdict == "inconclusive"


def _decline_reason(decision: MarginDecision, margin: float) -> str | None:
    """A regression, or, when no verdict was possible, an observed decline of the margin."""
    if decision.verdict == "regressed":
        level = confidence_text(decision.interval.confidence_level)
        return f"The comparison shows a regression: the {level} interval is entirely below zero."
    if decision.no_verdict and decision.interval.estimate <= -margin + 1e-12:
        return (
            "The runs can't support a verdict, and the observed pass rate fell by "
            f"{-decision.interval.estimate * 100:.1f} points, at least the margin."
        )
    return None


def _unsettled_reason(result: ComparisonResult) -> str:
    decision = result.decision
    if decision.no_verdict:
        return "The runs can't support a verdict; the report's decision says why."
    interval = decision.interval
    return (
        f"The {confidence_text(interval.confidence_level)} interval over the "
        f"{_count(result.paired_count, 'evaluated case')} can't rule out a decline of up to "
        f"{-interval.lower * 100:.1f} points."
    )


def _prefixed(prefix: str, text: str | None) -> str | None:
    return None if text is None else prefix + text


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _critical_reason(critical: CriticalCheck) -> str:
    failed, errored = len(critical.failed_case_ids), len(critical.errored_case_ids)
    parts = [f"{failed} of {critical.case_count} critical cases failed"] if failed else []
    if errored:
        parts.append(f"{errored} of {critical.case_count} critical cases had an error")
    if missing := len(critical.missing_run_case_ids):
        parts.append(f"{missing} of {critical.case_count} critical cases had a missing run")
    for case_ids, change in (
        (critical.removed_case_ids, "removed"),
        (critical.edited_case_ids, "edited"),
    ):
        if case_ids:
            verb = "was" if len(case_ids) == 1 else "were"
            parts.append(f"{len(case_ids)} of {critical.case_count} critical cases {verb} {change}")
    if lost := len(critical.lost_check_case_ids):
        parts.append(f"{lost} of {critical.case_count} critical cases {_LOST_CHECK}")
    shared = critical.baseline_failed_or_errored
    also = f" ({shared} also failed or had an error in the baseline)" if shared else ""
    return f"{' and '.join(parts)}{also}."
