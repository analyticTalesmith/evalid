"""Is an asset's effect consistent across models? (US-47, DR-0051)

Per-model effects with paired t intervals; the asset x model interaction (DR-0036's two-way
repeated-measures ANOVA on shared cases, Cochran's Q on separate ones); the between-model
standard deviation of the effect by DerSimonian and Laird (1986) with Viechtbauer's (2007)
Q-profile interval; and a test for a change of sign (Gail and Simon 1985 on separate cases, a
Bonferroni intersection-union test on shared ones).
"""

from collections.abc import Sequence
from dataclasses import replace
from math import comb, sqrt
from statistics import fmean

from evalid.domain.consistency import (
    ConsistencyResult,
    ConsistencySetup,
    Design,
    Heterogeneity,
    InteractionTest,
    ModelEffect,
    QualitativeTest,
)
from evalid.domain.interaction import UntestedEffect
from evalid.domain.results_table import Observation, ResultsTable
from evalid.statistics.distributions import (
    chi2_quantile,
    chi2_survival,
    f_quantile,
    f_tails,
    t_two_sided_p,
)
from evalid.statistics.interaction import two_way_rm_anova
from evalid.statistics.repeated_measures import holm_with_undefined, paired_t
from evalid.statistics.results_table import cell_matrix

MIN_MODELS = 3
MIN_SHARED_CASES = 3
FEW_CASES_PER_MODEL = 20
MAX_MAGNITUDE = 1e150
"""Larger outcomes would overflow when squared."""


def dersimonian_laird(estimates: Sequence[float], variances: Sequence[float]) -> Heterogeneity:
    """Cochran's Q, DerSimonian-Laird tau squared, I squared and the typical variance; the
    tau squared and I squared intervals are filled in by `with_intervals`."""
    weights = [1 / v for v in variances]
    total = sum(weights)
    mean = sum(w * y for w, y in zip(weights, estimates, strict=True)) / total
    q = sum(w * (y - mean) ** 2 for w, y in zip(weights, estimates, strict=True))
    df = len(estimates) - 1
    squares = sum(w * w for w in weights)
    tau2 = max(0.0, (q - df) / (total - squares / total))
    typical = df / (total - squares / total)
    return Heterogeneity(
        q=q,
        df=df,
        p_value=chi2_survival(q, df),
        tau2=tau2,
        tau2_lower=0.0,
        tau2_upper=0.0,
        i2=max(0.0, (q - df) / q) if q > 0 else 0.0,
        i2_lower=None,
        i2_upper=None,
        typical_variance=typical,
    )


def generalized_q(estimates: Sequence[float], variances: Sequence[float], tau2: float) -> float:
    weights = [1 / (v + tau2) for v in variances]
    mean = sum(w * y for w, y in zip(weights, estimates, strict=True)) / sum(weights)
    return sum(w * (y - mean) ** 2 for w, y in zip(weights, estimates, strict=True))


def q_profile(
    estimates: Sequence[float], variances: Sequence[float], confidence: float
) -> tuple[float, float]:
    """Viechtbauer's (2007) Q-profile interval for tau squared."""
    df = len(estimates) - 1
    alpha = 1 - confidence
    return (
        _solve_q(estimates, variances, chi2_quantile(1 - alpha / 2, df)),
        _solve_q(estimates, variances, chi2_quantile(alpha / 2, df)),
    )


def _solve_q(estimates: Sequence[float], variances: Sequence[float], target: float) -> float:
    """The tau squared where the generalized Q (decreasing in tau squared) equals target."""
    if generalized_q(estimates, variances, 0.0) <= target:
        return 0.0
    low, high = 0.0, max(max(variances), 1e-12)
    while generalized_q(estimates, variances, high) > target:
        low, high = high, high * 2
    for _ in range(200):
        middle = (low + high) / 2
        if generalized_q(estimates, variances, middle) > target:
            low = middle
        else:
            high = middle
        if high - low <= 1e-15 * max(high, 1e-300):
            break
    return (low + high) / 2


