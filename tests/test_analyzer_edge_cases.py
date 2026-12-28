"""Edge cases for the comparison analyzer, found by mutation testing (DR-0041).

These build runs in memory and read the whole `ComparisonResult`, so a field that is
dropped, mis-wired or computed at the wrong confidence level shows up as a failure.
"""

from statistics import fmean

import pytest

from evalid.domain.evaluation import CaseResult, EvaluationRun, ResultStatus
from evalid.statistics.analyzer import MINIMUM_REPEATED_CASES, StatisticalComparisonAnalyzer
from evalid.statistics.paired import paired_bootstrap_interval, paired_t_interval
from oracles import (
    clopper_pearson_upper,
    exact_mcnemar_p_value,
    newcombe_method_10,
    wilson_bounds,
)

ANALYZER = StatisticalComparisonAnalyzer()
CONFIDENCE = 0.9
ITERATIONS = 200
SEED = 7

Observation = tuple[ResultStatus, float | None]
Row = tuple[str, ResultStatus, float | None, tuple[str, ...]]
Cases = dict[str, tuple[tuple[str, ...], list[Observation]]]


def _run(label: str, rows: list[Row]) -> EvaluationRun:
    return EvaluationRun(
        label,
        None,
        tuple(CaseResult(case_id, status, score, tags) for case_id, status, score, tags in rows),
    )


def _repeated_run(label: str, cases: Cases) -> EvaluationRun:
    return _run(
        label,
        [
            (case_id, status, score, tags)
            for case_id, (tags, observations) in cases.items()
            for status, score in observations
        ],
    )


# --- one observation per case ----------------------------------------------------------

# index: (baseline status, candidate status). Errors on either side drop the pair.
SINGLE_OUTCOMES: list[tuple[ResultStatus, ResultStatus]] = [
    ("pass", "pass"),  # 0
    ("pass", "fail"),  # 1
    ("fail", "pass"),  # 2
    ("pass", "pass"),  # 3
    ("fail", "fail"),  # 4
    ("pass", "pass"),  # 5  baseline score missing
    ("pass", "fail"),  # 6  candidate score missing
    ("fail", "pass"),  # 7
    ("pass", "pass"),  # 8
    ("fail", "pass"),  # 9
    ("pass", "pass"),  # 10
    ("pass", "pass"),  # 11
    ("error", "pass"),  # 12 baseline error
    ("pass", "error"),  # 13 candidate error
]


def _baseline_score(index: int) -> float | None:
    status = SINGLE_OUTCOMES[index][0]
    if status == "error" or index == 5:
        return None
    return round(0.9 - 0.01 * index, 2) if status == "pass" else 0.3


def _candidate_score(index: int) -> float | None:
    status = SINGLE_OUTCOMES[index][1]
    if status == "error" or index == 6:
        return None
    return round(0.95 - 0.01 * index, 2) if status == "pass" else 0.35


def _single_runs() -> tuple[EvaluationRun, EvaluationRun]:
    baseline_rows: list[Row] = []
    candidate_rows: list[Row] = []
    for index, (old, new) in enumerate(SINGLE_OUTCOMES):
        case_id = f"c{index:02d}"
        tags = ("a",) if index % 2 == 0 else ("b",)
        baseline_rows.append((case_id, old, _baseline_score(index), tags))
        candidate_rows.append((case_id, new, _candidate_score(index), tags))
    return _run("base", baseline_rows), _run("cand", candidate_rows)


def test_single_run_comparison_wires_every_part_at_the_requested_settings() -> None:
    baseline, candidate = _single_runs()

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED, margin=0.3)

    # Errors on either side drop out of the pairing (two cases).
    assert result.paired_count == 12
    assert result.excluded_error_pairs == 2
    # Cells of the 12 retained pairs: both 6, baseline only 2, candidate only 3, neither 1.
    assert result.mcnemar is not None
    assert result.mcnemar.baseline_pass_candidate_fail == 2
    assert result.mcnemar.baseline_fail_candidate_pass == 3
    assert result.mcnemar.p_value == pytest.approx(exact_mcnemar_p_value([[6, 2], [3, 1]]))
    assert result.mcnemar.pass_rate_difference == pytest.approx(1 / 12)
    # The pass-rate interval is Newcombe's, at the requested level.
    lower, upper = newcombe_method_10(6, 3, 2, 1, CONFIDENCE)
    interval = result.pass_rate_difference_interval
    assert interval.confidence_level == CONFIDENCE
    assert interval.estimate == pytest.approx(1 / 12)
    assert interval.lower == pytest.approx(lower, abs=1e-12)
    assert interval.upper == pytest.approx(upper, abs=1e-12)
    # The decision reads that interval against the declared margin.
    assert result.decision.margin == 0.3
    assert result.decision.interval == interval
    assert result.decision.verdict == "non_inferior"
    assert "90%" in result.decision.explanation
    # Three of the 12 candidate outcomes failed; the bound is one-sided at the same level.
    assert result.candidate_failure_bound.failures == 3
    assert result.candidate_failure_bound.trials == 12
    assert result.candidate_failure_bound.confidence_level == CONFIDENCE
    assert result.candidate_failure_bound.upper == pytest.approx(
        clopper_pearson_upper(3, 12, CONFIDENCE)
    )


