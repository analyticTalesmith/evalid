"""Two-way repeated-measures ANOVA, both factors within cases, with per-effect sphericity
corrections, the 2 x 2 difference in differences and simple effects (DR-0036)."""

from collections.abc import Sequence
from dataclasses import replace
from math import sqrt
from statistics import fmean

from evalid.domain.interaction import (
    EffectTest,
    InteractionContrast,
    InteractionResult,
    SimpleEffect,
    UntestedEffect,
)
from evalid.domain.results_table import CellMatrix, RepeatedSetup, ResultsTable
from evalid.statistics.distributions import f_tails
from evalid.statistics.repeated_measures import (
    holm_with_undefined,
    huynh_feldt_epsilon,
    paired_t,
)
from evalid.statistics.results_table import cell_matrix, condition_name

Cube = Sequence[Sequence[Sequence[float]]]
Vector = list[float]


def helmert(k: int) -> list[Vector]:
    """k - 1 orthonormal contrasts over k levels, each orthogonal to the constant."""
    contrasts: list[Vector] = []
    for j in range(1, k):
        raw = [1.0] * j + [-float(j)] + [0.0] * (k - j - 1)
        norm = sqrt(sum(value * value for value in raw))
        contrasts.append([value / norm for value in raw])
    return contrasts


def _kron(first: list[Vector], second: list[Vector]) -> list[Vector]:
    return [[x * y for x in u for y in v] for u in first for v in second]


def _effect(
    name: str, flat: list[Vector], contrasts: list[Vector], errors: float, case_ss: float
) -> tuple[EffectTest | UntestedEffect, float]:
    """Test one effect from its orthonormal contrasts; also return its error SS."""
    n, p = len(flat), len(contrasts)
    scores = [[sum(c * y for c, y in zip(contrast, row, strict=True)) for contrast in contrasts]
              for row in flat]  # fmt: skip
    means = [fmean(score[c] for score in scores) for c in range(p)]
    ss_effect = n * sum(m * m for m in means)
    covariance = [
        [sum((s[a] - means[a]) * (s[b] - means[b]) for s in scores) / (n - 1) for b in range(p)]
        for a in range(p)
    ]
    ss_error = (n - 1) * sum(covariance[c][c] for c in range(p))
    if ss_error <= 1e-12 * max(ss_effect, case_ss, 1e-300):
        return UntestedEffect(name), 0.0
    df1, df2 = p, p * (n - 1)
    statistic = (ss_effect / df1) / (ss_error / df2)
    trace = sum(covariance[c][c] for c in range(p))
    squares = sum(value * value for row in covariance for value in row)
    gg = min(1.0, trace * trace / (p * squares)) if squares > 0 else 1.0
    hf = huynh_feldt_epsilon(gg, n, p + 1)
    total_error = errors + case_ss
    return (
        EffectTest(
            name=name,
            statistic=statistic,
            df_numerator=df1,
            df_denominator=df2,
            p_value=f_tails(statistic, df1, df2)[1],
            gg_epsilon=gg,
            hf_epsilon=hf,
            p_gg=f_tails(statistic, df1 * gg, df2 * gg)[1],
            p_hf=f_tails(statistic, df1 * hf, df2 * hf)[1],
            generalized_eta_squared=ss_effect / (ss_effect + total_error),
        ),
        ss_error,
    )


def two_way_rm_anova(cube: Cube, names: tuple[str, str]) -> tuple[EffectTest | UntestedEffect, ...]:
    """cube[case][first level][second level]: the two main effects and the interaction."""
    a, b = len(cube[0]), len(cube[0][0])
    flat = [[value for row in case for value in row] for case in cube]
    grand = fmean(value for row in flat for value in row)
    case_ss = a * b * sum((fmean(row) - grand) ** 2 for row in flat)
    families = (
        (names[0], _kron(helmert(a), [[1 / sqrt(b)] * b])),
        (names[1], _kron([[1 / sqrt(a)] * a], helmert(b))),
        (f"{names[0]} x {names[1]}", _kron(helmert(a), helmert(b))),
    )
    # Generalized eta squared needs every effect's error SS, so compute errors first.
    error_ss: list[float] = []
    for name, contrasts in families:
        error_ss.append(_effect(name, flat, contrasts, 0.0, case_ss)[1])
    total = sum(error_ss)
    return tuple(_effect(name, flat, contrasts, total, case_ss)[0] for name, contrasts in families)