def with_intervals(
    found: Heterogeneity,
    estimates: Sequence[float],
    variances: Sequence[float],
    confidence: float,
    i2: bool,
) -> Heterogeneity:
    lower, upper = q_profile(estimates, variances, confidence)
    s2 = found.typical_variance
    return Heterogeneity(
        found.q,
        found.df,
        found.p_value,
        found.tau2,
        lower,
        upper,
        found.i2 if i2 else None,
        lower / (lower + s2) if i2 else None,
        upper / (upper + s2) if i2 else None,
        s2,
    )


def gail_simon_p(statistic: float, k: int) -> float:
    """P(min(Q+, Q-) > statistic) when no effect changes sign: the sum over h = 1..k-1 of
    Binomial(h; k - 1, 1/2) times P(chi-square_h > statistic) (Gail and Simon 1985)."""
    return sum(comb(k - 1, h) * 0.5 ** (k - 1) * chi2_survival(statistic, h) for h in range(1, k))


def gail_simon_critical(k: int, alpha: float) -> float:
    low, high = 0.0, 100.0
    for _ in range(200):
        middle = (low + high) / 2
        if gail_simon_p(middle, k) > alpha:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def gail_simon(
    estimates: Sequence[float], errors: Sequence[float]
) -> tuple[float, float, float, float]:
    """(Q+, Q-, min(Q+, Q-), p): Q- sums the squared z of positive effects, Q+ of negative."""
    z2 = [(y / s) ** 2 for y, s in zip(estimates, errors, strict=True)]
    q_minus = sum(z for z, y in zip(z2, estimates, strict=True) if y > 0)
    q_plus = sum(z for z, y in zip(z2, estimates, strict=True) if y < 0)
    statistic = min(q_plus, q_minus)
    return q_plus, q_minus, statistic, min(1.0, gail_simon_p(statistic, len(estimates)))


def same_case_heterogeneity(
    differences: Sequence[Sequence[float]], confidence: float, epsilon: float
) -> Heterogeneity:
    """Tau squared on a cases x models table of differences, with every model's sampling
    variance MS_error / n from the table's residual: tau squared is (MS_model - MS_error) / n
    and Q is (k - 1) times the interaction F. The interval is the balanced random-effects
    one on F, scaled by MS_error / n. Under sphericity and with the unadjusted degrees of
    freedom it is exact for n tau squared / sigma squared; with Greenhouse-Geisser-adjusted
    degrees of freedom, as here, and scaled by an estimated MS_error, it is approximate
    (DR-0051)."""
    n, k = len(differences), len(differences[0])
    means = [fmean(row[j] for row in differences) for j in range(k)]
    grand = fmean(means)
    case_means = [fmean(row) for row in differences]
    residual = sum(
        (row[j] - means[j] - case_means[i] + grand) ** 2
        for i, row in enumerate(differences)
        for j in range(k)
    )
    ms_error = residual / ((k - 1) * (n - 1))
    found = dersimonian_laird(means, [ms_error / n] * k)
    statistic = found.q / (k - 1)
    df1, df2 = epsilon * (k - 1), epsilon * (k - 1) * (n - 1)
    alpha = 1 - confidence
    scale = ms_error / n
    return Heterogeneity(
        found.q,
        found.df,
        f_tails(statistic, df1, df2)[1],
        found.tau2,
        max(0.0, statistic / f_quantile(1 - alpha / 2, df1, df2) - 1) * scale,
        max(0.0, statistic / f_quantile(alpha / 2, df1, df2) - 1) * scale,
        None,
        None,
        None,
        scale,
        "F-based (balanced random effects, Greenhouse-Geisser degrees of freedom)",
    )