def test_single_run_summaries_count_every_row_and_use_wilson_intervals_at_the_level() -> None:
    baseline, candidate = _single_runs()

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED)

    base, cand = result.baseline, result.candidate
    assert (base.label, base.case_count, base.passes, base.failures, base.errors) == (
        "base",
        14,
        9,
        4,
        1,
    )
    assert (cand.label, cand.case_count, cand.passes, cand.failures, cand.errors) == (
        "cand",
        14,
        10,
        3,
        1,
    )
    assert base.evaluated_count == 13
    assert cand.evaluated_count == 13
    for summary, passes in ((base, 9), (cand, 10)):
        assert summary.pass_rate is not None
        lower, upper = wilson_bounds(passes, 13, CONFIDENCE)
        assert summary.pass_rate.confidence_level == CONFIDENCE
        assert summary.pass_rate.estimate == pytest.approx(passes / 13)
        assert summary.pass_rate.lower == pytest.approx(lower, abs=1e-12)
        assert summary.pass_rate.upper == pytest.approx(upper, abs=1e-12)


def test_single_run_without_a_margin_cannot_call_a_small_difference_safe() -> None:
    baseline, candidate = _single_runs()

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED)

    assert result.decision.margin is None
    assert result.decision.verdict == "inconclusive"


def test_single_run_score_interval_pairs_only_cases_with_a_score_on_both_sides() -> None:
    baseline, candidate = _single_runs()
    scored = [
        index
        for index, (old, new) in enumerate(SINGLE_OUTCOMES)
        if "error" not in (old, new) and index not in (5, 6)
    ]
    old_scores = tuple(_baseline_score(i) or 0.0 for i in scored)
    new_scores = tuple(_candidate_score(i) or 0.0 for i in scored)
    expected = paired_bootstrap_interval(old_scores, new_scores, CONFIDENCE, ITERATIONS, SEED)

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED)

    assert result.score_unavailable_reason is None
    assert result.score_interval is not None
    assert result.score_interval.pair_count == 10
    assert result.score_interval.seed == SEED
    assert result.score_interval.iterations == ITERATIONS
    assert result.score_interval.confidence_level == CONFIDENCE
    assert result.score_interval.mean_difference == pytest.approx(
        fmean(new - old for old, new in zip(old_scores, new_scores, strict=True))
    )
    assert result.score_interval == expected


def test_single_run_without_scores_explains_why_there_is_no_score_interval() -> None:
    rows: list[Row] = [("a", "pass", None, ()), ("b", "fail", None, ()), ("c", "pass", None, ())]

    result = ANALYZER.compare(_run("x", rows), _run("y", rows), CONFIDENCE, ITERATIONS, SEED)

    assert result.score_interval is None
    assert result.score_unavailable_reason is not None
    assert "two cases" in result.score_unavailable_reason
    assert "found 0" in result.score_unavailable_reason


def test_single_run_drilldown_lists_the_cases_that_moved_by_tag() -> None:
    baseline, candidate = _single_runs()

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED)

    assert result.drilldown is not None
    assert [change.case_id for change in result.drilldown.regressed] == ["c01", "c06"]
    assert [change.case_id for change in result.drilldown.improved] == ["c02", "c07", "c09"]
    by_tag = {group.tag: group for group in result.drilldown.by_tag}
    assert (by_tag["a"].cases, by_tag["a"].regressions, by_tag["a"].improvements) == (6, 1, 1)
    assert (by_tag["b"].cases, by_tag["b"].regressions, by_tag["b"].improvements) == (6, 1, 2)


