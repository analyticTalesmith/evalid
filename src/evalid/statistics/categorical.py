"""Independent groups x categorical outcomes: Pearson chi-square, the Fisher-Freeman-Halton
exact test when expected counts are sparse, and Cramer's V (US-34, DR-0028)."""

import random
from collections import Counter
from collections.abc import Iterator, Sequence
from math import exp, inf, lgamma, log, sqrt

from evalid.domain.categorical import (
    CategoricalData,
    CategoricalResult,
    CategoricalSetup,
    Cell,
    GroupSummary,
    Method,
    Observation,
    OutcomeShare,
)
from evalid.statistics.distributions import chi2_survival
from evalid.statistics.pass_rate import wilson_interval

# Column splits enumerated (in the bounds and the main pass together) before falling back
# to Monte Carlo: a few seconds of work.
EXACT_BUDGET = 3_000_000
MONTE_CARLO_REPLICATES = 20_000
MONTE_CARLO_SEED = 20261227
RELATIVE_TOLERANCE = 1e-7  # tables within this of the observed probability count, as in R
FEW_UNITS = 5

Table = Sequence[Sequence[int]]
Layer = dict[tuple[int, ...], dict[float, list[float]]]


def _compositions(total: int, caps: Sequence[int]) -> Iterator[tuple[int, ...]]:
    """Every way to split total across len(caps) cells with cell i at most caps[i]."""
    if len(caps) == 1:
        if total <= caps[0]:
            yield (total,)
        return
    room = sum(caps[1:])
    for first in range(max(0, total - room), min(total, caps[0]) + 1):
        for rest in _compositions(total - first, caps[1:]):
            yield (first, *rest)


def _column_value(column: Sequence[int]) -> float:
    return -sum(lgamma(x + 1) for x in column)


def _margins(table: Table) -> tuple[list[int], list[int]]:
    rows = [sum(row) for row in table]
    columns = [sum(column) for column in zip(*table, strict=True)]
    return rows, columns


class _OutOfBudget(Exception):
    """The exact enumeration needs more work than its budget allows."""


def _trimmed(table: Table) -> list[list[int]]:
    """Drop empty rows and columns; put the shorter dimension in the rows."""
    rows, columns = _margins(table)
    if sum(1 for r in rows if r) < 2 or sum(1 for c in columns if c) < 2:
        raise ValueError("The exact test needs at least two non-empty rows and columns.")
    kept = [
        [x for x, c in zip(row, columns, strict=True) if c]
        for row, r in zip(table, rows, strict=True)
        if r
    ]
    if len(kept) > len(kept[0]):
        kept = [list(column) for column in zip(*kept, strict=True)]
    return kept


def freeman_halton(table: Table, budget: int = EXACT_BUDGET) -> float | None:
    """Fisher-Freeman-Halton two-sided exact p-value: the probability, given both margins,
    of tables no more probable than the observed one (relative tolerance 1e-7, as R's
    fisher.test uses for 2 x 2 tables and as the US-43 Fisher test does)

    Network enumeration, column by column, over sorted remaining row totals. A subtree is
    added whole when even its most probable completion is no more probable than the
    observed table, and dropped when even its least probable one is more probable. Returns
    None if more than `budget` column splits would have to be enumerated.
    """
    try:
        return _freeman_halton(table, budget)
    except _OutOfBudget:
        return None


