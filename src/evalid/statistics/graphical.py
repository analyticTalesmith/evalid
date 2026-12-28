"""Graphical multiple-testing procedures (Bretz, Maurer, Brannath and Posch 2009, "A graphical
approach to sequentially rejective multiple test procedures", Statistics in Medicine 28).

A graph gives each hypothesis an initial share (weight) of the family's error rate and says
where a rejected hypothesis's share goes. Testing each hypothesis at its current share and
passing shares on after each rejection controls the family-wise error rate under any
dependence, and the result does not depend on the order rejections are found (DR-0053).
"""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Graph:
    weights: tuple[Fraction, ...]
    """Each hypothesis's initial share of alpha; they sum to at most 1."""
    transitions: tuple[tuple[Fraction, ...], ...]
    """transitions[i][j]: the part of i's share passed to j when i is rejected; each row sums
    to at most 1, and the diagonal is 0."""


@dataclass(frozen=True, slots=True)
class GraphOutcome:
    rejected: tuple[bool, ...]
    levels: tuple[Fraction, ...]
    """Each hypothesis's share when it was rejected, or its final share if it was not. Which
    hypotheses are rejected does not depend on the order they are tried; the share at which a
    rejected one was found can."""


def holm_graph(count: int) -> Graph:
    """Holm's step-down procedure as a graph: equal shares, passed on equally."""
    share = Fraction(1, count)
    onward = Fraction(1, count - 1) if count > 1 else Fraction(0)
    return Graph(
        tuple(share for _ in range(count)),
        tuple(tuple(Fraction(0) if i == j else onward for j in range(count)) for i in range(count)),
    )


def noninferiority_then_improvement_graph(count: int) -> Graph:
    """For `count` candidates, hypotheses 0..count-1 are non-inferiority and count..2count-1
    improvement. Each candidate's non-inferiority starts with 1/count and passes its whole
    share to the same candidate's improvement, which passes its share equally to the other
    candidates' non-inferiority hypotheses."""
    size = 2 * count
    rows = [[Fraction(0)] * size for _ in range(size)]
    onward = Fraction(1, count - 1) if count > 1 else Fraction(0)
    for i in range(count):
        rows[i][count + i] = Fraction(1)
        for j in range(count):
            if j != i:
                rows[count + i][j] = onward
    weights = tuple([Fraction(1, count)] * count + [Fraction(0)] * count)
    return Graph(weights, tuple(tuple(row) for row in rows))


def graphical_procedure(
    graph: Graph,
    rejects: Callable[[int, Fraction], bool],
    order: Iterable[int] | None = None,
) -> GraphOutcome:
    """Run Bretz et al.'s Algorithm 1.

    `rejects(i, share)` says whether hypothesis i is rejected when tested at `share` of
    alpha; it must reject at a larger share whenever it rejects at a smaller one. Shares of 0
    are never tested. `order` is the order in which hypotheses are tried at each step (index
    order by default, so non-inferiority claims are tried before improvement claims and each
    is found at the smallest share the path allows).
    """
    weights = list(graph.weights)
    transitions = [list(row) for row in graph.transitions]
    count = len(weights)
    sequence: Sequence[int] = tuple(range(count)) if order is None else tuple(order)
    active = set(range(count))
    rejected = [False] * count
    levels = list(weights)
    while True:
        found = next(
            (j for j in sequence if j in active and weights[j] > 0 and rejects(j, weights[j])),
            None,
        )
        if found is None:
            break
        rejected[found] = True
        levels[found] = weights[found]
        _remove(found, active, weights, transitions)
    for j in active:
        levels[j] = weights[j]
    return GraphOutcome(tuple(rejected), tuple(levels))


def _remove(
    j: int, active: set[int], weights: list[Fraction], transitions: list[list[Fraction]]
) -> None:
    """Remove hypothesis j from the graph: pass on its share and reconnect its neighbours."""
    active.discard(j)
    for left in active:
        weights[left] += weights[j] * transitions[j][left]
    weights[j] = Fraction(0)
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
    transitions[:] = updated