# --- argument checks and seeding -------------------------------------------------------


def _mismatched_runs() -> tuple[EvaluationRun, EvaluationRun]:
    return (
        _run("x", [("a", "pass", None, ()), ("b", "pass", None, ())]),
        _run("y", [("a", "pass", None, ()), ("z", "pass", None, ())]),
    )


@pytest.mark.parametrize("confidence_level", [0.0, 1.0, 1.5, -0.1])
def test_confidence_level_is_checked_before_the_runs_are_read(confidence_level: float) -> None:
    baseline, candidate = _mismatched_runs()

    with pytest.raises(ValueError, match="Confidence level"):
        ANALYZER.compare(baseline, candidate, confidence_level, ITERATIONS, SEED)


def test_iteration_count_is_checked_before_the_runs_are_read() -> None:
    baseline, candidate = _mismatched_runs()

    with pytest.raises(ValueError, match="iterations"):
        ANALYZER.compare(baseline, candidate, CONFIDENCE, 0, SEED)


def test_a_single_bootstrap_iteration_is_allowed() -> None:
    baseline, candidate = _single_runs()

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, 1, SEED)

    assert result.score_interval is not None
    assert result.score_interval.iterations == 1


def test_same_seed_reproduces_the_score_interval_and_another_seed_moves_it() -> None:
    baseline, candidate = _single_runs()

    first = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, 3)
    again = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, 3)
    other = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, 4)

    assert first.score_interval == again.score_interval
    assert first.score_interval is not None
    assert other.score_interval is not None
    assert first.score_interval.seed == 3
    assert (first.score_interval.lower, first.score_interval.upper) != (
        other.score_interval.lower,
        other.score_interval.upper,
    )


# --- repeated observations per case ----------------------------------------------------


BASELINE_PATTERNS: list[list[ResultStatus]] = [
    ["pass"] * 3,
    ["fail"] * 3,
    ["pass", "fail", "pass"],
]
CANDIDATE_PATTERNS: list[list[ResultStatus]] = [
    ["pass"] * 3,
    ["pass", "pass", "fail"],
    ["fail"] * 3,
    ["fail", "pass", "fail"],
]


def _repeated_data() -> tuple[Cases, Cases]:
    baseline: Cases = {}
    candidate: Cases = {}
    for i in range(18):
        tags = ("t0",) if i % 2 == 0 else ("t1",)
        base_pattern = BASELINE_PATTERNS[i % 3]
        cand_pattern = CANDIDATE_PATTERNS[i % 4]
        baseline[f"c{i:02d}"] = (tags, [(s, 0.8 if s == "pass" else 0.2) for s in base_pattern])
        candidate[f"c{i:02d}"] = (tags, [(s, 0.7 if s == "pass" else 0.1) for s in cand_pattern])
    # Two observations, flaky in the baseline only.
    baseline["c18"] = (("t0",), [("pass", 0.8), ("fail", 0.2)])
    candidate["c18"] = (("t0",), [("pass", 0.7), ("pass", 0.7)])
    # A single observation: not repeated.
    baseline["c19"] = (("t1",), [("pass", 0.8)])
    candidate["c19"] = (("t1",), [("fail", 0.1)])
    # The baseline has no scores at all, so this case drops out of the score pairs only.
    baseline["c20"] = (("t0",), [("pass", None)] * 3)
    candidate["c20"] = (("t0",), [("pass", 0.7)] * 3)
    # An error leaves two evaluated baseline observations; the candidate is flaky.
    baseline["c21"] = (("t1",), [("pass", 0.8), ("error", None), ("pass", 0.8)])
    candidate["c21"] = (("t1",), [("fail", 0.1), ("pass", 0.7), ("pass", 0.7)])
    # The candidate never produced a result: the case is excluded.
    baseline["c22"] = (("t0",), [("pass", 0.8)] * 3)
    candidate["c22"] = (("t0",), [("error", None)] * 3)
    return baseline, candidate


def _repeated_cases() -> tuple[EvaluationRun, EvaluationRun]:
    baseline, candidate = _repeated_data()
    return _repeated_run("base", baseline), _repeated_run("cand", candidate)


def _evaluated(observations: list[Observation]) -> list[Observation]:
    return [observation for observation in observations if observation[0] != "error"]


def _case_pass_rate(observations: list[Observation]) -> float:
    evaluated = _evaluated(observations)
    return sum(status == "pass" for status, _ in evaluated) / len(evaluated)


