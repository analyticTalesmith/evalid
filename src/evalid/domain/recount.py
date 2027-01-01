"""Counting a candidate's new errors and missing runs as failures (DR-0055, DR-0062).

A comparison leaves errors out, so a change that makes cases crash would otherwise look fine.
"""

from collections import Counter
from dataclasses import dataclass, replace

from evalid.domain.evaluation import CaseResult, EvaluationRun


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


def count_gaps_as_failures(
    baseline: EvaluationRun, candidate: EvaluationRun, candidate_repeats: int | None
) -> Recount:
    """Count the candidate's new errors and missing runs as failures: those beyond what the
    baseline's error rate on the same case accounts for."""
    return _count_as_failures(
        baseline, candidate, missing_runs(baseline, candidate, candidate_repeats)
    )


def count_new_errors_as_failures(baseline: EvaluationRun, candidate: EvaluationRun) -> Recount:
    """The same for errors alone. `compare` can't be told how many repeats were planned, so it
    leaves missing runs to the gate (DR-0062)."""
    return _count_as_failures(baseline, candidate, Counter())


def _count_as_failures(
    baseline: EvaluationRun, candidate: EvaluationRun, gaps: Counter[str]
) -> Recount:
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
