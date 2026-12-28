"""Drift across scheduled runs of a fixed suite (US-46, DR-0049).

An individuals (XmR) chart with limits from the baseline's moving range, an EWMA chart with
exact time-varying limits, in-control average run lengths (Brook and Evans 1972 for the
EWMA), and Mann-Kendall's trend test with Hamed and Rao's (1998) correction for serial
correlation, with Sen's slope.
"""

from collections.abc import Sequence
from datetime import datetime
from math import isfinite, sqrt
from statistics import NormalDist, fmean, median

from evalid.domain.drift import (
    ChartedRun,
    DriftResult,
    DriftSeries,
    DriftSetup,
    Side,
    TrendTest,
    check_baseline_runs,
)
from evalid.statistics.distributions import normal_cdf

D2 = 1.128  # expected range of two standard normal values
SHEWHART_WIDTH = 3.0
FEW_BASELINE = 20
FEW_TREND_RUNS = 10
INFLATED_FACTOR = 1.5  # a correction this large next to a chart signal may reflect the shift
EWMA_STATES = 201  # Markov-chain states for the EWMA run length (odd: one sits on the center)
_NORMAL = NormalDist()
_SECONDS_PER_DAY = 86_400.0


def shewhart_arl(width: float = SHEWHART_WIDTH) -> float:
    """In-control average run length of a chart that alarms beyond center ± width·sigma."""
    return 1 / (2 * normal_cdf(-width))