def analyze_interaction(table: ResultsTable, setup: RepeatedSetup) -> InteractionResult:
    if len(setup.factors) != 2:
        raise ValueError("The interaction analysis needs exactly two factors (DR-0036).")
    cells = cell_matrix(table, setup.factors)
    if setup.reference is not None:
        cells = _reference_first(cells, setup.reference, setup.factors[1])
    first, second = cells.levels
    a, b = len(first), len(second)
    cube = [[list(values[i * b : (i + 1) * b]) for i in range(a)] for values in cells.values]
    effects = two_way_rm_anova(cube, (setup.factors[0], setup.factors[1]))
    alpha = 1 - setup.confidence_level
    interaction = effects[2]
    detected = interaction.p_gg < alpha if isinstance(interaction, EffectTest) else None
    contrast = None
    simple: tuple[SimpleEffect, ...] = ()
    if b == 2:
        rows = [
            paired_t([case[i][1] - case[i][0] for case in cube], setup.confidence_level)
            for i in range(a)
        ]
        adjusted = holm_with_undefined([row[3] for row in rows])
        simple = tuple(
            SimpleEffect(level, row[0], row[1], row[2], row[3], p)
            for level, row, p in zip(first, rows, adjusted, strict=True)
        )
        if a == 2:
            did = [case[1][1] - case[1][0] - case[0][1] + case[0][0] for case in cube]
            mean, lower, upper, p = paired_t(did, setup.confidence_level)
            contrast = InteractionContrast(mean, lower, upper, len(did) - 1, p)
    means = tuple(tuple(fmean(case[i][j] for case in cube) for j in range(b)) for i in range(a))
    return InteractionResult(
        label=table.label,
        metric=table.metric,
        outcome=table.outcome,
        setup=setup,
        cells=cells,
        means=means,
        effects=effects,
        interaction_detected=detected,
        contrast=contrast,
        simple_effects=simple,
        notes=_notes(table, cells, setup, detected, effects),
    )


def _reference_first(cells: CellMatrix, reference: str, factor: str) -> CellMatrix:
    """Reorder the second factor's levels so that `reference` is the baseline."""
    first, second = cells.levels
    if reference not in second:
        raise ValueError(
            f"--reference {reference!r} is not a level of {factor!r} ({', '.join(second)}). "
            "With two factors, --reference names the baseline level of the second factor."
        )
    order = [second.index(reference)] + [j for j in range(len(second)) if second[j] != reference]
    b = len(second)
    index = [i * b + j for i in range(len(first)) for j in order]
    conditions = tuple(cells.conditions[k] for k in index)
    missing = dict(cells.missing_by_condition)
    return replace(
        cells,
        levels=(first, tuple(second[j] for j in order)),
        conditions=conditions,
        values=tuple(tuple(row[k] for k in index) for row in cells.values),
        missing_by_condition=tuple(
            (name, missing[name]) for name in (condition_name(c) for c in conditions)
            if name in missing
        ),
    )  # fmt: skip


def _notes(
    table: ResultsTable,
    cells: CellMatrix,
    setup: RepeatedSetup,
    detected: bool | None,
    effects: tuple[EffectTest | UntestedEffect, ...],
) -> tuple[str, ...]:
    first, second = setup.factors
    b = len(cells.levels[1])
    has_runs = cells.has_runs
    notes: list[str] = [
        f"The {effect.name} effect has no error variance: every case shows it identically, so "
        "its F test is undefined and no test is made. Check that the values are not copies of "
        "each other."
        for effect in effects
        if isinstance(effect, UntestedEffect)
    ]
    if detected:
        notes.append(
            f"The {first} x {second} interaction was detected: {second}'s effect differs "
            f"between levels of {first}. The main effects average over effects that differ; "
            f"read the simple effects of {second} at each level of {first} instead."
        )
    elif detected is not None:
        notes.append(
            f"No {first} x {second} interaction was detected. That is not evidence that "
            f"{second}'s effect is the same at every level of {first}; the interval of the "
            "difference in differences, where shown, says how much it could still differ."
        )
    if b != 2:
        notes.append(
            f"Simple effects are reported only when {second} has two levels; with more, run "
            f"`repeated-measures --factor {second}` at each level of {first}, and adjust."
        )
    if table.outcome == "pass-fail":
        notes.append(
            "Pass/fail outcomes are analysed as 0/1 values (a linear-probability model). The "
            "standard analysis, a logistic mixed model with a case random intercept, is not "
            "available yet; this F test is approximate, least reliable with few cases or pass "
            "rates near 0% or 100%. An interaction in percentage points also depends on the "
            "scale: near a ceiling, the same change in odds gives a smaller change in points "
            "(80% to 95% on one level, 90% to 99% on another), so an interaction here can be "
            "produced or hidden by a ceiling."
            + (" Each case's outcome is its share of runs passed." if has_runs else "")
        )
    elif has_runs:
        notes.append("Each case's runs under a condition were averaged before analysis.")
    if cells.run_range[0] != cells.run_range[1]:
        notes.append(
            f"Cells hold from {cells.run_range[0]} to {cells.run_range[1]} runs; each cell's "
            "mean counts equally, whatever its number of runs."
        )
    notes.append(
        "Each effect is tested against its own effect-by-case error. Greenhouse-Geisser "
        "p-values correct for non-sphericity and are the ones to read; an effect with 1 df "
        "needs no correction. Simple effects are Holm-adjusted across the levels of "
        f"{first}; intervals are not adjusted."
    )
    return tuple(notes)


class StatisticalInteractionAnalyzer:
    def analyze(self, table: ResultsTable, setup: RepeatedSetup) -> InteractionResult:
        return analyze_interaction(table, setup)
