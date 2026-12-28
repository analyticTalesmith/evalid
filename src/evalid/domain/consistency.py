"""Is an asset's effect consistent across models? (US-47, DR-0051)"""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.results_table import OutcomeKind, RunSource

Design = Literal["same cases", "different cases"]


@dataclass(frozen=True, slots=True)
class ConsistencySetup:
    model_factor: str
    asset_factor: str
    reference: str
    confidence_level: float = 0.95


@dataclass(frozen=True, slots=True)
class ModelEffect:
    """The asset's effect on one model: with the asset minus without, over that model's cases."""

    model: str
    cases: int
    difference: float
    lower: float
    upper: float
    variance: float
    """The squared standard error of the difference."""
    p_value: float | None
    adjusted_p: float | None


@dataclass(frozen=True, slots=True)
class InteractionTest:
    method: str
    statistic: float
    df_numerator: float
    df_denominator: float | None
    """None for a chi-square test."""
    p_value: float
    epsilon: float | None
    """Greenhouse-Geisser epsilon for the same-cases design."""


@dataclass(frozen=True, slots=True)
class Heterogeneity:
    """Between-model spread of the asset's true effect, corrected for sampling error."""

    q: float
    df: int
    p_value: float
    tau2: float
    tau2_lower: float
    tau2_upper: float
    i2: float | None
    i2_lower: float | None
    i2_upper: float | None
    typical_variance: float
    interval: str = "Q-profile (Viechtbauer 2007)"
    """How the tau squared interval was found."""


@dataclass(frozen=True, slots=True)
class QualitativeTest:
    """Whether the asset's effect changes sign across models."""

    method: str
    statistic: float | None
    p_value: float
    positive: tuple[str, ...]
    """Models whose estimated effect is above zero."""
    negative: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ConsistencyResult:
    label: str
    metric: str
    outcome: OutcomeKind
    setup: ConsistencySetup
    design: Design
    asset_level: str
    effects: tuple[ModelEffect, ...]
    interaction: InteractionTest
    heterogeneity: Heterogeneity
    qualitative: QualitativeTest
    left_out: tuple[tuple[str, int], ...]
    notes: tuple[str, ...]
    warnings: tuple[str, ...]
    sources: tuple[RunSource, ...] = ()
    """What ran, when read from a runner's export (DR-0050)."""
