"""ICC forms, F-based intervals and SEM for a two-way crossed design (US-24, DR-0018).

Formulas: Shrout and Fleiss (1979); McGraw and Wong (1996). Intervals transcribed from
R psych::ICC (the implementation pingouin validated against).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import isfinite, sqrt
from statistics import fmean, stdev

from evalid.domain.agreement import RatingSet
from evalid.domain.reliability import (
    IccEstimate,
    RaterSummary,
    ReliabilityResult,
    ReliabilitySetup,
)
from evalid.statistics.agreement import parse_number
from evalid.statistics.distributions import f_quantile
from evalid.statistics.judge import select_dimension

FEW_CASES = 30
DROPPED_SHARE = 0.10
# Sums of squares below this share of the total are float noise, not variance.
_NOISE = 1e-12


@dataclass(frozen=True, slots=True)
class MeanSquares:
    cases: int
    raters: int
    between_cases: float
    between_raters: float
    residual: float
    within_cases: float


def mean_squares(matrix: Sequence[Sequence[float]]) -> MeanSquares:
    """Two-way ANOVA without replication; residuals summed directly, never by subtraction."""
    n, k = len(matrix), len(matrix[0])
    grand = fmean(value for row in matrix for value in row)
    row_means = [fmean(row) for row in matrix]
    column_means = [fmean(row[j] for row in matrix) for j in range(k)]
    total = sum((value - grand) ** 2 for row in matrix for value in row)
    if total == 0:
        raise ValueError("Every complete score is the same, so there is no variance to split.")
    floor = total * _NOISE
    rows_ss = k * sum((mean - grand) ** 2 for mean in row_means)
    columns_ss = n * sum((mean - grand) ** 2 for mean in column_means)
    residual_ss = sum(
        (matrix[i][j] - row_means[i] - column_means[j] + grand) ** 2
        for i in range(n)
        for j in range(k)
    )
    within_ss = sum((matrix[i][j] - row_means[i]) ** 2 for i in range(n) for j in range(k))
    return MeanSquares(
        n,
        k,
        0.0 if rows_ss < floor else rows_ss / (n - 1),
        0.0 if columns_ss < floor else columns_ss / (k - 1),
        0.0 if residual_ss < floor else residual_ss / ((n - 1) * (k - 1)),
        0.0 if within_ss < floor else within_ss / (n * (k - 1)),
    )


def icc_table(matrix: Sequence[Sequence[float]], confidence_level: float) -> dict[str, IccEstimate]:
    """All six forms for complete cases (rows) by raters (columns)."""
    ms = mean_squares(matrix)
    n, k = ms.cases, ms.raters
    msr, msc, mse, msw = ms.between_cases, ms.between_raters, ms.residual, ms.within_cases
    tail = 1 - (1 - confidence_level) / 2
    table: dict[str, IccEstimate] = {}

    # One-way (Shrout-Fleiss case 1) and two-way consistency (McGraw-Wong C, S-F case 3)
    # share the same interval construction with different error terms.
    for single_name, average_name, error, df2 in (
        ("ICC(1,1)", "ICC(1,k)", msw, n * (k - 1)),
        ("ICC(C,1)", "ICC(C,k)", mse, (n - 1) * (k - 1)),
    ):
        f_value = _ratio(msr, error)
        single = _divide(msr - error, msr + (k - 1) * error)
        average = _divide(msr - error, msr)
        lower_f = _safe(lambda f=f_value, d=df2: f / f_quantile(tail, n - 1, d))
        upper_f = _safe(lambda f=f_value, d=df2: f * f_quantile(tail, d, n - 1))
        table[single_name] = _single(
            single_name, single, _from_f(lower_f, k), _from_f(upper_f, k), f_value, n - 1, df2, k
        )
        table[average_name] = _average(
            average_name,
            average,
            _average_from_f(lower_f),
            _average_from_f(upper_f),
            f_value,
            n - 1,
            df2,
        )

    # Two-way absolute agreement (McGraw-Wong A, S-F case 2), approximate df (psych::ICC).
    df2 = (n - 1) * (k - 1)
    f_value = _ratio(msr, mse)
    single = _divide(msr - mse, msr + (k - 1) * mse + k * (msc - mse) / n)
    average = _divide(msr - mse, msr + (msc - mse) / n)
    lower, upper = _absolute_interval(ms, single, tail)
    table["ICC(A,1)"] = _single("ICC(A,1)", single, lower, upper, f_value, n - 1, df2, k)
    clamp_low = -1 / (k - 1)
    lower = None if lower is None else max(lower, clamp_low)
    upper = None if upper is None else max(upper, clamp_low)
    table["ICC(A,k)"] = _average(
        "ICC(A,k)",
        average,
        None if lower is None else _spearman_brown(lower, k),
        None if upper is None else _spearman_brown(upper, k),
        f_value,
        n - 1,
        df2,
    )
    return table


def _absolute_interval(
    ms: MeanSquares, single: float | None, tail: float
) -> tuple[float | None, float | None]:
    n, k = ms.cases, ms.raters
    msr, msc, mse = ms.between_cases, ms.between_raters, ms.residual
    if single is None or mse == 0:
        return None, None
    ratio = msc / mse
    spread = n * (1 + (k - 1) * single) - k * single
    denominator = (n - 1) * k**2 * single**2 * ratio**2 + spread**2
    if denominator <= 0:
        return None, None
    approx_df = (k - 1) * (n - 1) * (k * single * ratio + spread) ** 2 / denominator
    upper_f = _safe(lambda: f_quantile(tail, n - 1, approx_df))
    lower_f = _safe(lambda: f_quantile(tail, approx_df, n - 1))
    if upper_f is None or lower_f is None:
        return None, None
    common = k * msc + (k * n - k - n) * mse
    return (
        _divide(n * (msr - upper_f * mse), upper_f * common + n * msr),
        _divide(n * (lower_f * msr - mse), common + n * lower_f * msr),
    )


def _single(
    name: str,
    estimate: float | None,
    lower: float | None,
    upper: float | None,
    f_value: float,
    df1: float,
    df2: float,
    k: int,
) -> IccEstimate:
    """A single-rater ICC lies in [-1/(k-1), 1]; anything else is not estimable."""
    if estimate is not None and not -1 / (k - 1) - 1e-12 <= estimate <= 1 + 1e-12:
        estimate = None
    lower, upper = _ordered(lower, upper)
    return IccEstimate(name, estimate, lower, upper, f_value, df1, df2)


def _average(
    name: str,
    estimate: float | None,
    lower: float | None,
    upper: float | None,
    f_value: float,
    df1: float,
    df2: float,
) -> IccEstimate:
    """A k-rater ICC is at most 1; above that, or not finite, it is not estimable."""
    if estimate is not None and estimate > 1 + 1e-12:
        estimate = None
    lower, upper = _ordered(lower, upper)
    if upper is not None and upper > 1 + 1e-12:
        lower = upper = None
    return IccEstimate(name, estimate, lower, upper, f_value, df1, df2)


def _ordered(lower: float | None, upper: float | None) -> tuple[float | None, float | None]:
    if lower is None or upper is None or lower > upper + 1e-12:
        return None, None
    return lower, upper


def _from_f(f_bound: float | None, k: int) -> float | None:
    return None if f_bound is None else _divide(f_bound - 1, f_bound + k - 1)


def _average_from_f(f_bound: float | None) -> float | None:
    return None if f_bound is None or f_bound == 0 else 1 - 1 / f_bound


def _spearman_brown(value: float, k: int) -> float | None:
    return _divide(value * k, 1 + value * (k - 1))


def _ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else float("inf")


def _divide(numerator: float, denominator: float) -> float | None:
    if denominator == 0:
        return None
    value = numerator / denominator
    return value if isfinite(value) else None


def _safe(compute: Callable[[], float]) -> float | None:
    """Run a bound computation; None when it has no finite value (degenerate data)."""
    try:
        value = compute()
    except (ValueError, ZeroDivisionError, OverflowError):
        return None
    return value if isfinite(value) else None


def analyze_reliability(
    ratings: RatingSet, setup: ReliabilitySetup, *, confidence_level: float = 0.95
) -> ReliabilityResult:
    if not 0 < confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")
    selected = select_dimension(ratings, setup.dimension)
    present = {rating.rater for rating in selected}
    for name in setup.excluded_raters:
        if name not in present:
            raise ValueError(f"--exclude-rater {name!r} has no ratings in {ratings.label}.")
    kept = [rating for rating in selected if rating.rater not in setup.excluded_raters]
    scores: dict[str, dict[str, float]] = {}
    for rating in kept:
        scores.setdefault(rating.case_id, {})[rating.rater] = parse_number(
            rating.value, f"{rating.rater} on case {rating.case_id}"
        )
    raters = tuple(sorted({rating.rater for rating in kept}))
    if len(raters) < 2:
        raise ValueError("Reliability across raters needs at least 2 raters.")
    complete = sorted(case for case, row in scores.items() if len(row) == len(raters))
    if len(complete) < 3:
        raise ValueError(
            f"Only {len(complete)} cases were scored by all {len(raters)} raters; "
            "at least 3 are needed."
        )
    matrix = [[scores[case][rater] for rater in raters] for case in complete]
    table = icc_table(matrix, confidence_level)
    prefix = "A" if setup.agreement == "absolute" else "C"
    single, average = table[f"ICC({prefix},1)"], table[f"ICC({prefix},k)"]
    ms = mean_squares(matrix)
    n, k = ms.cases, ms.raters
    case_var = (ms.between_cases - ms.residual) / k
    rater_var = (ms.between_raters - ms.residual) / n
    residual_var = ms.residual
    error = residual_var + (max(rater_var, 0.0) if setup.agreement == "absolute" else 0.0)
    notes = _notes(single, average, case_var, rater_var, setup)
    dropped = len(scores) - n
    warnings: list[str] = []
    if n < FEW_CASES:
        warnings.append(
            f"Only {n} complete cases: fewer than {FEW_CASES}, so the intervals are wide."
        )
    if dropped / len(scores) > DROPPED_SHARE:
        warnings.append(
            f"{dropped} of {len(scores)} cases ({dropped / len(scores):.1%}) were dropped "
            "because not every rater scored them; the result describes the complete cases "
            "only."
        )
    summaries = tuple(
        RaterSummary(
            rater,
            sum(rater in row for row in scores.values()),
            fmean(row[j] for row in matrix),
            stdev(row[j] for row in matrix),
        )
        for j, rater in enumerate(raters)
    )
    return ReliabilityResult(
        label=ratings.label,
        setup=setup,
        confidence_level=confidence_level,
        raters=raters,
        complete_cases=n,
        dropped_cases=dropped,
        excluded_ratings=len(selected) - len(kept),
        rater_summaries=summaries,
        single=single,
        average=average,
        one_way=table["ICC(1,1)"],
        case_variance=case_var,
        rater_variance=rater_var,
        residual_variance=residual_var,
        sem_single=sqrt(error),
        sem_average=sqrt(error / k),
        notes=tuple(notes),
        warnings=tuple(warnings),
    )


def _notes(
    single: IccEstimate,
    average: IccEstimate,
    case_var: float,
    rater_var: float,
    setup: ReliabilitySetup,
) -> list[str]:
    notes: list[str] = []
    for estimate in (single, average):
        if estimate.estimate is None:
            notes.append(
                f"{estimate.name} is not estimable from these data: the raters differ more "
                "than the cases, so the formula leaves its valid range. More cases are needed."
            )
        elif estimate.estimate < 0:
            notes.append(
                f"{estimate.name} is negative ({estimate.estimate:.3f}): raters disagree more "
                "than cases differ. This usually means a small sample or cases that barely "
                "differ."
            )
        elif estimate.lower is None:
            notes.append(
                f"No interval for {estimate.name}: "
                + (
                    "the raters agree exactly on every case, so there is no error variance "
                    "to estimate it from."
                    if estimate.estimate >= 1 - 1e-12
                    else "the F distribution has no finite bound for these data."
                )
            )
    if case_var < 0:
        notes.append("The case variance estimate was negative; it is shown as 0% of the total.")
    if setup.agreement == "absolute" and rater_var < 0:
        notes.append("The rater variance estimate was negative and is taken as 0 for the SEM.")
    return notes


class StatisticalReliabilityAnalyzer:
    def analyze(
        self, ratings: RatingSet, setup: ReliabilitySetup, *, confidence_level: float = 0.95
    ) -> ReliabilityResult:
        return analyze_reliability(ratings, setup, confidence_level=confidence_level)