def _freeman_halton(table: Table, budget: int) -> float:
    cells = _trimmed(table)
    rows, columns = _margins(cells)
    columns.sort(reverse=True)
    n = sum(rows)
    constant = sum(lgamma(r + 1) for r in rows) + sum(lgamma(c + 1) for c in columns)
    constant -= lgamma(n + 1)
    observed = sum(_column_value(column) for column in zip(*cells, strict=True))
    threshold = observed + log(1 + RELATIVE_TOLERANCE)
    tail = [0.0] * (len(columns) + 1)
    for j in range(len(columns) - 1, -1, -1):
        tail[j] = tail[j + 1] + lgamma(columns[j] + 1)
    bounds: dict[tuple[tuple[int, ...], int], tuple[float, float]] = {}
    work = [0]
    values: dict[tuple[int, ...], float] = {}

    def splits(state: tuple[int, ...], j: int) -> Iterator[tuple[tuple[int, ...], float]]:
        """Each split of column j from state: the sorted child state and the column value."""
        for column in _compositions(columns[j], state):
            work[0] += 1
            if work[0] > budget:
                raise _OutOfBudget
            value = values.get(column)
            if value is None:
                value = values[column] = _column_value(column)
            yield tuple(sorted([s - x for s, x in zip(state, column, strict=True)])), value

    def reused(found: list[tuple[tuple[int, ...], float]]) -> list[tuple[tuple[int, ...], float]]:
        """A state's splits listed again count again, as if enumerated (audit S3): the
        budget, and so which tables fall back, is unchanged."""
        work[0] += len(found)
        if work[0] > budget:
            raise _OutOfBudget
        return found

    def extremes(state: tuple[int, ...], j: int) -> tuple[float, float]:
        if j == len(columns):
            return 0.0, 0.0
        key = (state, j)
        if key not in bounds:
            low, high = float("inf"), float("-inf")
            for child, value in splits(state, j):
                child_low, child_high = extremes(child, j + 1)
                low = min(low, value + child_low)
                high = max(high, value + child_high)
            bounds[key] = (low, high)
        return bounds[key]

    def log_mass(state: tuple[int, ...], j: int) -> float:
        """log of the sum over completions of exp(sum of column values)."""
        return lgamma(sum(state) + 1) - sum(lgamma(s + 1) for s in state) - tail[j]

    total = 0.0
    # Partial tables reaching the same state with the same value are merged: the key is the
    # value rounded, the entry keeps the unrounded value and the number of partial tables.
    layer: Layer = {tuple(sorted(rows)): {0.0: [0.0, 1.0]}}
    for j in range(len(columns)):
        following: Layer = {}
        for state, pasts in layer.items():
            low, high = extremes(state, j)
            mass = log_mass(state, j)
            # Listed once per state and reused for each of its partial tables (audit S3).
            options: list[tuple[tuple[int, ...], float]] | None = None
            for past, multiplicity in pasts.values():
                if past + high <= threshold:
                    total += multiplicity * exp(constant + past + mass)
                    continue
                if past + low > threshold:
                    continue
                options = list(splits(state, j)) if options is None else reused(options)
                for child, column_value in options:
                    value = past + column_value
                    bucket = following.setdefault(child, {})
                    entry = bucket.setdefault(round(value, 9), [value, 0.0])
                    entry[1] += multiplicity
        layer = following
    for pasts in layer.values():
        for past, multiplicity in pasts.values():
            if past <= threshold:
                total += multiplicity * exp(constant + past)
    return min(1.0, total)


def monte_carlo_exact(table: Table, replicates: int, seed: int) -> tuple[float, float]:
    """Fisher-Freeman-Halton p-value estimated by permuting outcomes across units with fixed
    group sizes: (1 + hits) / (1 + replicates), as R's simulate.p.value; and its SE."""
    rows, _ = _margins(table)
    outcomes = [j for row in table for j, count in enumerate(row) for _ in range(count)]
    width = len(table[0])
    threshold = sum(_column_value(row) for row in table) + log(1 + RELATIVE_TOLERANCE)
    rng = random.Random(seed)  # noqa: S311 - seeded statistical resampling, not security (DR-0042)
    hits = 0
    for _ in range(replicates):
        rng.shuffle(outcomes)
        value = 0.0
        start = 0
        for size in rows:
            counts = [0] * width
            for j in outcomes[start : start + size]:
                counts[j] += 1
            value += _column_value(counts)
            start += size
        hits += value <= threshold
    p = (1 + hits) / (1 + replicates)
    return p, sqrt(p * (1 - p) / replicates)


def _chi2_cdf(value: float, df: float) -> float:
    return 1 - chi2_survival(value, df)


def noncentral_chi2_cdf(value: float, df: float, noncentrality: float) -> float:
    """P(X <= value) for noncentral chi-square: the Poisson(noncentrality / 2) mixture

        sum_k Pois(k; noncentrality / 2) P(df / 2 + k, value / 2)

    of central chi-squares, P being the regularized lower incomplete gamma. It is summed
    outward from the Poisson mode with the recurrence P(a + 1, z) = P(a, z) - z^a e^-z /
    Gamma(a + 1), as the noncentral F and t are (audit M8): the work grows with the square
    root of the noncentrality, not with the noncentrality. It agrees with the full series to
    about 1e-12, and with SciPy to about 5e-10 for noncentralities up to 1e6 (the central
    chi-square at large degrees of freedom limits it), in absolute terms: enough to invert for
    an interval.
    """
    if value <= 0:
        return 0.0
    if value == inf:
        return 1.0
    if noncentrality <= 0:
        return _chi2_cdf(value, df)
    half = noncentrality / 2
    z = value / 2
    log_z, log_half = log(z), log(half)

    def weight(k: int) -> float:
        return exp(-half + k * log_half - lgamma(k + 1))

    def drop(shape: float) -> float:
        """z^a e^-z / Gamma(a + 1) at a = shape: from P(a, z) to P(a + 1, z)."""
        return exp(shape * log_z - z - lgamma(shape + 1))

    a = df / 2
    mode = int(half)
    start = _chi2_cdf(value, df + 2 * mode)
    total = weight(mode) * start
    gamma, k = start, mode
    while True:
        gamma = max(0.0, gamma - drop(a + k))
        k += 1
        found = weight(k)
        total += found * gamma
        if found < 1e-18 or gamma == 0:
            break
    gamma, k = start, mode
    while k > 0:
        k -= 1
        gamma = min(1.0, gamma + drop(a + k))
        found = weight(k)
        total += found * gamma
        if found < 1e-18:
            break
    return min(1.0, max(0.0, total))