class StatisticalConsistencyAnalyzer:
    def analyze(self, table: ResultsTable, setup: ConsistencySetup) -> ConsistencyResult:
        """Analyze the outcomes divided by their largest size, then restore the units:
        every statistic here is scale-equivariant, and very large or very small outcomes
        would otherwise overflow or underflow."""
        if any(abs(o.value) > MAX_MAGNITUDE for o in table.observations):
            raise ValueError(f"Outcomes larger than {MAX_MAGNITUDE:g} in size are not supported.")
        scale = max((abs(o.value) for o in table.observations), default=0.0) or 1.0
        scaled = replace(
            table,
            observations=tuple(replace(o, value=o.value / scale) for o in table.observations),
        )
        return _rescale(self._analyze(scaled, setup), scale)

    def _analyze(self, table: ResultsTable, setup: ConsistencySetup) -> ConsistencyResult:
        model_at, asset_at = _positions(table, setup)
        models = _levels(table, model_at)
        if len(models) < MIN_MODELS:
            raise ValueError(
                f"The consistency test needs at least {MIN_MODELS} models; this data has "
                f"{len(models)}. With two, use the interaction analysis: evalid "
                f"repeated-measures --factor {setup.model_factor} --factor {setup.asset_factor} "
                f"--reference {setup.reference} (DR-0036)."
            )
        assets = _levels(table, asset_at)
        if setup.reference not in assets:
            raise ValueError(
                f"--reference {setup.reference!r} is not a level of {setup.asset_factor!r}; its "
                f"levels are {', '.join(assets)}."
            )
        if len(assets) != 2:
            raise ValueError(
                f"{setup.asset_factor!r} must have exactly two levels, with and without the "
                f"asset; it has {len(assets)} ({', '.join(assets)}). Compare more variants "
                "with evalid repeated-measures and two factors."
            )
        asset = next(level for level in assets if level != setup.reference)
        cases_by_model: dict[str, set[str]] = {model: set() for model in models}
        for observation in table.observations:
            cases_by_model[observation.levels[model_at]].add(observation.case_id)
        shared = any(
            cases_by_model[a] & cases_by_model[b]
            for i, a in enumerate(models)
            for b in models[i + 1 :]
        )
        design: Design = "same cases" if shared else "different cases"
        if shared:
            return _same_cases(table, setup, models, asset)
        return _different_cases(table, setup, models, asset, model_at, asset_at, design)


def _rescale(result: ConsistencyResult, scale: float) -> ConsistencyResult:
    """Put effects and variances back in the outcome's units."""
    if scale == 1.0:
        return result
    square = scale * scale
    spread = result.heterogeneity
    return replace(
        result,
        effects=tuple(
            replace(
                e,
                difference=e.difference * scale,
                lower=e.lower * scale,
                upper=e.upper * scale,
                variance=e.variance * square,
            )
            for e in result.effects
        ),
        heterogeneity=replace(
            spread,
            tau2=spread.tau2 * square,
            tau2_lower=spread.tau2_lower * square,
            tau2_upper=spread.tau2_upper * square,
            typical_variance=spread.typical_variance * square,
        ),
    )


def _positions(table: ResultsTable, setup: ConsistencySetup) -> tuple[int, int]:
    for name in (setup.model_factor, setup.asset_factor):
        if name not in table.factors:
            raise ValueError(
                f"Factor {name!r} is not in {table.label}; its factors are "
                f"{', '.join(table.factors)}."
            )
    if setup.model_factor == setup.asset_factor:
        raise ValueError("The model factor and the asset factor must differ.")
    return table.factors.index(setup.model_factor), table.factors.index(setup.asset_factor)


def _levels(table: ResultsTable, at: int) -> list[str]:
    levels: list[str] = []
    for observation in table.observations:
        if observation.levels[at] not in levels:
            levels.append(observation.levels[at])
    return levels


def _effects(
    models: Sequence[str], columns: Sequence[Sequence[float]], confidence: float
) -> tuple[ModelEffect, ...]:
    rows = [paired_t(column, confidence) for column in columns]
    adjusted = holm_with_undefined([row[3] for row in rows])
    effects: list[ModelEffect] = []
    for model, column, row, p in zip(models, columns, rows, adjusted, strict=True):
        n = len(column)
        mean = row[0]
        variance = sum((d - mean) ** 2 for d in column) / ((n - 1) * n)
        effects.append(ModelEffect(model, n, mean, row[1], row[2], variance, row[3], p))
    return tuple(effects)


