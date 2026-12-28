"""Counterfactual fairness records and results (US-42, DR-0008)."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.analysis import DifferenceInterval, McNemarResult, WilsonInterval
from evalid.domain.evaluation import ResultStatus

EquivalenceVerdict = Literal["within_margin", "beyond_margin", "inconclusive"]


@dataclass(frozen=True, slots=True)
class VariantCase:
    """One variant of a base case, differing from its siblings only in the declared attribute."""

    base_case_id: str
    variant: str
    status: ResultStatus


@dataclass(frozen=True, slots=True)
class CounterfactualRun:
    label: str
    attribute: str
    cases: tuple[VariantCase, ...]
    other_attributes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class VariantComparison:
    """One variant against the reference, on bases where both ran without error."""

    variant: str
    pairs: int
    both_pass: int
    reference_only_pass: int
    variant_only_pass: int
    neither_pass: int
    excluded_error_pairs: int
    missing_pairs: int
    flip_rate: WilsonInterval
    difference: DifferenceInterval
    mcnemar: McNemarResult
    adjusted_p_value: float
    verdict: EquivalenceVerdict | None
    explanation: str


@dataclass(frozen=True, slots=True)
class CounterfactualResult:
    label: str
    attribute: str
    reference: str
    reference_cases: int
    variants: tuple[VariantComparison, ...]
    adjustment: str
    margin: float | None
    confidence_level: float
    other_attributes: tuple[str, ...] = ()
