"""Run-to-run repeatability of one configuration (US-45, DR-0048)."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.analysis import WilsonInterval

Scale = Literal["nominal", "numeric"]


@dataclass(frozen=True, slots=True)
class CaseRuns:
    """One case's outcomes across its runs: labels for a nominal scale, values for numeric."""

    case_id: str
    labels: tuple[str, ...] = ()
    values: tuple[float, ...] = ()


@dataclass(frozen=True, slots=True)
class RepeatedRuns:
    label: str
    metric: str
    scale: Scale
    cases: tuple[CaseRuns, ...]
    left_out: tuple[tuple[str, int], ...]
    """Runs read but not analyzed, by reason (for example errored runs of a numeric metric)."""


@dataclass(frozen=True, slots=True)
class RepeatabilitySetup:
    confidence_level: float = 0.95
    target_se: float | None = None
    """For a numeric metric: the standard error of a case mean to plan the runs for."""
    bootstrap_iterations: int = 10_000
    seed: int = 0


@dataclass(frozen=True, slots=True)
class OutcomeCount:
    label: str
    count: int


@dataclass(frozen=True, slots=True)
class UnstableCase:
    case_id: str
    counts: tuple[OutcomeCount, ...]
    """How many runs gave each outcome, most frequent first."""


@dataclass(frozen=True, slots=True)
class NominalRepeatability:
    runs_per_case: int
    cases: int
    outcomes: tuple[OutcomeCount, ...]
    """Every run's outcome, pooled over cases."""
    all_agree: WilsonInterval
    """Cases whose runs all gave one outcome."""
    kappa: float | None
    """Fleiss' kappa across runs; None when every run gave one and the same outcome."""
    kappa_lower: float | None
    kappa_upper: float | None
    interval_method: str
    undefined_resamples: int
    unstable: tuple[UnstableCase, ...]


@dataclass(frozen=True, slots=True)
class NumericRepeatability:
    cases: int
    values: int
    single_run_cases: int
    within_sd: float
    """sw = sqrt(MSW): the run-to-run standard deviation within a case, in the metric's units."""
    within_sd_lower: float
    within_sd_upper: float
    within_df: int
    between_ms: float
    within_ms: float
    n0: float
    """Searle's average runs per case; the runs per case when every case has the same."""
    icc: float | None
    icc_lower: float | None
    icc_upper: float | None
    f_value: float | None
    coefficient: float
    """Repeatability coefficient, 1.96 * sqrt(2) * sw (Bland and Altman 1996)."""
    coefficient_lower: float
    coefficient_upper: float
    runs_needed: int | None
    runs_needed_upper: int | None
    pairs: int
    """Pairs of runs within a case."""
    pairs_inside: int
    """Of those, pairs whose difference is smaller than the repeatability coefficient."""
    largest_case: str | None
    """The case contributing most to the within-case sum of squares; None when it is 0."""
    largest_share: float
    """That case's share of the within-case sum of squares."""


@dataclass(frozen=True, slots=True)
class RepeatabilityResult:
    label: str
    metric: str
    scale: Scale
    setup: RepeatabilitySetup
    nominal: NominalRepeatability | None
    numeric: NumericRepeatability | None
    left_out: tuple[tuple[str, int], ...]
    notes: tuple[str, ...]
    warnings: tuple[str, ...]
