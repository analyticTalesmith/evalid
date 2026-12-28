"""Subgroup disparity records and results (US-43, DR-0009)."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.analysis import DifferenceInterval, RatioInterval, WilsonInterval
from evalid.domain.evaluation import ResultStatus

ScreenStatus = Literal[
    "below_four_fifths", "cleared", "not_cleared", "under_powered", "not_applicable"
]


@dataclass(frozen=True, slots=True)
class SubgroupCase:
    case_id: str
    subgroup: str | None
    status: ResultStatus


@dataclass(frozen=True, slots=True)
class SubgroupRun:
    label: str
    attribute: str
    cases: tuple[SubgroupCase, ...]


@dataclass(frozen=True, slots=True)
class SubgroupSummary:
    name: str
    cases: int
    errors: int
    pass_rate: WilsonInterval


@dataclass(frozen=True, slots=True)
class SubgroupComparison:
    """One subgroup against the reference group; the groups are independent."""

    name: str
    summary: SubgroupSummary
    difference: DifferenceInterval
    ratio_estimate: float | None
    ratio: RatioInterval | None
    p_value: float
    adjusted_p_value: float
    screen: ScreenStatus
    explanation: str


@dataclass(frozen=True, slots=True)
class DisparityResult:
    label: str
    attribute: str
    reference: SubgroupSummary
    comparisons: tuple[SubgroupComparison, ...]
    unlabelled_cases: int
    adjustment: str
    confidence_level: float
