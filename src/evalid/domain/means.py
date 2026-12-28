"""A continuous outcome compared between two groups (US-35, DR-0029)."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.interpretation import Better

Design = Literal["paired", "independent"]
Method = Literal["paired t-test", "Welch's t-test"]
PromptfooMetric = Literal["score", "latency", "cost"]


@dataclass(frozen=True, slots=True)
class Measurement:
    """One value of the metric for one unit in one group (a case in one run, when paired)."""

    unit_id: str
    group: str
    value: float
    cluster: str | None = None


@dataclass(frozen=True, slots=True)
class MeasurementData:
    label: str
    metric: str
    measurements: tuple[Measurement, ...]
    # Rows the reader left out, by reason, e.g. ("error rows", 2).
    left_out: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True, slots=True)
class MeanSetup:
    """groups: (first, second); the difference is second - first."""

    groups: tuple[str, str]
    design: Design
    confidence_level: float = 0.95
    # Promptfoo --repeat rows of one case are averaged; a CSV's repeats are refused.
    average_repeats: bool = False
    # For the plain-language reading (US-37): which direction is better, and the largest
    # loss that would not matter, in the metric's units; both declared before the run.
    better: Better | None = None
    margin: float | None = None


@dataclass(frozen=True, slots=True)
class GroupSummary:
    name: str
    n: int
    mean: float
    sd: float
    median: float
    lower: float
    upper: float


@dataclass(frozen=True, slots=True)
class MeanResult:
    label: str
    metric: str
    setup: MeanSetup
    method: Method
    groups: tuple[GroupSummary, GroupSummary]
    # Pairs when paired; n1 + n2 when independent.
    units: int
    difference: float
    lower: float
    upper: float
    standard_error: float
    statistic: float
    df: float
    p_value: float
    # SD of the differences (paired) or pooled SD (independent): the effect's standardiser.
    standardiser: float
    cohens_d: float
    hedges_g: float
    g_lower: float
    g_upper: float
    left_out: tuple[tuple[str, int], ...]
    repeats_averaged: int
    notes: tuple[str, ...]
    warnings: tuple[str, ...]
