"""Bradley-Terry pairwise preference (rung 5a, DR-0020).

Maximum likelihood by Newton-Raphson with the reference strength fixed at 0; ties count as
half a win for each side. Standard errors from the inverse Fisher information.
"""

from collections import Counter
from math import exp, log, sqrt
from statistics import NormalDist

from evalid.domain.preference import (
    TIE,
    ComparisonSet,
    PairComparison,
    PreferenceResult,
    SystemStrength,
)
from evalid.statistics.distributions import chi2_survival, normal_cdf
from evalid.statistics.multiplicity import holm_adjusted

FEW = 30
MIN_EXPECTED = 5.0
LISTED = 10
Pair = tuple[str, str]


def analyze_preference(
    data: ComparisonSet, reference: str, confidence_level: float = 0.95
) -> PreferenceResult:
    if not 0 < confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")
    wins: dict[Pair, float] = {}
    records: dict[Pair, list[int]] = {}  # sorted pair -> [first wins, second wins, ties]
    appearances: Counter[str] = Counter()
    for row in data.comparisons:
        appearances.update((row.system_a, row.system_b))
        key = tuple(sorted((row.system_a, row.system_b)))
        record = records.setdefault((key[0], key[1]), [0, 0, 0])
        if row.winner == TIE:
            record[2] += 1
            for a, b in ((row.system_a, row.system_b), (row.system_b, row.system_a)):
                wins[a, b] = wins.get((a, b), 0.0) + 0.5
        else:
            loser = row.system_b if row.winner == row.system_a else row.system_a
            record[0 if row.winner == key[0] else 1] += 1
            wins[row.winner, loser] = wins.get((row.winner, loser), 0.0) + 1
    systems = sorted(appearances)
    if len(systems) < 2:
        raise ValueError("Pairwise preference needs at least 2 systems.")
    if reference not in appearances:
        raise ValueError(
            f"Reference {reference!r} has no comparisons; systems: "
            + ", ".join(repr(name) for name in systems)
            + "."
        )
    _check_connected(systems, records)
    _check_finite(systems, wins)

    free = [name for name in systems if name != reference]
    theta, covariance = _fit(systems, free, wins)
    z = NormalDist().inv_cdf(1 - (1 - confidence_level) / 2)

    def variance(first: str, second: str) -> float:
        def cov(a: str, b: str) -> float:
            if reference in (a, b):
                return 0.0
            return covariance[free.index(a)][free.index(b)]

        return cov(first, first) + cov(second, second) - 2 * cov(first, second)

    strengths = sorted(
        (
            SystemStrength(
                system=name,
                comparisons=appearances[name],
                strength=theta[name],
                standard_error=sqrt(variance(name, reference)),
                lower=theta[name] - z * sqrt(variance(name, reference)),
                upper=theta[name] + z * sqrt(variance(name, reference)),
                expected_share=_logistic(theta[name]),
            )
            for name in systems
        ),
        key=lambda s: (-s.strength, s.system),
    )
    order = [s.system for s in strengths]
    raw_pairs: list[tuple[str, str, list[int], float, float, float]] = []
    for i, first in enumerate(order):
        for second in order[i + 1 :]:
            key = tuple(sorted((first, second)))
            record = records.get((key[0], key[1]), [0, 0, 0])
            if key[0] != first:
                record = [record[1], record[0], record[2]]
            difference = theta[first] - theta[second]
            error = sqrt(variance(first, second))
            p_value = 2 * normal_cdf(-abs(difference) / error)
            raw_pairs.append((first, second, record, difference, error, p_value))
    adjusted = holm_adjusted(tuple(item[5] for item in raw_pairs))
    pairs = tuple(
        PairComparison(
            first,
            second,
            record[0],
            record[1],
            record[2],
            difference,
            error,
            difference - z * error,
            difference + z * error,
            p_value,
            adjusted_p,
        )
        for (first, second, record, difference, error, p_value), adjusted_p in zip(
            raw_pairs, adjusted, strict=True
        )
    )
    alpha = 1 - confidence_level
    beaten = {
        (pair.second if pair.difference > 0 else pair.first)
        for pair in pairs
        if pair.adjusted_p_value < alpha
    }
    unbeaten = tuple(name for name in order if name not in beaten)
    best = None
    if len(unbeaten) == 1:
        top = unbeaten[0]
        if all(pair.adjusted_p_value < alpha for pair in pairs if top in (pair.first, pair.second)):
            best = top
    deviance, observed_pairs, smallest_expected = _deviance(wins, theta)
    deviance_df = observed_pairs - (len(systems) - 1)
    untestable = None
    if deviance_df <= 0:
        untestable = (
            "every compared pair is needed to fix the strengths, so no degrees of freedom are "
            "left to check the fit"
        )
    elif smallest_expected < MIN_EXPECTED:
        untestable = (
            f"some compared pair has an expected count below {MIN_EXPECTED:g} (smallest "
            f"{smallest_expected:.2f}), where the χ² approximation is unreliable"
        )
    return PreferenceResult(
        label=data.label,
        reference=reference,
        confidence_level=confidence_level,
        comparisons=len(data.comparisons),
        ties=sum(record[2] for record in records.values()),
        raters=tuple(sorted(Counter(row.rater for row in data.comparisons if row.rater).items())),
        systems=tuple(strengths),
        pairs=pairs,
        deviance=deviance,
        deviance_df=deviance_df,
        fit_p_value=None if untestable else chi2_survival(deviance, deviance_df),
        fit_untestable_reason=untestable,
        best=best,
        unbeaten=unbeaten,
        warnings=_warnings(data, systems, records),
    )