def _case_mean_score(observations: list[Observation]) -> float | None:
    scores = [score for _, score in _evaluated(observations) if score is not None]
    return fmean(scores) if scores else None


def _included(baseline: Cases, candidate: Cases) -> list[str]:
    return [
        case_id
        for case_id in sorted(baseline)
        if _evaluated(baseline[case_id][1]) and _evaluated(candidate[case_id][1])
    ]


def test_repeated_comparison_averages_cases_and_reports_every_unit() -> None:
    baseline, candidate = _repeated_cases()
    base_cases, cand_cases = _repeated_data()
    included = _included(base_cases, cand_cases)
    baseline_rates = tuple(_case_pass_rate(base_cases[c][1]) for c in included)
    candidate_rates = tuple(_case_pass_rate(cand_cases[c][1]) for c in included)
    expected = paired_t_interval(baseline_rates, candidate_rates, CONFIDENCE)

    result = ANALYZER.compare(
        baseline, candidate, CONFIDENCE, ITERATIONS, SEED, margin=0.9, repeated=True
    )

    assert result.paired_count == 22
    assert result.excluded_error_pairs == 1
    assert result.mcnemar is None
    interval = result.pass_rate_difference_interval
    assert interval.confidence_level == CONFIDENCE
    assert (interval.estimate, interval.lower, interval.upper) == (
        expected.estimate,
        max(-1.0, expected.lower),
        min(1.0, expected.upper),
    )
    assert "paired t interval" in interval.method
    assert "21 df" in interval.method
    # The declared margin reaches the verdict: with it the interval is non-inferior.
    assert result.decision.margin == 0.9
    assert result.decision.verdict == "non_inferior"
    assert not result.decision.explanation.startswith("No verdict")
    # Per-observation Wilson intervals would treat repeats as independent, so none is given.
    assert result.baseline.pass_rate is None
    assert result.candidate.pass_rate is None
    assert (result.baseline.case_count, result.baseline.errors) == (66, 1)
    assert (result.candidate.case_count, result.candidate.errors) == (66, 3)
    # Candidate failures are counted by case: 15 of 22 included cases had a failure.
    assert result.candidate_failure_bound.failures == 15
    assert result.candidate_failure_bound.trials == 22
    assert result.candidate_failure_bound.confidence_level == CONFIDENCE
    assert result.candidate_failure_bound.upper == pytest.approx(
        clopper_pearson_upper(15, 22, CONFIDENCE)
    )


def test_repeated_comparison_reports_observations_and_flakiness() -> None:
    baseline, candidate = _repeated_cases()

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED, repeated=True)

    repeats = result.repeats
    assert repeats is not None
    assert repeats.case_count == 22
    assert repeats.excluded_cases == 1
    # Errors do not count as observations; the excluded case does not count at all.
    assert repeats.baseline_observations == 18 * 3 + 2 + 1 + 3 + 2
    assert repeats.candidate_observations == 18 * 3 + 2 + 1 + 3 + 3
    assert repeats.baseline_flaky_case_ids == ("c02", "c05", "c08", "c11", "c14", "c17", "c18")
    assert repeats.candidate_flaky_case_ids == (
        "c01",
        "c03",
        "c05",
        "c07",
        "c09",
        "c11",
        "c13",
        "c15",
        "c17",
        "c21",
    )
    # The flaky share is taken over the cases that ran more than once (all but c19).
    assert repeats.baseline_flaky_rate == pytest.approx(7 / 21)
    assert repeats.candidate_flaky_rate == pytest.approx(10 / 21)


def test_repeated_comparison_scores_are_per_case_means_over_cases_scored_in_both_runs() -> None:
    baseline, candidate = _repeated_cases()
    base_cases, cand_cases = _repeated_data()
    pairs = [
        (old, new)
        for case_id in _included(base_cases, cand_cases)
        if (old := _case_mean_score(base_cases[case_id][1])) is not None
        and (new := _case_mean_score(cand_cases[case_id][1])) is not None
    ]
    expected = paired_bootstrap_interval(
        tuple(old for old, _ in pairs),
        tuple(new for _, new in pairs),
        CONFIDENCE,
        ITERATIONS,
        SEED,
    )

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED, repeated=True)

    assert result.score_unavailable_reason is None
    assert result.score_interval == expected
    assert result.score_interval is not None
    assert result.score_interval.pair_count == 21


