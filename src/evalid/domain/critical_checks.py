"""Checks that must pass on every case that runs them (US-77, DR-0059)."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from evalid.domain.evaluation import CaseResult, EvaluationRun


@dataclass(frozen=True, slots=True)
class CriticalCheckResult:
    """How one named check did in the candidate. A case is counted once, however many runs."""

    name: str
    case_count: int
    """Candidate cases that run the check, or ran it in the baseline. Zero when every case that
    ran it was removed, which leaves the rule unchecked."""
    failed_case_ids: tuple[str, ...]
    not_run_case_ids: tuple[str, ...]
    """Cases without a failure where a run gave no result: an error, a missing run, or a
    runner that stopped at the case's first failing check."""
    removed_case_ids: tuple[str, ...]
    """Cases without a failure where the candidate no longer has the check."""
    baseline_failed: int
    """How many of the failed cases failed it in the baseline too."""

    @property
    def clean(self) -> bool:
        found = self.failed_case_ids or self.not_run_case_ids or self.removed_case_ids
        return self.case_count > 0 and not found


def find_critical_checks(
    baseline: EvaluationRun,
    candidate: EvaluationRun,
    names: Sequence[str],
    missing_runs: Mapping[str, int],
) -> tuple[CriticalCheckResult, ...]:
    """Each check's failures and gaps in the candidate, whether or not the case passed. Cases
    the candidate doesn't have are left to the rules for removed cases. Raises ValueError for
    a check that no case runs."""
    before, after = _by_case(baseline), _by_case(candidate)
    results: list[CriticalCheckResult] = []
    unknown: list[str] = []
    for name in names:
        in_baseline = {i for i, runs in before.items() if any(name in _names(r) for r in runs)}
        in_candidate = {i for i, runs in after.items() if any(name in _names(r) for r in runs)}
        if not in_baseline | in_candidate:
            unknown.append(name)
            continue
        cases = sorted((in_baseline | in_candidate) & after.keys())
        found = {case_id: _worst(name, after[case_id]) for case_id in cases}
        for case_id in cases:
            if found[case_id] == "passed" and missing_runs.get(case_id):
                found[case_id] = "not run"
        failed = tuple(i for i in cases if found[i] == "failed")
        results.append(
            CriticalCheckResult(
                name,
                len(cases),
                failed,
                tuple(i for i in cases if found[i] == "not run"),
                tuple(i for i in cases if found[i] == "removed"),
                sum(_worst(name, before.get(i, [])) == "failed" for i in failed),
            )
        )
    if unknown:
        raise ValueError(
            f"No case runs the critical check {', '.join(map(repr, unknown))}. Check the spelling "
            "in `critical_checks`, and that the runs record named checks. The name of a group of "
            "checks can't be used, nor a check of weight 0, which always passes."
        )
    return tuple(results)


def _worst(name: str, runs: list[CaseResult]) -> str:
    found: set[str] = set()
    for run in runs:
        checks = {check.name: check.passed for check in run.checks}
        if name in checks:
            passed = checks[name]
            found.add("not run" if passed is None else "passed" if passed else "failed")
        else:
            found.add("not run" if run.status == "error" else "removed")
    return next((state for state in ("failed", "removed", "not run") if state in found), "passed")


def _names(case: CaseResult) -> set[str]:
    return {check.name for check in case.checks}


def _by_case(run: EvaluationRun) -> dict[str, list[CaseResult]]:
    found: dict[str, list[CaseResult]] = defaultdict(list)
    for case in run.cases:
        found[case.case_id].append(case)
    return dict(found)


def critical_check_reason(check: CriticalCheckResult) -> str:
    """Why the check blocks, without naming a case."""
    if check.case_count == 0:
        return f"The critical check {check.name!r} no longer runs on any case."
    parts = [
        f"{verb} {len(case_ids)} of {check.case_count} cases"
        for case_ids, verb in (
            (check.failed_case_ids, "failed on"),
            (check.not_run_case_ids, "did not run on"),
            (check.removed_case_ids, "was removed from"),
        )
        if case_ids
    ]
    also = f" ({check.baseline_failed} also failed it in the baseline)"
    return (
        f"The critical check {check.name!r} {' and '.join(parts)}"
        f"{also if check.baseline_failed else ''}."
    )
