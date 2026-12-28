"""Categorical outcomes compared across independent groups (US-34, DR-0028). Pure data."""

from dataclasses import dataclass, field
from typing import Literal

Method = Literal["chi-square", "Fisher-Freeman-Halton exact", "Fisher-Freeman-Halton Monte Carlo"]


@dataclass(frozen=True, slots=True)
class Observation:
    """One independent sampling unit's group and outcome; cluster if the file declares one."""

    unit_id: str
    group: str
    outcome: str
    cluster: str | None = None


@dataclass(frozen=True, slots=True)
class CategoricalData:
    label: str
    observations: tuple[Observation, ...]


@dataclass(frozen=True, slots=True)
class CategoricalSetup:
    groups: tuple[str, ...]  # the pre-specified comparison, in report order
    confidence_level: float = 0.95


@dataclass(frozen=True, slots=True)
class OutcomeShare:
    outcome: str
    count: int
    total: int
    share: float
    lower: float  # Wilson interval
    upper: float


@dataclass(frozen=True, slots=True)
class GroupSummary:
    name: str
    total: int
    shares: tuple[OutcomeShare, ...]


@dataclass(frozen=True, slots=True)
class Cell:
    observed: int
    expected: float
    adjusted_residual: float  # (O - E) / sqrt(E (1 - row share)(1 - column share))


@dataclass(frozen=True, slots=True)
class CategoricalResult:
    label: str
    setup: CategoricalSetup
    outcomes: tuple[str, ...]
    groups: tuple[GroupSummary, ...]
    cells: tuple[tuple[Cell, ...], ...]  # groups x outcomes
    units: int
    left_out: int  # units in groups outside the comparison
    method: Method
    statistic: float  # Pearson X^2, shown whichever test gives the p-value
    df: int
    p_value: float
    monte_carlo_se: float | None  # only for the Monte Carlo fallback
    sparse_cells: int  # expected counts below 5
    cells_total: int
    cramers_v: float
    # V's interval is two-sided at v_level = 1 - 2 alpha: each end is a one-sided bound at
    # 1 - alpha, so the lower end is above 0 exactly when the one-tailed chi-square test
    # rejects at alpha (Steiger 2004; DR-0028 amendment).
    v_level: float
    v_lower: float
    v_upper: float
    # X^2 is in the lower tail of its null distribution, so no noncentrality solves the
    # upper equation: the upper bound is the method's floor sqrt(df / (n (k - 1))).
    v_upper_is_floor: bool
    notes: tuple[str, ...] = field(default=())
    warnings: tuple[str, ...] = field(default=())