def _logistic(value: float) -> float:
    return 1 / (1 + exp(-value))


def _fit(
    systems: list[str], free: list[str], wins: dict[Pair, float]
) -> tuple[dict[str, float], list[list[float]]]:
    theta = dict.fromkeys(systems, 0.0)
    pairs = [
        (a, b)
        for i, a in enumerate(systems)
        for b in systems[i + 1 :]
        if wins.get((a, b), 0.0) + wins.get((b, a), 0.0) > 0
    ]
    information: list[list[float]] = []
    for _ in range(200):
        score = [0.0] * len(free)
        information = [[0.0] * len(free) for _ in free]
        for a, b in pairs:
            total = wins.get((a, b), 0.0) + wins.get((b, a), 0.0)
            p = _logistic(theta[a] - theta[b])
            residual = wins.get((a, b), 0.0) - total * p
            weight = total * p * (1 - p)
            for name, sign in ((a, 1.0), (b, -1.0)):
                if name in free:
                    score[free.index(name)] += sign * residual
            for x, sx in ((a, 1.0), (b, -1.0)):
                for y, sy in ((a, 1.0), (b, -1.0)):
                    if x in free and y in free:
                        information[free.index(x)][free.index(y)] += sx * sy * weight
        step = _solve(information, score)
        for name, change in zip(free, step, strict=True):
            theta[name] += change
        if max(abs(change) for change in step) < 1e-12:
            return theta, _inverse(information)
    raise RuntimeError("The Bradley-Terry fit did not converge in 200 iterations.")


