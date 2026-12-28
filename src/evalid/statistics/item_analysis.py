"""Classical item analysis: Cronbach's alpha with Feldt's interval, item statistics (DR-0022)."""

from collections.abc import Sequence
from fractions import Fraction
from math import atanh, sqrt, tanh
from statistics import NormalDist, fmean, stdev

from evalid.domain.item_analysis import (
    ItemAnalysisResult,
    ItemScoreSet,
    ItemSetup,
    ItemStatistics,
)
from evalid.statistics.agreement import parse_number
from evalid.statistics.distributions import f_quantile

Matrix = Sequence[Sequence[float]]  # matrix[subject][item]
FEW = 30
DROPPED_SHARE = 0.10
WEAK = 0.2
EXTREME = 0.05
LISTED = 10


def _variance(values: Sequence[float]) -> float:
    mean = fmean(values)
    return sum((v - mean) ** 2 for v in values) / (len(values) - 1)


def cronbach_alpha(matrix: Matrix) -> float:
    """k/(k-1) * (1 - sum of item variances / total-score variance)."""
    k = len(matrix[0])
    items = sum(_variance([row[j] for row in matrix]) for j in range(k))
    total = _variance([sum(row) for row in matrix])
    return k / (k - 1) * (1 - items / total)


def feldt_interval(alpha: float, n: int, k: int, confidence_level: float) -> tuple[float, float]:
    """Feldt, Woodruff and Salih (1987): F-based interval with df n-1 and (n-1)(k-1)."""
    df1, df2 = n - 1, (n - 1) * (k - 1)
    tail = (1 - confidence_level) / 2
    return (
        1 - (1 - alpha) * f_quantile(1 - tail, df1, df2),
        1 - (1 - alpha) * f_quantile(tail, df1, df2),
    )


def _pearson(x: Sequence[float], y: Sequence[float]) -> float | None:
    mx, my = fmean(x), fmean(y)
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sxx = sum((a - mx) ** 2 for a in x)
    syy = sum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        return None
    return max(-1.0, min(1.0, sxy / sqrt(sxx * syy)))


def item_total_correlation(
    matrix: Matrix, item: int, confidence_level: float
) -> tuple[float | None, float | None, float | None]:
    """Pearson r of the item with the sum of the other items, with a Fisher z interval."""
    column = [row[item] for row in matrix]
    rest = [sum(row) - row[item] for row in matrix]
    r = _pearson(column, rest)
    n = len(matrix)
    if r is None or n < 4:
        return r, None, None
    if abs(r) == 1:
        return r, r, r
    half = NormalDist().inv_cdf(1 - (1 - confidence_level) / 2) / sqrt(n - 3)
    return r, tanh(atanh(r) - half), tanh(atanh(r) + half)


def _constant(values: Sequence[Fraction]) -> bool:
    """Exact test on the decimal scores as written, free of floating-point rounding."""
    return len(set(values)) == 1


def _alpha_without(matrix: Matrix, exact: Sequence[Sequence[Fraction]], item: int) -> float | None:
    if len(matrix[0]) < 3 or _constant([sum(row) - row[item] for row in exact]):
        return None
    return cronbach_alpha([[v for j, v in enumerate(row) if j != item] for row in matrix])


