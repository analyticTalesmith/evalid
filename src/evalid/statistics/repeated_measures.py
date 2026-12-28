"""Conditions compared on the same cases: Cochran's Q, repeated-measures ANOVA with the
Greenhouse-Geisser and Huynh-Feldt corrections, Friedman's test, and Holm-adjusted pairwise
comparisons (DR-0035)."""

from collections.abc import Sequence
from itertools import combinations
from math import sqrt
from statistics import fmean, median, stdev

from evalid.domain.results_table import (
    AnovaRmResult,
    CellMatrix,
    CochranResult,
    ConditionSummary,
    FriedmanResult,
    PairwiseComparison,
    RepeatedResult,
    RepeatedSetup,
    ResultsTable,
)
from evalid.statistics.decision import newcombe_paired_difference
from evalid.statistics.distributions import (
    chi2_survival,
    f_tails,
    t_quantile,
    t_two_sided_p,
)
from evalid.statistics.multiplicity import holm_adjusted
from evalid.statistics.paired import exact_mcnemar
from evalid.statistics.pass_rate import wilson_interval
from evalid.statistics.results_table import cell_matrix, condition_name

Matrix = Sequence[Sequence[float]]


def cochrans_q(matrix: Matrix) -> tuple[float, int, float] | None:
    """Cochran's Q for complete binary blocks: (Q, k - 1, p), or None when no case's
    outcome differs across conditions (Q is then undefined)."""
    k = len(matrix[0])
    column_totals = [sum(row[j] for row in matrix) for j in range(k)]
    row_totals = [sum(row) for row in matrix]
    total = sum(row_totals)
    denominator = k * total - sum(r * r for r in row_totals)
    if denominator == 0:
        return None
    statistic = (k - 1) * (k * sum(c * c for c in column_totals) - total * total) / denominator
    return statistic, k - 1, chi2_survival(statistic, k - 1)


class NoErrorVariance(ValueError):
    """Every case shows the same differences between conditions: F is undefined."""


def huynh_feldt_epsilon(gg_epsilon: float, n: int, k: int) -> float:
    """Huynh and Feldt's (1976) epsilon from Greenhouse-Geisser's, for one group, capped at 1.

    With too few cases the formula is undefined (n - 1 <= (k - 1) epsilon) or falls below
    Greenhouse-Geisser's, which it should never do; Greenhouse-Geisser's epsilon is returned
    then, never the uncorrected 1.
    """
    df = k - 1
    denominator = df * ((n - 1) - df * gg_epsilon)
    if denominator <= 1e-12 * max(1.0, df * (n - 1)):
        return gg_epsilon
    return min(1.0, max(gg_epsilon, (n * df * gg_epsilon - 2) / denominator))


def greenhouse_geisser_epsilon(matrix: Matrix) -> float:
    """Box's epsilon from the double-centred sample covariance matrix of the conditions."""
    n, k = len(matrix), len(matrix[0])
    means = [fmean(row[j] for row in matrix) for j in range(k)]
    covariance = [
        [sum((row[a] - means[a]) * (row[b] - means[b]) for row in matrix) / (n - 1)
         for b in range(k)]
        for a in range(k)
    ]  # fmt: skip
    row_means = [fmean(row) for row in covariance]
    grand = fmean(row_means)
    centred = [
        [covariance[a][b] - row_means[a] - row_means[b] + grand for b in range(k)] for a in range(k)
    ]
    trace = sum(centred[a][a] for a in range(k))
    squares = sum(value * value for row in centred for value in row)
    if squares == 0:
        return 1.0
    return min(1.0, trace * trace / ((k - 1) * squares))


def repeated_measures_anova(matrix: Matrix) -> AnovaRmResult:
    """One within-case factor: F, the corrected p-values and the effect sizes."""
    n, k = len(matrix), len(matrix[0])
    grand = fmean(value for row in matrix for value in row)
    condition_means = [fmean(row[j] for row in matrix) for j in range(k)]
    ss_condition = n * sum((m - grand) ** 2 for m in condition_means)
    ss_case = k * sum((fmean(row) - grand) ** 2 for row in matrix)
    ss_total = sum((value - grand) ** 2 for row in matrix for value in row)
    ss_error = max(0.0, ss_total - ss_condition - ss_case)
    df1, df2 = k - 1, (k - 1) * (n - 1)
    if ss_error <= 1e-12 * max(ss_total, 1e-300):
        raise NoErrorVariance(
            "Every case changes by the same amount between conditions, so there is no error "
            "variance and F is undefined. Check that the values are not copies of each other."
        )
    statistic = (ss_condition / df1) / (ss_error / df2)
    gg = greenhouse_geisser_epsilon(matrix)
    hf = huynh_feldt_epsilon(gg, n, k)
    return AnovaRmResult(
        statistic=statistic,
        df_numerator=df1,
        df_denominator=df2,
        p_value=f_tails(statistic, df1, df2)[1],
        gg_epsilon=gg,
        hf_epsilon=hf,
        p_gg=f_tails(statistic, df1 * gg, df2 * gg)[1],
        p_hf=f_tails(statistic, df1 * hf, df2 * hf)[1],
        generalized_eta_squared=ss_condition / ss_total,
        partial_eta_squared=ss_condition / (ss_condition + ss_error),
    )


