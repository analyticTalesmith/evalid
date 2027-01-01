"""How a suite changed between the baseline run and the candidate run (US-74, DR-0056)."""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import dataclass, replace

from evalid.domain.evaluation import CaseResult, EvaluationRun


@dataclass(frozen=True, slots=True)
class SuiteChanges:
    """Counts of cases, not runs."""

    added: int = 0
    added_not_passing: int = 0
    """Added cases with any failure or error."""
    removed: int = 0
    edited: int = 0
    """Cases with the same ID and a different definition."""
    not_checked: int = 0
    """Shared cases where an edit could go unnoticed: the baseline has no definition, or has a
    part of one that the candidate lacks."""
    lost_check: int = 0
    """Those of `not_checked` where the candidate lacks what the baseline has."""
    reads_files: int = 0
    """Shared cases that name files, whose contents aren't checked."""


@dataclass(frozen=True, slots=True)
class SharedCases:
    baseline: EvaluationRun
    candidate: EvaluationRun
    changes: SuiteChanges
    edited_case_ids: frozenset[str]
    lost_check_case_ids: frozenset[str]


def shared_cases(baseline: EvaluationRun, candidate: EvaluationRun) -> SharedCases:
    """Both runs cut down to the cases that can be compared: in both, with an unchanged
    definition. Raises ValueError if there are none."""
    before, after = _by_case(baseline), _by_case(candidate)
    edited, unchecked, lost = _definition_changes(before, after)
    kept = (before.keys() & after.keys()) - edited
    added = after.keys() - before.keys()
    changes = SuiteChanges(
        added=len(added),
        added_not_passing=sum(any(c.status != "pass" for c in after[i]) for i in added),
        removed=len(before.keys() - after.keys()),
        edited=len(edited),
        not_checked=len(unchecked),
        lost_check=len(lost),
        reads_files=sum(_reads_files(before[i]) or _reads_files(after[i]) for i in kept),
    )
    if not kept:
        raise ValueError(
            "The baseline and the candidate have no case in common with the same definition "
            f"({changes.added} added, {changes.removed} removed, {changes.edited} edited). "
            "Run the baseline again on the new suite."
        )
    return SharedCases(
        _only(baseline, kept),
        _only(candidate, kept),
        changes,
        frozenset(edited),
        frozenset(lost),
    )


def require_unedited(baseline: EvaluationRun, candidate: EvaluationRun) -> int:
    """Refuse two runs of the same cases if any case's definition differs, as far as both
    record it (DR-0062). Returns how many cases couldn't be checked because the candidate
    lacks what the baseline records."""
    edited, _, lost = _definition_changes(_by_case(baseline), _by_case(candidate))
    if edited:
        total = len({case.case_id for case in baseline.cases})
        raise ValueError(
            f"{len(edited)} of {total} cases {'was' if len(edited) == 1 else 'were'} edited: "
            "the same case ID, with different inputs or checks. Comparing them would mix the "
            "change under test with a change of suite. Run the baseline again on the new suite. "
            "If the prompt or setting you are testing is in the test's `vars`, move it to the "
            "prompt or the provider."
        )
    return len(lost)


def require_whole_run(run: EvaluationRun, role: str) -> None:
    """Refuse a run that its runner cut short: the cases it never reached would look removed,
    or not be noticed at all (DR-0056)."""
    if run.stopped_at_http_status is not None:
        raise ValueError(
            f"The {role} run stopped early at HTTP {run.stopped_at_http_status}, so it doesn't "
            "have every case. Check the provider's key and model name, and run the suite again."
        )


def _definition_changes(
    before: dict[str, list[CaseResult]], after: dict[str, list[CaseResult]]
) -> tuple[set[str], set[str], set[str]]:
    """Shared cases that were edited; that couldn't be checked; and, of those, the ones whose
    candidate lacks what the baseline records."""
    edited: set[str] = set()
    unchecked: set[str] = set()
    lost: set[str] = set()
    for case_id in before.keys() & after.keys():
        old, new = _parts(before[case_id]), _parts(after[case_id])
        if any(old[name] != new[name] for name in old.keys() & new.keys()):
            edited.add(case_id)
        elif not old or old.keys() - new.keys():
            unchecked.add(case_id)
            if old:
                lost.add(case_id)
    return edited, unchecked, lost


def _by_case(run: EvaluationRun) -> dict[str, list[CaseResult]]:
    found: dict[str, list[CaseResult]] = defaultdict(list)
    for case in run.cases:
        found[case.case_id].append(case)
    return dict(found)


def _parts(runs: list[CaseResult]) -> dict[str, set[str]]:
    """The hashes of each part that every run of the case records."""
    recorded = [dict(run.definition.parts) if run.definition else {} for run in runs]
    names = set[str](recorded[0]).intersection(*recorded[1:])
    return {name: {parts[name] for parts in recorded} for name in names}


def _reads_files(runs: list[CaseResult]) -> bool:
    return any(run.definition is not None and run.definition.reads_files for run in runs)


def _only(run: EvaluationRun, case_ids: Collection[str]) -> EvaluationRun:
    return replace(run, cases=tuple(case for case in run.cases if case.case_id in case_ids))