def test_repeated_comparison_explains_a_missing_score_interval() -> None:
    cases: Cases = {f"c{i}": ((), [("pass", None), ("fail", None)]) for i in range(5)}
    run = _repeated_run("x", cases)

    result = ANALYZER.compare(run, run, CONFIDENCE, ITERATIONS, SEED, repeated=True)

    assert result.score_interval is None
    assert result.score_unavailable_reason is not None
    assert "found 0" in result.score_unavailable_reason


def test_repeated_drilldown_moves_are_per_case_pass_rates_with_tags() -> None:
    baseline, candidate = _repeated_cases()

    result = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED, repeated=True)

    assert result.drilldown is not None
    changes = result.drilldown.regressed + result.drilldown.improved
    by_id = {change.case_id: change for change in changes}
    assert by_id["c19"].baseline_rate == 1.0
    assert by_id["c19"].candidate_rate == 0.0
    assert by_id["c19"].tags == ("t1",)
    assert by_id["c18"].baseline_rate == 0.5
    assert by_id["c18"].candidate_rate == 1.0
    assert "c22" not in by_id


def _two_run_cases(count: int, *, constant: bool) -> tuple[EvaluationRun, EvaluationRun]:
    baseline: Cases = {}
    candidate: Cases = {}
    for i in range(count):
        # Constant: every case moves from all-fail to all-pass. Otherwise half of them do.
        baseline[f"c{i:02d}"] = ((), [("fail", None)] * 2)
        passes = constant or i % 2 == 0
        candidate[f"c{i:02d}"] = ((), [("pass" if passes else "fail", None)] * 2)
    return _repeated_run("base", baseline), _repeated_run("cand", candidate)


@pytest.mark.parametrize(
    ("count", "decided"), [(MINIMUM_REPEATED_CASES - 1, False), (MINIMUM_REPEATED_CASES, True)]
)
def test_repeated_verdict_needs_exactly_the_minimum_number_of_cases(
    count: int, decided: bool
) -> None:
    baseline, candidate = _two_run_cases(count, constant=False)

    result = ANALYZER.compare(
        baseline, candidate, CONFIDENCE, ITERATIONS, SEED, margin=0.2, repeated=True
    )

    assert result.paired_count == count
    assert result.decision.explanation.startswith("No verdict") is not decided
    assert result.decision.margin == 0.2
    assert result.decision.interval == result.pass_rate_difference_interval
    if not decided:
        assert result.decision.verdict == "inconclusive"
        assert f"only {count} cases" in result.decision.explanation


def test_repeated_verdict_is_withheld_when_every_case_changed_by_the_same_amount() -> None:
    baseline, candidate = _two_run_cases(MINIMUM_REPEATED_CASES, constant=True)

    result = ANALYZER.compare(
        baseline, candidate, CONFIDENCE, ITERATIONS, SEED, margin=0.2, repeated=True
    )

    interval = result.pass_rate_difference_interval
    assert interval.lower == interval.upper == 1.0
    assert result.decision.verdict == "inconclusive"
    assert result.decision.margin == 0.2
    assert "no variation" in result.decision.explanation
    assert result.decision.explanation.startswith("No verdict")


def test_repeated_comparison_without_a_margin_stays_inconclusive_where_one_would_decide() -> None:
    baseline, candidate = _repeated_cases()

    declared = ANALYZER.compare(
        baseline, candidate, CONFIDENCE, ITERATIONS, SEED, margin=0.9, repeated=True
    )
    undeclared = ANALYZER.compare(baseline, candidate, CONFIDENCE, ITERATIONS, SEED, repeated=True)

    assert declared.decision.verdict == "non_inferior"
    assert undeclared.decision.margin is None
    assert undeclared.decision.verdict == "inconclusive"


def test_repeated_comparison_ignores_a_case_with_no_evaluated_observation_on_either_side() -> None:
    baseline, candidate = _repeated_cases()
    extra_baseline = EvaluationRun(
        "base",
        None,
        (*baseline.cases, *_repeated_run("x", {"c23": ((), [("error", None)] * 2)}).cases),
    )
    extra_candidate = EvaluationRun(
        "cand",
        None,
        (*candidate.cases, *_repeated_run("x", {"c23": ((), [("pass", None)] * 2)}).cases),
    )

    result = ANALYZER.compare(
        extra_baseline, extra_candidate, CONFIDENCE, ITERATIONS, SEED, repeated=True
    )

    assert result.paired_count == 22
    assert result.excluded_error_pairs == 2
