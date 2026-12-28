"""Graphical multiple-testing procedures (Bretz et al. 2009) for holdout verdicts on several
candidates (US-72, DR-0053)."""

import itertools
import random
from collections.abc import Callable
from fractions import Fraction
from typing import Any

import pytest

from evalid.statistics.graphical import (
    Graph,
    graphical_procedure,
    holm_graph,
    noninferiority_then_improvement_graph,
)
from oracles import holm_adjusted

ALPHA = 0.05


def _by_p(p_values: list[float], alpha: float = ALPHA) -> Callable[[int, Fraction], bool]:
    def rejects(index: int, weight: Fraction) -> bool:
        return p_values[index] <= float(weight) * alpha

    return rejects


@pytest.mark.parametrize("seed", range(40))
def test_the_holm_graph_rejects_what_holm_rejects(seed: int) -> None:
    draw = random.Random(seed)
    k = draw.randint(1, 7)
    p_values = [draw.choice([draw.random() * 0.06, draw.random()]) for _ in range(k)]
    outcome = graphical_procedure(holm_graph(k), _by_p(p_values))
    expected = [p <= ALPHA for p in holm_adjusted(p_values)]
    assert list(outcome.rejected) == expected


def _closed_test(graph: Graph, p_values: list[float]) -> list[bool]:
    """Reject H_i when every intersection containing i is rejected by its weighted Bonferroni
    test, with intersection weights from removing the other hypotheses from the graph."""
    count = len(graph.weights)
    rejected: list[bool] = []
    for i in range(count):
        ok = True
        for size in range(1, count + 1):
            for subset in itertools.combinations(range(count), size):
                if i not in subset:
                    continue
                weights = _intersection_weights(graph, set(subset))
                if not any(p_values[j] <= float(weights[j]) * ALPHA for j in subset):
                    ok = False
                    break
            if not ok:
                break
        rejected.append(ok)
    return rejected


def _intersection_weights(graph: Graph, keep: set[int]) -> list[Fraction]:
    weights = list(graph.weights)
    transitions = [list(row) for row in graph.transitions]
    active = set(range(len(weights)))
    for j in sorted(active - keep):
        active.discard(j)
        for left in active:
            weights[left] += weights[j] * transitions[j][left]
        updated = [row[:] for row in transitions]
        for left in active:
            for right in active:
                if left == right:
                    continue
                loop = transitions[left][j] * transitions[j][left]
                updated[left][right] = (
                    (transitions[left][right] + transitions[left][j] * transitions[j][right])
                    / (1 - loop)
                    if loop < 1
                    else Fraction(0)
                )
        transitions = updated
        weights[j] = Fraction(0)
    return weights


@pytest.mark.parametrize("seed", range(30))
def test_the_noninferiority_graph_matches_its_closed_test(seed: int) -> None:
    draw = random.Random(seed)
    k = draw.randint(1, 3)
    graph = noninferiority_then_improvement_graph(k)
    # A candidate's improvement p-value is at least its non-inferiority p-value.
    ni = [draw.choice([draw.random() * 0.05, draw.random()]) for _ in range(k)]
    sup = [min(1.0, p + draw.random() * 0.03) for p in ni]
    p_values = ni + sup
    outcome = graphical_procedure(graph, _by_p(p_values))
    assert list(outcome.rejected) == _closed_test(graph, p_values)


@pytest.mark.parametrize("seed", range(20))
def test_the_result_does_not_depend_on_which_rejection_is_found_first(seed: int) -> None:
    draw = random.Random(seed)
    k = draw.randint(2, 4)
    graph = noninferiority_then_improvement_graph(k)
    ni = [draw.random() * 0.04 for _ in range(k)]
    p_values = ni + [min(1.0, p + draw.random() * 0.02) for p in ni]
    forward = graphical_procedure(graph, _by_p(p_values))
    backward = graphical_procedure(graph, _by_p(p_values), order=range(2 * k - 1, -1, -1))
    assert forward.rejected == backward.rejected


def test_one_candidate_tests_each_claim_at_the_full_level() -> None:
    seen: list[tuple[int, Fraction]] = []

    def rejects(index: int, weight: Fraction) -> bool:
        seen.append((index, weight))
        return True

    outcome = graphical_procedure(noninferiority_then_improvement_graph(1), rejects)
    assert outcome.rejected == (True, True)
    assert outcome.levels == (Fraction(1), Fraction(1))
    assert graphical_procedure(holm_graph(1), rejects).levels == (Fraction(1),)


def test_improvement_is_only_tested_after_non_inferiority_passes() -> None:
    tested: set[int] = set()

    def rejects(index: int, weight: Fraction) -> bool:
        tested.add(index)
        return index == 1  # improvement would pass, non-inferiority does not

    outcome = graphical_procedure(noninferiority_then_improvement_graph(1), rejects)
    assert outcome.rejected == (False, False)
    assert tested == {0}


def test_unrejected_hypotheses_report_their_final_weight() -> None:
    # Holm over 3: the first passes at 1/3, then the others are tested at 1/2.
    p_values = [0.001, 0.04, 0.9]
    outcome = graphical_procedure(holm_graph(3), _by_p(p_values))
    assert outcome.rejected == (True, False, False)
    assert outcome.levels == (Fraction(1, 3), Fraction(1, 2), Fraction(1, 2))