def ewma_arl(smoothing: float, width: float, states: int = EWMA_STATES) -> float:
    """In-control average run length of an EWMA chart with steady-state limits, by Brook and
    Evans's Markov-chain approximation, starting at the center."""
    limit = width * sqrt(smoothing / (2 - smoothing))
    step = 2 * limit / states
    centers = [-limit + (i + 0.5) * step for i in range(states)]
    edges = [-limit + j * step for j in range(states + 1)]
    # (I - P) a = 1, where P[i][j] is the chance of moving from state i to state j.
    matrix: list[list[float]] = []
    for c in centers:
        carried = (1 - smoothing) * c
        cdf = [normal_cdf((edge - carried) / smoothing) for edge in edges]
        row = [-(cdf[j + 1] - cdf[j]) for j in range(states)]
        matrix.append(row)
    for i in range(states):
        matrix[i][i] += 1
    return _solve(matrix, [1.0] * states)[states // 2]


def xmr_limits(baseline: Sequence[float]) -> tuple[float, float, float]:
    """Center, moving range MR-bar and sigma = MR-bar / d2 of the baseline runs."""
    center = fmean(baseline)
    moving = fmean(abs(b - a) for a, b in zip(baseline, baseline[1:], strict=False))
    return center, moving, moving / D2


def ewma_path(
    values: Sequence[float], center: float, sigma: float, smoothing: float, width: float
) -> list[tuple[float, float, float]]:
    """Each run's EWMA and its exact time-varying lower and upper limits."""
    path: list[tuple[float, float, float]] = []
    z = center
    for i, value in enumerate(values, start=1):
        z = smoothing * value + (1 - smoothing) * z
        spread = (
            width * sigma * sqrt(smoothing / (2 - smoothing) * (1 - (1 - smoothing) ** (2 * i)))
        )
        path.append((z, center - spread, center + spread))
    return path


def mann_kendall(values: Sequence[float]) -> tuple[int, float]:
    """Mann-Kendall's S and its variance, corrected for ties."""
    n = len(values)
    s = sum(
        (values[j] > values[i]) - (values[j] < values[i])
        for i in range(n - 1)
        for j in range(i + 1, n)
    )
    ties: dict[float, int] = {}
    for value in values:
        ties[value] = ties.get(value, 0) + 1
    tied = sum(t * (t - 1) * (2 * t + 5) for t in ties.values())
    return s, (n * (n - 1) * (2 * n + 5) - tied) / 18


def sen_slope(times: Sequence[float], values: Sequence[float]) -> float:
    """The median of the slopes between every pair of runs at different times."""
    slopes = [
        (values[j] - values[i]) / (times[j] - times[i])
        for i in range(len(values) - 1)
        for j in range(i + 1, len(values))
        if times[j] != times[i]
    ]
    return median(slopes)


def rank_autocorrelations(values: Sequence[float]) -> list[float]:
    """Autocorrelations at lags 1 to n-1 of the ranks of values (average ranks for ties)."""
    ranks = _ranks(values)
    n = len(ranks)
    mean = fmean(ranks)
    deviations = [rank - mean for rank in ranks]
    total = sum(d * d for d in deviations)
    if total == 0:
        return [0.0] * (n - 1)
    return [
        sum(deviations[t] * deviations[t + k] for t in range(n - k)) / total for k in range(1, n)
    ]


def hamed_rao(values: Sequence[float]) -> tuple[float, tuple[int, ...]]:
    """Hamed and Rao's variance factor n/n* from the significant rank autocorrelations of the
    series detrended by Sen's slope per run, and the lags that were significant."""
    n = len(values)
    slope = sen_slope([float(i) for i in range(1, n + 1)], values)
    detrended = [value - slope * i for i, value in enumerate(values, start=1)]
    bound = _NORMAL.inv_cdf(0.975) / sqrt(n)
    lags: list[int] = []
    total = 0.0
    for k, r in enumerate(rank_autocorrelations(detrended), start=1):
        if abs(r) > bound:
            lags.append(k)
            total += (n - k) * (n - k - 1) * (n - k - 2) * r
    return 1 + 2 * total / (n * (n - 1) * (n - 2)), tuple(lags)


def _z(s: int, variance: float) -> float:
    """Mann-Kendall's z with the continuity correction."""
    corrected = s - 1 if s > 0 else s + 1 if s < 0 else 0
    return corrected / sqrt(variance)


def trend_test(times: Sequence[datetime], values: Sequence[float]) -> TrendTest:
    s, variance = mann_kendall(values)
    factor, lags = hamed_rao(values)
    z = p = uncorrected = None
    if variance > 0:
        uncorrected = 2 * normal_cdf(-abs(_z(s, variance)))
        if factor > 0:
            z = _z(s, variance * factor)
            p = 2 * normal_cdf(-abs(z))
    days = [(t - times[0]).total_seconds() / _SECONDS_PER_DAY for t in times]
    return TrendTest(
        len(values), s, variance, factor, lags, z, p, uncorrected, sen_slope(days, values)
    )


class StatisticalDriftAnalyzer:
    def analyze(self, series: DriftSeries, setup: DriftSetup) -> DriftResult:
        points = series.points
        base = setup.baseline_runs
        check_baseline_runs(base)
        if len(points) <= base:
            raise ValueError(
                f"The series has {len(points)} runs, so none comes after the {base} baseline "
                "runs to check for drift."
            )
        values = [point.value for point in points]
        center, moving, estimated = xmr_limits(values[:base])
        sigma = max(estimated, series.smallest_sigma)
        if not all(isfinite(x) for x in (center, moving, sigma)):
            raise ValueError(
                "The values are too large for the limits to be computed; rescale them (for "
                "example to a share between 0 and 1) and try again."
            )
        if sigma == 0:
            raise ValueError(
                "The baseline runs all have the same value, so there is no run-to-run noise "
                "to set limits from, and any change would raise an alarm. Compare two runs "
                "directly with `evalid compare` instead."
            )
        lower, upper = center - SHEWHART_WIDTH * sigma, center + SHEWHART_WIDTH * sigma
        entering = [min(max(v, lower), upper) for v in values] if setup.cap_ewma else values
        path = ewma_path(entering, center, sigma, setup.ewma_lambda, setup.ewma_width)
        runs = tuple(
            ChartedRun(
                point.run_at,
                point.value,
                i < base,
                _beyond(point.value, lower, upper),
                z,
                z_lower,
                z_upper,
                _beyond(z, z_lower, z_upper),
                point.unmeasured,
            )
            for i, (point, (z, z_lower, z_upper)) in enumerate(zip(points, path, strict=True))
        )
        trend = trend_test([point.run_at for point in points], values)
        notes, warnings = _notes(runs, trend, setup)
        return DriftResult(
            series.label,
            series.metric,
            setup,
            center,
            sigma,
            moving,
            lower,
            upper,
            shewhart_arl(),
            ewma_arl(setup.ewma_lambda, setup.ewma_width),
            runs,
            trend,
            tuple(notes),
            tuple(warnings),
            sigma_is_smallest=sigma > estimated,
        )


def _notes(
    runs: Sequence[ChartedRun], trend: TrendTest, setup: DriftSetup
) -> tuple[list[str], list[str]]:
    base = setup.baseline_runs
    notes = [
        f"The limits were estimated from {base} baseline runs. The stated run lengths assume "
        "exact limits and normal, independent run summaries. With estimated limits the "
        "actual time to a false alarm is spread widely and unevenly around them, more so the "
        "fewer the baseline runs (Jensen et al. 2006); pass rates near 0 or 1, or from few "
        "cases, are skewed and discrete, which also moves them.",
        "The run lengths are for one point beyond a limit. A point beyond a limit is a signal "
        "to check what changed (the model version, the provider, the suite), not a "
        "confirmed change.",
    ]
    warnings: list[str] = []
    if base < FEW_BASELINE:
        warnings.append(
            f"Only {base} baseline runs: the limits are rough, and false alarms may be much "
            "more or much less frequent than stated. Twenty or more baseline runs are usual."
        )
    unstable = [run for run in runs if run.baseline and run.xmr_beyond is not None]
    if unstable:
        dates = ", ".join(run.run_at.isoformat() for run in unstable)
        warnings.append(
            f"{len(unstable)} baseline run(s) lie beyond the baseline's own limits ({dates}). "
            "The baseline was not stable, so its limits may be too wide; consider a baseline "
            "period without them."
        )
    if trend.runs < FEW_TREND_RUNS:
        warnings.append(
            f"Only {trend.runs} runs: the trend test's normal approximation is weak below 10."
        )
    signalled = any(run.xmr_beyond or run.ewma_beyond for run in runs if not run.baseline)
    if signalled and trend.correction_factor > INFLATED_FACTOR and trend.uncorrected_p_value:
        notes.append(
            f"The serial-correlation factor ({trend.correction_factor:.2f}) may reflect the "
            "shift the charts found rather than autocorrelation: a step left in the detrended "
            "series looks like serial correlation, and correcting for it lowers the trend "
            "test's power against the step. Without the correction, Mann-Kendall's p is "
            f"{trend.uncorrected_p_value:.3g}, but that p is too small if the runs really are "
            "autocorrelated."
        )
    if trend.p_value is None:
        notes.append(
            "No trend p-value: the serial-correlation correction factor is not positive, so "
            "the corrected variance is undefined."
        )
    return notes, warnings


def _beyond(value: float, lower: float, upper: float) -> Side | None:
    return "above" if value > upper else "below" if value < lower else None


def _ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def _solve(matrix: list[list[float]], right: list[float]) -> list[float]:
    """Solve a dense linear system by Gaussian elimination with partial pivoting."""
    n = len(right)
    a = [row[:] + [right[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        a[col], a[pivot] = a[pivot], a[col]
        lead = a[col][col]
        for r in range(col + 1, n):
            factor = a[r][col] / lead
            if factor:
                row, top = a[r], a[col]
                for c in range(col, n + 1):
                    row[c] -= factor * top[c]
    solution = [0.0] * n
    for r in range(n - 1, -1, -1):
        solution[r] = (a[r][n] - sum(a[r][c] * solution[c] for c in range(r + 1, n))) / a[r][r]
    return solution
