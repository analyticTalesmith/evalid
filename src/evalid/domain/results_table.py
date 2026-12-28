"""A long-format results table with declared within-case factors (DR-0034), and the
records of a repeated-measures comparison read from it (DR-0035)."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.interpretation import Better

OutcomeKind = Literal["pass-fail", "number"]


@dataclass(frozen=True, slots=True)
class Observation:
    """One outcome of one case under one condition; pass is 1.0 and fail 0.0."""

    case_id: str
    levels: tuple[str, ...]
    """The level of each factor, in the order of `ResultsTable.factors`."""
    run: str | None
    value: float


@dataclass(frozen=True, slots=True)
class RunSource:
    """What produced one provider's rows in one export: the record of what ran (US-20,
    DR-0050). Only fields that are safe to show are kept; provider settings are never copied
    whole, because they can hold credentials."""

    file: str
    provider: str
    """The provider's level name in the table: its label, else its id."""
    provider_id: str | None
    """None when the id is a path, URL or command, which is not echoed."""
    temperature: float | None
    seed: int | None
    tool_version: str | None
    evaluated_at: str | None
    rows: int
    cached_rows: int
    """Responses served from the runner's cache, possibly by an earlier model version."""


@dataclass(frozen=True, slots=True)
class ResultsTable:
    label: str
    factors: tuple[str, ...]
    outcome: OutcomeKind
    metric: str
    observations: tuple[Observation, ...]
    left_out: tuple[tuple[str, int], ...] = ()
    sources: tuple[RunSource, ...] = ()


@dataclass(frozen=True, slots=True)
class CellMatrix:
    """Complete cases by conditions: each cell the case's outcome, averaged over runs."""

    factors: tuple[str, ...]
    levels: tuple[tuple[str, ...], ...]
    """Each factor's levels, in order of first appearance."""
    conditions: tuple[tuple[str, ...], ...]
    """Every combination of levels, the first factor varying slowest."""
    cases: tuple[str, ...]
    values: tuple[tuple[float, ...], ...]
    has_runs: bool
    """Some analysed cell averages more than one run."""
    run_range: tuple[int, int]
    """Fewest and most runs in one analysed cell."""
    missing_by_condition: tuple[tuple[str, int], ...]
    left_out: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class RepeatedSetup:
    factors: tuple[str, ...]
    reference: str | None
    confidence_level: float = 0.95
    better: Better | None = None
    """Which direction of the outcome is better, for the plain-language reading (US-37)."""
    margin: float | None = None
    """The largest loss that would not matter, in the outcome's units, declared in advance."""


@dataclass(frozen=True, slots=True)
class ConditionSummary:
    name: str
    mean: float
    lower: float
    upper: float
    median: float


@dataclass(frozen=True, slots=True)
class CochranResult:
    statistic: float
    df: int
    p_value: float
    effect_size: float
    """Serlin, Carr and Marascuilo's eta squared for Q: Q / (n (k - 1))."""


@dataclass(frozen=True, slots=True)
class AnovaRmResult:
    statistic: float
    df_numerator: float
    df_denominator: float
    p_value: float
    gg_epsilon: float
    hf_epsilon: float
    p_gg: float
    p_hf: float
    generalized_eta_squared: float
    partial_eta_squared: float


@dataclass(frozen=True, slots=True)
class FriedmanResult:
    statistic: float
    df: int
    p_value: float
    kendall_w: float


@dataclass(frozen=True, slots=True)
class PairwiseComparison:
    first: str
    second: str
    difference: float
    """Second minus first: a pass-rate difference, or a mean difference."""
    lower: float
    upper: float
    p_value: float | None
    """None when the test is undefined: every case's difference is the same."""
    adjusted_p: float | None
    method: str


@dataclass(frozen=True, slots=True)
class RepeatedResult:
    label: str
    metric: str
    outcome: OutcomeKind
    setup: RepeatedSetup
    cells: CellMatrix
    method: Literal["cochran", "anova"]
    conditions: tuple[ConditionSummary, ...]
    cochran: CochranResult | None
    anova: AnovaRmResult | None
    friedman: FriedmanResult | None
    pairwise: tuple[PairwiseComparison, ...]
    notes: tuple[str, ...]


def condition_name(condition: tuple[str, ...]) -> str:
    return " / ".join(condition)


def check_undeclared(
    name: str,
    rows: list[tuple[str, tuple[str, ...], str]],
    source: str,
) -> None:
    """Refuse an undeclared column that varies within one case and condition (DR-0034).

    `rows` holds (case_id, condition, value of the column). A column constant within each
    case and condition describes the case or renames a level, and cannot pool results.
    """
    seen: dict[tuple[str, tuple[str, ...]], set[str]] = {}
    for case_id, condition, value in rows:
        values = seen.setdefault((case_id, condition), set())
        values.add(value)
        if len(values) > 1:
            shown = ", ".join(repr(v) for v in sorted(values)[:3])
            raise ValueError(
                f"{name!r} in {source} takes {len(values)} values ({shown}) for case "
                f"{case_id!r} under {condition_name(condition) or 'the one condition'}, but is "
                f"not a declared factor, so those results would be pooled (DR-0034). Declare it "
                f"with --factor {name} if every case ran under each of its values, or filter "
                "the input to one value."
            )


def detection(adjusted_p: float | None, alpha: float) -> str:
    """The result of one adjusted test in the glossary's words (docs/terminology.md)."""
    if adjusted_p is None:
        return "test undefined: every case differs by the same amount"
    return "difference detected" if adjusted_p < alpha else "no difference detected"


def p_text(p: float | None) -> str:
    return "undefined" if p is None else f"{p:.3g}"