def _same_cases(
    table: ResultsTable, setup: ConsistencySetup, models: Sequence[str], asset: str
) -> ConsistencyResult:
    cells = cell_matrix(table, (setup.model_factor, setup.asset_factor))
    if len(cells.values) < MIN_SHARED_CASES:
        raise ValueError(
            f"Only {len(cells.values)} cases ran on every model with and without the asset; "
            f"the consistency test needs at least {MIN_SHARED_CASES}. If each model ran on "
            "its own cases and the case ids only coincide, give them distinct ids."
        )
    first, second = cells.levels
    order = [first.index(model) for model in models]
    with_at, without_at = second.index(asset), second.index(setup.reference)
    b = len(second)
    cube = [
        [[values[i * b + without_at], values[i * b + with_at]] for i in order]
        for values in cells.values
    ]
    differences = [[pair[1] - pair[0] for pair in case] for case in cube]
    columns = [[row[j] for row in differences] for j in range(len(models))]
    effects = _effects(models, columns, setup.confidence_level)
    anova = two_way_rm_anova(cube, (setup.model_factor, setup.asset_factor))[2]
    if isinstance(anova, UntestedEffect):
        raise ValueError(
            "Every case shows the same pattern of effects across models, so there is no "
            "sampling error to compare the models' differences with."
        )
    interaction = InteractionTest(
        "two-way repeated-measures ANOVA, asset x model, case as block (Greenhouse-Geisser p)",
        anova.statistic,
        anova.df_numerator,
        anova.df_denominator,
        anova.p_gg,
        anova.gg_epsilon,
    )
    n = len(differences)
    heterogeneity = same_case_heterogeneity(differences, setup.confidence_level, anova.gg_epsilon)
    qualitative = _intersection_union(effects, n)
    notes, warnings = _notes(table, "same cases", effects)
    everywhere = len({o.case_id for o in table.observations})
    if n < everywhere / 2:
        warnings = (
            f"Only {n} of {everywhere} cases ran on every model with and without the asset; "
            "the rest are left out. If each model ran on its own cases and the case ids only "
            "coincide, give them distinct ids.",
            *warnings,
        )
    return ConsistencyResult(
        table.label,
        table.metric,
        table.outcome,
        setup,
        "same cases",
        asset,
        effects,
        interaction,
        heterogeneity,
        qualitative,
        cells.left_out,
        notes,
        warnings,
        table.sources,
    )


def _different_cases(
    table: ResultsTable,
    setup: ConsistencySetup,
    models: Sequence[str],
    asset: str,
    model_at: int,
    asset_at: int,
    design: Design,
) -> ConsistencyResult:
    columns: list[list[float]] = []
    left_out: dict[str, int] = dict(table.left_out)
    for model in models:
        rows = tuple(o for o in table.observations if o.levels[model_at] == model)
        sub = ResultsTable(
            f"{table.label} ({model})",
            (setup.asset_factor,),
            table.outcome,
            table.metric,
            tuple(Observation(o.case_id, (o.levels[asset_at],), o.run, o.value) for o in rows),
        )
        cells = cell_matrix(sub, (setup.asset_factor,))
        levels = cells.levels[0]
        with_at, without_at = levels.index(asset), levels.index(setup.reference)
        columns.append([values[with_at] - values[without_at] for values in cells.values])
        for reason, count in cells.left_out:
            left_out[reason] = left_out.get(reason, 0) + count
    effects = _effects(models, columns, setup.confidence_level)
    if any(effect.p_value is None for effect in effects):
        flat = [effect.model for effect in effects if effect.p_value is None]
        raise ValueError(
            f"The asset's effect does not vary between cases on {', '.join(flat)}, so its "
            "sampling error is 0 and the models' effects cannot be weighed against each other."
        )
    estimates = [effect.difference for effect in effects]
    variances = [effect.variance for effect in effects]
    heterogeneity = with_intervals(
        dersimonian_laird(estimates, variances), estimates, variances, setup.confidence_level, True
    )
    interaction = InteractionTest(
        "Cochran's Q test of heterogeneity",
        heterogeneity.q,
        heterogeneity.df,
        None,
        heterogeneity.p_value,
        None,
    )
    _, _, statistic, p = gail_simon(estimates, [sqrt(v) for v in variances])
    qualitative = QualitativeTest(
        "Gail and Simon (1985) likelihood-ratio test",
        statistic,
        p,
        tuple(e.model for e in effects if e.difference > 0),
        tuple(e.model for e in effects if e.difference < 0),
    )
    notes, warnings = _notes(table, design, effects)
    return ConsistencyResult(
        table.label,
        table.metric,
        table.outcome,
        setup,
        design,
        asset,
        effects,
        interaction,
        heterogeneity,
        qualitative,
        tuple(left_out.items()),
        notes,
        warnings,
        table.sources,
    )