def test_the_family_wise_error_rate_holds_under_the_null() -> None:
    """Monte Carlo: correlated one-sided tests (shared baseline), all nulls true at the
    boundary; the chance of any rejection stays at or under alpha."""
    from statistics import NormalDist

    normal = NormalDist()
    draw = random.Random(7)
    k, trials, any_rejection = 3, 20000, 0
    graph = noninferiority_then_improvement_graph(k)
    for _ in range(trials):
        shared = draw.gauss(0, 1)
        z = [(shared + draw.gauss(0, 1)) / 2**0.5 for _ in range(k)]
        ni = [1 - normal.cdf(value) for value in z]  # non-inferiority null at its boundary
        sup = [1 - normal.cdf(value - 1.0) for value in z]  # improvement: a stricter null
        outcome = graphical_procedure(graph, _by_p(ni + sup))
        any_rejection += any(outcome.rejected)
    # Standard error at 5% with 20,000 trials is about 0.0015.
    assert any_rejection / trials <= ALPHA + 0.004


# Review additions (DR-0053)


def _subsets(count: int) -> list[set[int]]:
    return [
        set(subset)
        for size in range(1, count + 1)
        for subset in itertools.combinations(range(count), size)
    ]


@pytest.mark.parametrize(
    "graph",
    [
        holm_graph(4),
        noninferiority_then_improvement_graph(2),
        noninferiority_then_improvement_graph(3),
    ],
)
def test_every_intersection_has_weights_summing_to_at_most_one(graph: Graph) -> None:
    for keep in _subsets(len(graph.weights)):
        assert sum(_intersection_weights(graph, keep)) <= 1


def test_intersection_weights_do_not_depend_on_removal_order() -> None:
    graph = noninferiority_then_improvement_graph(3)
    for keep in _subsets(6):
        removed = sorted(set(range(6)) - keep)
        forward = _intersection_weights(graph, keep)
        weights = list(graph.weights)
        transitions = [list(row) for row in graph.transitions]
        active = set(range(6))
        from evalid.statistics.graphical import _remove  # pyright: ignore[reportPrivateUsage]

        for j in reversed(removed):
            _remove(j, active, weights, transitions)
        assert weights == forward


def _null_family_error(
    draw: random.Random, k: int, shifts: list[float], margin_shift: float
) -> bool:
    """One family of correlated one-sided z-tests; `shifts` are each candidate's true effect
    in standard errors (0 = improvement null at its boundary). A false claim is an improvement
    claim for a candidate whose true effect is at most 0, or a non-inferiority claim for one at
    or below minus the margin."""
    from statistics import NormalDist

    normal = NormalDist()
    shared = draw.gauss(0, 1)
    z = [shift + (shared + draw.gauss(0, 1)) / 2**0.5 for shift in shifts]
    ni = [1 - normal.cdf(value + margin_shift) for value in z]
    sup = [1 - normal.cdf(value) for value in z]
    outcome = graphical_procedure(noninferiority_then_improvement_graph(k), _by_p(ni + sup))
    false_sup = any(outcome.rejected[k + i] and shifts[i] <= 0 for i in range(k))
    false_ni = any(outcome.rejected[i] and shifts[i] <= -margin_shift for i in range(k))
    return false_sup or false_ni


@pytest.mark.parametrize(
    "shifts",
    [
        [0.0, 0.0, 0.0],  # every candidate equals the baseline: only improvement is false
        [4.0, 0.0, 0.0],  # one strong candidate hands its share to two null ones
        [4.0, 4.0, 0.0],
        [-2.0, -2.0, -2.0],  # every candidate at the non-inferiority boundary
    ],
)
def test_the_family_wise_error_rate_holds_in_mixed_configurations(shifts: list[float]) -> None:
    draw = random.Random(11)
    trials = 20000
    errors = sum(_null_family_error(draw, 3, shifts, 2.0) for _ in range(trials))
    assert errors / trials <= ALPHA + 0.004


@pytest.mark.parametrize("seed", range(30))
def test_the_newcombe_interval_narrows_as_confidence_falls(seed: int) -> None:
    from evalid.statistics.decision import newcombe_paired_difference

    draw = random.Random(seed)
    n = draw.randint(5, 120)
    baseline = tuple(draw.random() < 0.5 for _ in range(n))
    candidate = tuple(draw.random() < 0.6 for _ in range(n))
    levels = [0.5, 0.8, 0.9, 0.95, 0.975, 0.99, 0.995, 0.999, 0.9999]
    intervals = [newcombe_paired_difference(baseline, candidate, level) for level in levels]
    for narrow, wide in itertools.pairwise(intervals):
        assert wide.lower <= narrow.lower + 1e-12
        assert wide.upper >= narrow.upper - 1e-12


def test_verdicts_on_real_intervals_keep_the_error_rate() -> None:
    """End to end: Evalid's Newcombe interval and decision rule under Holm, three candidates
    that equal the baseline, 60 cases; no improvement claim may be made more than 5% of the
    time."""
    from evalid.application.holdout import verdict_levels
    from evalid.statistics.decision import margin_verdict, newcombe_paired_difference

    draw = random.Random(5)
    trials, errors = 1500, 0
    for _ in range(trials):
        difficulty = [draw.random() for _ in range(60)]
        baseline = tuple(draw.random() < d for d in difficulty)
        candidates = [tuple(draw.random() < d for d in difficulty) for _ in range(3)]

        class _Compared:
            def __init__(self, verdict: str) -> None:
                self.decision = type("Decision", (), {"verdict": verdict})()

        def compare_at(
            index: int,
            level: float,
            baseline: tuple[bool, ...] = baseline,
            candidates: list[tuple[bool, ...]] = candidates,
        ) -> Any:
            interval = newcombe_paired_difference(baseline, candidates[index], level)
            return _Compared(margin_verdict(interval, None).verdict)

        levels = verdict_levels(3, ALPHA, False, compare_at)
        errors += any(
            compare_at(i, level).decision.verdict == "improved" for i, level in enumerate(levels)
        )
    # About 2.4% in practice (two-sided intervals for one-sided claims); without Holm, 6%.
    assert errors / trials <= ALPHA
