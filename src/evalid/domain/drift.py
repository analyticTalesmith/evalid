"""Drift across scheduled runs of a fixed suite (US-46, DR-0049)."""

import itertools
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Side = Literal["above", "below"]
AlertSide = Literal["below", "above", "either"]
AlertStatus = Literal["quiet", "alert"]
MIN_BASELINE = 8


@dataclass(frozen=True, slots=True)
class RunPoint:
    run_at: datetime
    """Timezone-aware."""
    value: float
    unmeasured: int = 0
    """Cases the value leaves out."""


@dataclass(frozen=True, slots=True)
class DriftSeries:
    label: str
    metric: str
    points: tuple[RunPoint, ...]
    """In time order."""
    smallest_sigma: float = 0
    """The least run-to-run spread to assume: for a pass rate, one case (DR-0058)."""


@dataclass(frozen=True, slots=True)
class DriftSetup:
    baseline_runs: int
    ewma_lambda: float = 0.2
    ewma_width: float = 3.0
    confidence_level: float = 0.95
    cap_ewma: bool = False
    """Cap each run at the XmR limits before it enters the EWMA, so one extreme run can't
    keep it beyond its limits afterwards (DR-0058)."""


@dataclass(frozen=True, slots=True)
class ChartedRun:
    run_at: datetime
    value: float
    baseline: bool
    xmr_beyond: Side | None
    ewma: float
    ewma_lower: float
    ewma_upper: float
    ewma_beyond: Side | None
    unmeasured: int = 0


@dataclass(frozen=True, slots=True)
class TrendTest:
    runs: int
    statistic: int
    """Mann-Kendall's S."""
    variance: float
    """Var(S) corrected for ties."""
    correction_factor: float
    """Hamed and Rao's n/n*; 1 when no rank autocorrelation is significant."""
    significant_lags: tuple[int, ...]
    z: float | None
    p_value: float | None
    """Two-sided, with the corrected variance; None when the factor is not positive."""
    uncorrected_p_value: float | None
    """Two-sided, with the tie-corrected variance alone; None when that variance is 0."""
    sen_slope_per_day: float


@dataclass(frozen=True, slots=True)
class DriftAlert:
    on: AlertSide
    status: AlertStatus
    reason: str


@dataclass(frozen=True, slots=True)
class DriftResult:
    label: str
    metric: str
    setup: DriftSetup
    center: float
    sigma: float
    """MR-bar / d2 from the baseline runs, or the series' smallest sigma if that is larger."""
    moving_range: float
    xmr_lower: float
    xmr_upper: float
    xmr_arl: float
    ewma_arl: float
    runs: tuple[ChartedRun, ...]
    trend: TrendTest
    notes: tuple[str, ...]
    warnings: tuple[str, ...]
    alert: DriftAlert | None = None
    """None unless an alert was asked for."""
    sigma_is_smallest: bool = False


@dataclass(frozen=True, slots=True)
class DriftPending:
    """A series that can't be charted yet, or whose baseline never varied (DR-0058)."""

    label: str
    metric: str
    runs: int
    baseline_runs: int
    status: Literal["collecting", "quiet", "alert"]
    message: str


def check_baseline_runs(count: int) -> None:
    if count < MIN_BASELINE:
        raise ValueError(
            f"The baseline needs at least {MIN_BASELINE} runs to estimate the run-to-run "
            f"spread from their moving range; --baseline-runs is {count}."
        )


def latest_run_alert(result: DriftResult, on: AlertSide) -> DriftAlert:
    """Whether the latest run is beyond a limit of either chart on the side that matters.
    Earlier signals and the trend test never alert (DR-0058)."""
    latest = result.runs[-1]
    charts = _signals(latest, on)
    when = latest.run_at.isoformat()
    if not charts:
        side = "either side" if on == "either" else on
        return DriftAlert(
            on, "quiet", f"The latest run ({when}) has no signal ({side}).{_left_out(latest)}"
        )
    checked = reversed(result.runs[result.setup.baseline_runs :])
    *_, first = itertools.takewhile(lambda run: _signals(run, on), checked)
    since = "" if first is latest else f" The first signal was at {first.run_at.isoformat()}."
    return DriftAlert(
        on,
        "alert",
        f"The latest run ({when}) is {' and '.join(charts)}: {result.metric} {latest.value:.4g}, "
        f"against a baseline mean of {result.center:.4g}.{since}{_left_out(latest)}",
    )


def pending(series: DriftSeries, setup: DriftSetup, on: AlertSide | None) -> DriftPending | None:
    """What to say about a series that can't be charted, or None if it can."""
    base = setup.baseline_runs
    values = [point.value for point in series.points]

    def found(status: Literal["collecting", "quiet", "alert"], message: str) -> DriftPending:
        return DriftPending(series.label, series.metric, len(values), base, status, message)

    if len(values) <= base:
        return found(
            "collecting",
            f"Collecting the baseline: {len(values)} of {base} runs. Nothing is checked until "
            "there is a run after them.",
        )
    if on is None or series.smallest_sigma > 0 or len(set(values[:base])) > 1:
        return None
    usual, latest = values[0], values[-1]
    same = f"The {base} baseline runs all have the same value ({usual:.4g})"
    side = "below" if latest < usual else "above"
    if latest == usual or on not in (side, "either"):
        text = "has it too" if latest == usual else f"is {side} it, at {latest:.4g}"
        return found("quiet", f"{same}, so there are no limits to chart. The latest run {text}.")
    return found(
        "alert",
        f"{same}, and the latest run ({series.points[-1].run_at.isoformat()}) is {side} it, at "
        f"{latest:.4g}. With no run-to-run noise in the baseline there are no limits, so any "
        "difference alerts.",
    )


def _left_out(run: ChartedRun) -> str:
    return f" {run.unmeasured} of its cases weren't measured." if run.unmeasured else ""


def _signals(run: ChartedRun, on: AlertSide) -> list[str]:
    beyond = (("XmR", run.xmr_beyond), ("EWMA", run.ewma_beyond))
    return [f"{side} the {name} limits" for name, side in beyond if side and on in (side, "either")]