def _noncentrality_for(value: float, df: float, target: float) -> float:
    """The noncentrality at which P(X <= value) = target; the CDF falls as it grows."""
    low, high = 0.0, max(value, 1.0)
    while noncentral_chi2_cdf(value, df, high) > target:
        high *= 2
    for _ in range(200):
        middle = (low + high) / 2
        if noncentral_chi2_cdf(value, df, middle) > target:
            low = middle
        else:
            high = middle
        if high - low < 1e-12 * max(1.0, high):
            break
    return (low + high) / 2


def cramers_v_interval(
    statistic: float, df: int, n: int, k: int, confidence: float
) -> tuple[float, float]:
    """Two-sided interval for Cramer's V at `confidence`, by inverting the noncentral
    chi-square for its noncentrality (Smithson 2003; confintr::ci_cramersv). A lower
    noncentrality of 0 gives a lower V of 0. The analysis calls it at 1 - 2 alpha."""
    alpha = 1 - confidence
    scale = n * (k - 1)
    lower = 0.0
    if _chi2_cdf(statistic, df) > 1 - alpha / 2:
        lower = sqrt((_noncentrality_for(statistic, df, 1 - alpha / 2) + df) / scale)
    upper = sqrt((_noncentrality_for(statistic, df, alpha / 2) + df) / scale)
    return lower, min(upper, 1.0)


def _check_design(data: CategoricalData, setup: CategoricalSetup) -> None:
    if len(setup.groups) < 2:
        raise ValueError("Name at least two groups to compare (--group, repeated).")
    seen: set[str] = set()
    for name in setup.groups:
        if name in seen:
            raise ValueError(f"--group {name!r} is named more than once.")
        seen.add(name)
    if not 0.5 < setup.confidence_level < 1:
        raise ValueError(
            "The confidence level must be between 0.5 and 1 (the interval for Cramer's V is "
            "two-sided at 1 - 2 alpha)."
        )
    units = Counter(o.unit_id for o in data.observations)
    touching = {o.unit_id for o in data.observations if o.group in setup.groups}
    repeated = [unit for unit, count in units.items() if count > 1 and unit in touching]
    if repeated:
        others = len(repeated) - 1
        more = f" ({others} other unit{'' if others == 1 else 's'} repeat too)" if others else ""
        raise ValueError(
            f"Unit {repeated[0]!r} appears more than once{more}. "
            "Repeated observations of one unit are not independent; this test needs one row "
            "per unit until a method that models the dependence is supported."
        )
    clusters = Counter(
        o.cluster for o in data.observations if o.cluster and o.group in setup.groups
    )
    shared = [(cluster, count) for cluster, count in clusters.items() if count > 1]
    if shared:
        cluster, count = shared[0]
        raise ValueError(
            f"Cluster {cluster!r} holds {count} units. Units in a cluster are not "
            "independent; clustered designs are declined until a method that models the "
            "dependence is supported."
        )
    present = {o.group for o in data.observations}
    for name in setup.groups:
        if name not in present:
            raise ValueError(f"Group {name!r} has no units in {data.label}.")