def analyze_items(
    data: ItemScoreSet, setup: ItemSetup, confidence_level: float = 0.95
) -> ItemAnalysisResult:
    if not 0 < confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")
    present = {score.item_id for score in data.scores}
    for name in setup.excluded_items:
        if name not in present:
            raise ValueError(f"--exclude-item {name!r} has no scores in {data.label}.")
    kept = [s for s in data.scores if s.item_id not in setup.excluded_items]
    items = list(dict.fromkeys(s.item_id for s in kept))  # file order
    if len(items) < 2:
        excluded = " after --exclude-item" if setup.excluded_items else ""
        raise ValueError(
            f"{_count(len(items), 'item')} left{excluded}; item analysis needs at least 2 "
            "items summed into one score."
        )
    values: dict[str, dict[str, Fraction]] = {}
    for score in kept:
        parse_number(score.value, f"item {score.item_id} for {score.subject_id}")
        values.setdefault(score.subject_id, {})[score.item_id] = Fraction(score.value)
    complete = [s for s, row in values.items() if all(i in row for i in items)]
    if len(complete) < 3:
        coverage = sorted(items, key=lambda i: sum(i in row for row in values.values()))
        sparse = ", ".join(repr(i) for i in coverage[:3])
        verb = "has" if len(complete) == 1 else "have"
        raise ValueError(
            f"Only {_count(len(complete), 'subject')} {verb} a score on every item; at least 3 "
            f"are needed. The least-scored items are {sparse}; leave one out with "
            "--exclude-item if it was not meant for every subject."
        )
    exact = [[values[s][i] for i in items] for s in complete]
    if _constant([sum(row, Fraction(0)) for row in exact]):
        raise ValueError("Every complete subject has the same total, so there is no variance.")
    matrix = [[float(v) for v in row] for row in exact]
    seen = set(values) | set(data.subjects)
    n, k = len(matrix), len(items)
    alpha = cronbach_alpha(matrix)
    lower, upper = feldt_interval(alpha, n, k, confidence_level)
    statistics: list[ItemStatistics] = []
    for index, item in enumerate(items):
        column = [row[index] for row in matrix]
        constant = _constant([row[index] for row in exact])
        if constant or _constant([sum(row) - row[index] for row in exact]):
            r, r_lower, r_upper = None, None, None
        else:
            r, r_lower, r_upper = item_total_correlation(matrix, index, confidence_level)
        without = _alpha_without(matrix, exact, index)
        binary = set(column) <= {0.0, 1.0}
        mean = fmean(column)
        flags: list[str] = []
        if constant:
            flags.append("zero variance")
        elif r is not None and r < 0:
            flags.append("negative")
        elif r is not None and r < WEAK:
            flags.append("weak")
        if without is not None and without > alpha:
            flags.append("raises alpha")
        if binary and not constant:
            if mean >= 1 - EXTREME:
                flags.append("near ceiling")
            elif mean <= EXTREME:
                flags.append("near floor")
        statistics.append(
            ItemStatistics(
                item,
                mean,
                0.0 if constant else stdev(column),
                binary,
                r,
                r_lower,
                r_upper,
                without,
                tuple(flags),
            )
        )
    return ItemAnalysisResult(
        label=data.label,
        setup=setup,
        confidence_level=confidence_level,
        subjects=n,
        dropped_subjects=len(seen) - n,
        blank_scores=data.blank_scores,
        excluded_scores=len(data.scores) - len(kept),
        alpha=alpha,
        alpha_lower=lower,
        alpha_upper=upper,
        items=tuple(statistics),
        notes=_notes(statistics, k, alpha),
        warnings=_warnings(n, len(seen)),
    )


def _count(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def _notes(statistics: Sequence[ItemStatistics], k: int, alpha: float) -> tuple[str, ...]:
    notes: list[str] = []
    if alpha < 0:
        notes.append(
            "α is negative: the items covary negatively on average, often because an item is "
            "reverse-scored. α is not a share of variance here; check the items flagged "
            "negative."
        )
    notes += [
        "α is a lower bound on the reliability of the summed score when every item measures "
        "the same thing equally well and their errors are uncorrelated. Correlated errors, "
        "such as one judge scoring every item of an output in one pass, can make α overstate "
        "reliability, and a high α does not show that the items measure one thing.",
        "Flags are screening aids, not tests. Dropping items because α rises when they are "
        "deleted capitalises on chance in this sample and can narrow what the score covers; "
        "decide on content first.",
    ]
    if all(item.binary for item in statistics):
        notes.append("All items are scored 0 or 1, so α here equals KR-20.")
    if k == 2:
        notes.append(
            "With 2 items, each item's correlation with the rest is the correlation between "
            "the two, and α if deleted is not defined."
        )
    return tuple(notes)


def _warnings(subjects: int, seen: int) -> tuple[str, ...]:
    warnings: list[str] = []
    if subjects < FEW:
        warnings.append(
            f"Only {subjects} complete subjects: fewer than {FEW}, so the intervals are wide "
            "and the flags unstable."
        )
    dropped = seen - subjects
    if dropped / seen > DROPPED_SHARE:
        warnings.append(
            f"{dropped} of {seen} subjects ({dropped / seen:.1%}) were dropped because they "
            "lack a score on some item; the result describes complete subjects only."
        )
    return tuple(warnings)


class StatisticalItemAnalyzer:
    def analyze(
        self, data: ItemScoreSet, setup: ItemSetup, confidence_level: float = 0.95
    ) -> ItemAnalysisResult:
        return analyze_items(data, setup, confidence_level)
