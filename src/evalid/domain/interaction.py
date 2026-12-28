"""Two crossed within-case factors and their interaction (DR-0036)."""

from dataclasses import dataclass

from evalid.domain.results_table import CellMatrix, OutcomeKind, RepeatedSetup


@dataclass(frozen=True, slots=True)
class EffectTest:
    """One effect of a repeated-measures ANOVA, tested against its effect-by-case error."""

    name: str
    statistic: float
    df_numerator: float
    df_denominator: float
    p_value: float
    gg_epsilon: float
    hf_epsilon: float
    p_gg: float
    p_hf: float
    generalized_eta_squared: float


@dataclass(frozen=True, slots=True)
class UntestedEffect:
    """An effect with no effect-by-case error: every case shows it identically, so no F."""

    name: str


@dataclass(frozen=True, slots=True)
class InteractionContrast:
    """The 2 x 2 interaction as each case's difference in differences."""

    estimate: float
    lower: float
    upper: float
    df: int
    p_value: float | None
    """None when every case's difference in differences is the same."""


@dataclass(frozen=True, slots=True)
class SimpleEffect:
    """The second factor's effect (second level minus first) at one level of the first."""

    level: str
    difference: float
    lower: float
    upper: float
    p_value: float | None
    adjusted_p: float | None


@dataclass(frozen=True, slots=True)
class InteractionResult:
    label: str
    metric: str
    outcome: OutcomeKind
    setup: RepeatedSetup
    cells: CellMatrix
    means: tuple[tuple[float, ...], ...]
    """Cell means: rows are the first factor's levels, columns the second's."""
    effects: tuple[EffectTest | UntestedEffect, ...]
    """The first factor, the second, and their interaction, in that order."""
    interaction_detected: bool | None
    """None when the interaction could not be tested."""
    contrast: InteractionContrast | None
    simple_effects: tuple[SimpleEffect, ...]
    notes: tuple[str, ...]