def analyze_categorical(
    label: str, observations: tuple[Observation, ...], setup: CategoricalSetup
) -> CategoricalResult:
    data = CategoricalData(label, observations)
    _check_design(data, setup)
    compared = [o for o in observations if o.group in setup.groups]
    outcomes = tuple(sorted({o.outcome for o in compared}))
    if len(outcomes) < 2:
        raise ValueError(
            f"The compared groups have the outcomes {list(outcomes)}; at least 2 outcome "
            "categories are needed."
        )
    index = {name: j for j, name in enumerate(outcomes)}
    table = [[0] * len(outcomes) for _ in setup.groups]
    position = {name: i for i, name in enumerate(setup.groups)}
    for o in compared:
        table[position[o.group]][index[o.outcome]] += 1
    rows, columns = _margins(table)
    n = sum(rows)
    expected = [[r * c / n for c in columns] for r in rows]
    statistic = sum(
        (table[i][j] - expected[i][j]) ** 2 / expected[i][j]
        for i in range(len(rows))
        for j in range(len(columns))
    )
    df = (len(rows) - 1) * (len(columns) - 1)
    cells_total = len(rows) * len(columns)
    sparse = sum(1 for row in expected for e in row if e < 5)
    unreliable = any(e < 1 for row in expected for e in row) or sparse > 0.2 * cells_total
    method: Method = "chi-square"
    monte_carlo_se = None
    p_value = chi2_survival(statistic, df)
    if unreliable:
        exact = freeman_halton(table, EXACT_BUDGET)
        if exact is not None:
            method, p_value = "Fisher-Freeman-Halton exact", exact
        else:
            method = "Fisher-Freeman-Halton Monte Carlo"
            p_value, monte_carlo_se = monte_carlo_exact(
                table, MONTE_CARLO_REPLICATES, MONTE_CARLO_SEED
            )
    k = min(len(rows), len(columns))
    alpha = 1 - setup.confidence_level
    v_level = 1 - 2 * alpha
    v_lower, v_upper = cramers_v_interval(statistic, df, n, k, v_level)
    v_upper_is_floor = 1 - chi2_survival(statistic, df) < alpha
    cells = tuple(
        tuple(
            Cell(
                table[i][j],
                expected[i][j],
                (table[i][j] - expected[i][j])
                / sqrt(expected[i][j] * (1 - rows[i] / n) * (1 - columns[j] / n)),
            )
            for j in range(len(columns))
        )
        for i in range(len(rows))
    )
    groups = tuple(
        GroupSummary(
            name,
            rows[i],
            tuple(
                _share(outcome, table[i][j], rows[i], setup.confidence_level)
                for j, outcome in enumerate(outcomes)
            ),
        )
        for i, name in enumerate(setup.groups)
    )
    return CategoricalResult(
        label=label,
        setup=setup,
        outcomes=outcomes,
        groups=groups,
        cells=cells,
        units=n,
        left_out=len(observations) - len(compared),
        method=method,
        statistic=statistic,
        df=df,
        p_value=p_value,
        monte_carlo_se=monte_carlo_se,
        sparse_cells=sparse,
        cells_total=cells_total,
        cramers_v=sqrt(statistic / (n * (k - 1))),
        v_level=v_level,
        v_lower=v_lower,
        v_upper=v_upper,
        v_upper_is_floor=v_upper_is_floor,
        notes=_notes(any(o.cluster is not None for o in observations)),
        warnings=_warnings(groups, method),
    )


def _share(outcome: str, count: int, total: int, confidence: float) -> OutcomeShare:
    wilson = wilson_interval(count, total, confidence)
    return OutcomeShare(outcome, count, total, count / total, wilson.lower, wilson.upper)


def _notes(clusters_declared: bool) -> tuple[str, ...]:
    independence = "Units are treated as independent, as declared: each compared unit "
    independence += (
        "appears once and no cluster holds more than one of them."
        if clusters_declared
        else "appears once. The file declares no clusters, so units that share a source "
        "(one user, conversation or document) cannot be detected here."
    )
    return (
        independence,
        "Adjusted residuals beyond about ±2 show which cells drive a difference; they are "
        "descriptive and not adjusted for multiple comparisons.",
        "A test that does not detect a difference does not show that the groups match: the "
        "interval for Cramer's V shows how large a difference the data still allow.",
    )


def _warnings(groups: Sequence[GroupSummary], method: Method) -> tuple[str, ...]:
    warnings: list[str] = []
    small = [g.name for g in groups if g.total < FEW_UNITS]
    if small:
        warnings.append(
            f"Groups with fewer than {FEW_UNITS} units: "
            + ", ".join(small)
            + "; their shares are very imprecise."
        )
    if method == "Fisher-Freeman-Halton Monte Carlo":
        warnings.append(
            "The exact enumeration was too large, so the exact p-value is a seeded Monte "
            f"Carlo estimate from {MONTE_CARLO_REPLICATES} permutations (seed "
            f"{MONTE_CARLO_SEED}); see its standard error."
        )
    return tuple(warnings)


class StatisticalCategoricalAnalyzer:
    def analyze(self, data: CategoricalData, setup: CategoricalSetup) -> CategoricalResult:
        return analyze_categorical(data.label, data.observations, setup)