def _intersection_union(effects: Sequence[ModelEffect], n: int) -> QualitativeTest:
    """A change of sign is shown when some effect is significantly positive and some
    significantly negative, each one-sided with Bonferroni across the k models; valid under
    any correlation between the effects."""
    k = len(effects)
    positive: list[float] = []
    negative: list[float] = []
    for effect in effects:
        if effect.p_value is None:
            above = below = 1.0  # no variation between cases: no evidence either way
        else:
            t = effect.difference / sqrt(effect.variance)
            half = t_two_sided_p(t, n - 1) / 2
            above, below = (half, 1 - half) if t > 0 else (1 - half, half)
        positive.append(min(1.0, k * above))
        negative.append(min(1.0, k * below))
    return QualitativeTest(
        "intersection-union test: some effect significantly above 0 and some below "
        "(one-sided t, Bonferroni across models)",
        None,
        max(min(positive), min(negative)),
        tuple(e.model for e in effects if e.difference > 0),
        tuple(e.model for e in effects if e.difference < 0),
    )


def _notes(
    table: ResultsTable, design: Design, effects: Sequence[ModelEffect]
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    k = len(effects)
    notes = [
        f"With {k} models, the between-model standard deviation rests on {k - 1} degrees of "
        "freedom between models; with few models its interval is wide, so read it as an "
        "order of magnitude.",
    ]
    if design == "same cases":
        notes += [
            "Every model ran on the same cases, so the models' effects are correlated. The "
            "interaction is tested with case as a block, and a change of sign with an "
            "intersection-union test, which holds under any correlation; Gail and Simon's "
            "test assumes independent effects and is not used.",
            "Every model's sampling variance is taken as the residual mean square over the "
            "number of cases, which assumes the effects' errors have equal variances and "
            "correlations (sphericity). The interval uses Greenhouse-Geisser degrees of "
            "freedom to allow for departures from it, so it is approximate.",
        ]
    else:
        notes += [
            "Each model ran on its own cases, so the models' effects are independent "
            "estimates, combined as in a meta-analysis.",
            "Each model's sampling variance is estimated from its own cases and then treated "
            "as known, as in meta-analysis; with few cases the interval is too narrow.",
        ]
    if table.outcome == "pass-fail":
        notes.append(
            "Pass/fail outcomes are analyzed as 0/1 values, so the tests are approximate "
            "(DR-0036); effects are differences in pass rate."
        )
    warnings: list[str] = []
    for source in table.sources:
        if source.cached_rows:
            warnings.append(
                f"{source.cached_rows} of {source.rows} responses for {source.provider} in "
                f"{source.file} came from the runner's cache, so they may come from an earlier "
                "run or model version. Rerun with Promptfoo's --no-cache."
            )
    small = [e.model for e in effects if e.cases < FEW_CASES_PER_MODEL]
    if small:
        warnings.append(
            f"Fewer than {FEW_CASES_PER_MODEL} cases on {', '.join(small)}: those effects "
            "are imprecise, and the t and chi-square approximations weak."
        )
    return tuple(notes), tuple(warnings)