def _solve(matrix: list[list[float]], vector: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting."""
    size = len(vector)
    rows = [[*row, value] for row, value in zip(matrix, vector, strict=True)]
    for column in range(size):
        pivot = max(range(column, size), key=lambda r: abs(rows[r][column]))
        rows[column], rows[pivot] = rows[pivot], rows[column]
        for r in range(size):
            if r != column:
                factor = rows[r][column] / rows[column][column]
                rows[r] = [x - factor * y for x, y in zip(rows[r], rows[column], strict=True)]
    return [rows[i][size] / rows[i][i] for i in range(size)]


def _inverse(matrix: list[list[float]]) -> list[list[float]]:
    size = len(matrix)
    columns = [_solve(matrix, [float(i == j) for i in range(size)]) for j in range(size)]
    return [[columns[j][i] for j in range(size)] for i in range(size)]


def _deviance(wins: dict[Pair, float], theta: dict[str, float]) -> tuple[float, int, float]:
    """Deviance against one win rate per pair, the number of pairs, the smallest expected count."""
    deviance = 0.0
    smallest = float("inf")
    seen: set[Pair] = set()
    for a, b in wins:
        key = (a, b) if a < b else (b, a)
        if key in seen:
            continue
        seen.add(key)
        first, second = key
        won, lost = wins.get((first, second), 0.0), wins.get((second, first), 0.0)
        total = won + lost
        p = _logistic(theta[first] - theta[second])
        for observed, expected in ((won, total * p), (lost, total * (1 - p))):
            smallest = min(smallest, expected)
            if observed > 0:
                deviance += 2 * observed * log(observed / expected)
    return deviance, len(seen), smallest


def _components(systems: list[str], edges: dict[str, set[str]]) -> list[set[str]]:
    """Strongly connected components (Kosaraju)."""
    order: list[str] = []
    seen: set[str] = set()
    for start in systems:
        if start in seen:
            continue
        stack = [(start, iter(sorted(edges[start])))]
        seen.add(start)
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                order.append(node)
                stack.pop()
            elif child not in seen:
                seen.add(child)
                stack.append((child, iter(sorted(edges[child]))))
    reverse: dict[str, set[str]] = {name: set() for name in systems}
    for node, targets in edges.items():
        for target in targets:
            reverse[target].add(node)
    components: list[set[str]] = []
    assigned: set[str] = set()
    for start in reversed(order):
        if start in assigned:
            continue
        component = {start}
        frontier = [start]
        assigned.add(start)
        while frontier:
            node = frontier.pop()
            for target in reverse[node]:
                if target not in assigned:
                    assigned.add(target)
                    component.add(target)
                    frontier.append(target)
        components.append(component)
    return components


def _check_connected(systems: list[str], records: dict[Pair, list[int]]) -> None:
    edges: dict[str, set[str]] = {name: set() for name in systems}
    for a, b in records:
        edges[a].add(b)
        edges[b].add(a)
    component = _components(systems, edges)
    if len(component) > 1:
        groups = sorted(sorted(group) for group in component)
        raise ValueError(
            "Some systems are never compared, directly or through others, with the rest: "
            + "; ".join(", ".join(repr(name) for name in group) for group in groups)
            + ". Their strengths cannot be put on one scale."
        )


def _check_finite(systems: list[str], wins: dict[Pair, float]) -> None:
    """A finite maximum exists only if the directed win graph is strongly connected."""
    beats: dict[str, set[str]] = {name: set() for name in systems}
    for (winner, loser), count in wins.items():
        if count > 0:
            beats[winner].add(loser)
    components = _components(systems, beats)
    if len(components) == 1:
        return
    won = {(winner, loser) for (winner, loser), count in wins.items() if count > 0}
    never_lost = [
        group for group in components if not any(lo in group and wi not in group for wi, lo in won)
    ]
    never_won = [
        group for group in components if not any(wi in group and lo not in group for wi, lo in won)
    ]

    def describe(groups: list[set[str]], verb: str) -> str:
        parts: list[str] = []
        for group in sorted(groups, key=lambda g: sorted(g)):
            names = ", ".join(repr(name) for name in sorted(group))
            parts.append(names if len(group) == 1 else f"the group {{{names}}}")
        return f"{' and '.join(parts)} never {verb} against the systems outside it"

    raise ValueError(
        f"{describe(never_lost, 'lost')}; {describe(never_won, 'won')}. Their strengths have "
        "no finite estimate; more comparisons are needed (a tie counts both ways)."
    )


def _listed(items: list[str]) -> str:
    if len(items) <= LISTED:
        return ", ".join(items)
    return ", ".join(items[:LISTED]) + f" and {len(items) - LISTED} more"


def _warnings(
    data: ComparisonSet, systems: list[str], records: dict[Pair, list[int]]
) -> tuple[str, ...]:
    warnings: list[str] = []
    thin = sorted(
        f"{a} vs {b} ({sum(record)})" for (a, b), record in records.items() if sum(record) < FEW
    )
    if thin:
        warnings.append(
            f"{len(thin)} compared pairs have fewer than {FEW} comparisons, so their intervals "
            f"are wide: {_listed(thin)}."
        )
    indirect = [
        f"{a} vs {b}"
        for i, a in enumerate(systems)
        for b in systems[i + 1 :]
        if (a, b) not in records
    ]
    if indirect:
        warnings.append(
            f"{len(indirect)} pairs were never compared directly: {_listed(indirect)}; their "
            "differences rest on comparisons with other systems."
        )
    per_case: Counter[tuple[str, str]] = Counter(
        (row.case_id, system) for row in data.comparisons for system in (row.system_a, row.system_b)
    )
    repeated = {case for (case, _), count in per_case.items() if count > 1}
    if repeated:
        warnings.append(
            f"{len(repeated)} cases hold more than one comparison involving the same system; "
            "judgments sharing a case and a system's output are correlated, and the intervals "
            "assume they are not, so they may be too narrow."
        )
    return tuple(warnings)


class StatisticalPreferenceAnalyzer:
    def analyze(
        self, data: ComparisonSet, reference: str, confidence_level: float = 0.95
    ) -> PreferenceResult:
        return analyze_preference(data, reference, confidence_level)