def friedman_test(matrix: Matrix) -> tuple[float, int, float, float] | None:
    """Friedman's test with the tie correction, and Kendall's W: (chi2, k - 1, p, W), or None
    when every case ranks the conditions as all tied."""
    n, k = len(matrix), len(matrix[0])
    rank_sums = [0.0] * k
    ties = 0.0
    for row in matrix:
        ranks, row_ties = _average_ranks(row)
        ties += row_ties
        for j, rank in enumerate(ranks):
            rank_sums[j] += rank
    correction = 1 - ties / (n * k * (k * k - 1))
    if correction <= 0:
        return None
    statistic = (
        12 / (n * k * (k + 1)) * sum(r * r for r in rank_sums) - 3 * n * (k + 1)
    ) / correction
    return statistic, k - 1, chi2_survival(statistic, k - 1), statistic / (n * (k - 1))


def _average_ranks(values: Sequence[float]) -> tuple[list[float], float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    ties = 0.0
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        for position in range(start, end + 1):
            ranks[order[position]] = (start + end) / 2 + 1
        size = end - start + 1
        ties += size**3 - size
        start = end + 1
    return ranks, ties


def analyze_repeated_measures(table: ResultsTable, setup: RepeatedSetup) -> RepeatedResult:
    if len(setup.factors) != 1:
        raise ValueError(
            "repeated-measures compares the levels of one factor; for two crossed factors use "
            "the interaction analysis (DR-0036)."
        )
    cells = cell_matrix(table, setup.factors)
    names = [condition_name(condition) for condition in cells.conditions]
    if setup.reference is not None and setup.reference not in names:
        raise ValueError(
            f"Reference level {setup.reference!r} is not a level of {setup.factors[0]}; its "
            f"levels are {', '.join(names)}."
        )
    method = "cochran" if table.outcome == "pass-fail" and not cells.has_runs else "anova"
    columns = [[row[j] for row in cells.values] for j in range(len(names))]
    pairs = _pairs(names, setup.reference)
    cochran = anova = friedman = None
    if method == "cochran":
        q = cochrans_q(cells.values)
        if q is not None:
            n, k = len(cells.cases), len(names)
            cochran = CochranResult(q[0], q[1], q[2], q[0] / (n * (k - 1)))
        raw = [_mcnemar_pair(columns[a], columns[b], names, a, b, setup) for a, b in pairs]
    else:
        try:
            anova = repeated_measures_anova(cells.values)
        except NoErrorVariance:
            anova = None
        ranks = friedman_test(cells.values)
        if ranks is not None:
            friedman = FriedmanResult(*ranks)
        raw = [_paired_t_pair(columns[a], columns[b], names, a, b, setup) for a, b in pairs]
    adjusted = holm_with_undefined([item.p_value for item in raw])
    pairwise = tuple(
        PairwiseComparison(
            item.first, item.second, item.difference, item.lower, item.upper, item.p_value,
            p, item.method
        )
        for item, p in zip(raw, adjusted, strict=True)
    )  # fmt: skip
    return RepeatedResult(
        label=table.label,
        metric=table.metric,
        outcome=table.outcome,
        setup=setup,
        cells=cells,
        method=method,
        conditions=tuple(
            _summary(name, column, method, setup.confidence_level)
            for name, column in zip(names, columns, strict=True)
        ),
        cochran=cochran,
        anova=anova,
        friedman=friedman,
        pairwise=pairwise,
        notes=_notes(table, cells, method, setup, cochran is None and anova is None),
    )


def _pairs(names: list[str], reference: str | None) -> list[tuple[int, int]]:
    if reference is None:
        return list(combinations(range(len(names)), 2))
    anchor = names.index(reference)
    return [(anchor, other) for other in range(len(names)) if other != anchor]


def _mcnemar_pair(
    first: list[float], second: list[float], names: list[str], a: int, b: int,
    setup: RepeatedSetup,
) -> PairwiseComparison:  # fmt: skip
    old = tuple(value == 1.0 for value in first)
    new = tuple(value == 1.0 for value in second)
    test = exact_mcnemar(old, new)
    interval = newcombe_paired_difference(old, new, setup.confidence_level)
    return PairwiseComparison(
        names[a], names[b], interval.estimate, interval.lower, interval.upper, test.p_value,
        test.p_value, "exact McNemar; Newcombe interval"
    )  # fmt: skip


def _paired_t_pair(
    first: list[float], second: list[float], names: list[str], a: int, b: int,
    setup: RepeatedSetup,
) -> PairwiseComparison:  # fmt: skip
    differences = [new - old for old, new in zip(first, second, strict=True)]
    mean, lower, upper, p = paired_t(differences, setup.confidence_level)
    return PairwiseComparison(names[a], names[b], mean, lower, upper, p, p, "paired t-test")


def paired_t(
    differences: Sequence[float], confidence: float
) -> tuple[float, float, float, float | None]:
    """(mean, lower, upper, two-sided p) of a one-sample t-test on paired differences.

    p is None when the differences do not vary (relative to their size): every case then
    differs by the same amount and t is undefined, not infinite.
    """
    n = len(differences)
    mean = fmean(differences)
    spread = stdev(differences) if n > 1 else 0.0
    scale = max((abs(value) for value in differences), default=0.0)
    if spread <= 1e-9 * scale or spread == 0:
        return mean, mean, mean, None
    error = spread / sqrt(n)
    margin = t_quantile(1 - (1 - confidence) / 2, n - 1) * error
    return mean, mean - margin, mean + margin, t_two_sided_p(mean / error, n - 1)


def holm_with_undefined(p_values: Sequence[float | None]) -> tuple[float | None, ...]:
    """Holm-adjust a family in which an undefined test counts as p = 1 and stays undefined."""
    adjusted = holm_adjusted(tuple(1.0 if p is None else p for p in p_values))
    return tuple(None if p is None else q for p, q in zip(p_values, adjusted, strict=True))


def _summary(name: str, column: list[float], method: str, confidence: float) -> ConditionSummary:
    if method == "cochran":
        interval = wilson_interval(int(sum(column)), len(column), confidence)
        return ConditionSummary(name, interval.estimate, interval.lower, interval.upper,
                                median(column))  # fmt: skip
    mean = fmean(column)
    spread = stdev(column)
    margin = t_quantile(1 - (1 - confidence) / 2, len(column) - 1) * spread / sqrt(len(column))
    return ConditionSummary(name, mean, mean - margin, mean + margin, median(column))


def _notes(
    table: ResultsTable, cells: CellMatrix, method: str, setup: RepeatedSetup, no_q: bool
) -> tuple[str, ...]:
    notes: list[str] = []
    if table.outcome == "pass-fail" and cells.has_runs:
        notes.append(
            "Cases were run more than once, so each case's outcome under a condition is its "
            "share of runs passed, analysed as a number; Cochran's Q needs one pass or fail per "
            "case and condition."
        )
    elif cells.has_runs:
        notes.append("Each case's runs under a condition were averaged before analysis.")
    if no_q:
        notes.append(
            "Every case's outcome differs between levels by the same amount, or not at all, so "
            "the omnibus test is undefined and no test is made."
            if method == "anova"
            else "No case's outcome differs across the levels, so Cochran's Q is undefined and "
            "no test is made."
        )
    if cells.run_range[0] != cells.run_range[1]:
        notes.append(
            f"Cells hold from {cells.run_range[0]} to {cells.run_range[1]} runs; each cell's "
            "mean counts equally, whatever its number of runs."
        )
    family = (
        f"each level against {setup.reference}"
        if setup.reference is not None
        else "every pair of levels"
    )
    notes.append(
        f"Pairwise comparisons cover {family}; their p-values are Holm-adjusted across that "
        "family. The intervals are not adjusted."
    )
    if method == "anova":
        notes.append(
            "The F test assumes sphericity; the Greenhouse-Geisser p-value corrects for its "
            "violation and is the one to read. Friedman's test assumes neither normality nor "
            "sphericity, and uses only each case's ranking of the conditions."
        )
    return tuple(notes)


class StatisticalRepeatedMeasuresAnalyzer:
    def analyze(self, table: ResultsTable, setup: RepeatedSetup) -> RepeatedResult:
        return analyze_repeated_measures(table, setup)
