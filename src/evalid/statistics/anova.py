"""A continuous outcome compared across three or more independent groups: Welch's ANOVA,
and eta squared with a noncentral-F interval (US-36, DR-0030)."""

from collections import Counter
from collections.abc import Sequence
from math import fsum
from statistics import mean, stdev

from evalid.domain.anova import AnovaResult, AnovaSetup
from evalid.domain.means import Measurement, MeasurementData
from evalid.statistics.distributions import f_tails, noncentral_f_cdf
from evalid.statistics.means import (
    FEW_UNITS,
    NEGLIGIBLE_SPREAD,
    RATING_LEVELS,
    SKEWED,
    check_clusters,
    group_summary,
    skewness,
)

MIN_GROUPS = 3


class StatisticalAnovaAnalyzer:
    def analyze(self, data: MeasurementData, setup: AnovaSetup) -> AnovaResult:
        return analyze_anova(data, setup)


def welch_anova(groups: Sequence[Sequence[float]]) -> tuple[float, float, float, float]:
    """Welch's (1951) F, its numerator and denominator df, and the upper-tail p-value."""
    k = len(groups)
    sizes = [len(g) for g in groups]
    means = [mean(g) for g in groups]
    weights = [n / stdev(g) ** 2 for n, g in zip(sizes, groups, strict=True)]
    total = fsum(weights)
    centre = fsum(w * m for w, m in zip(weights, means, strict=True)) / total
    between = fsum(w * (m - centre) ** 2 for w, m in zip(weights, means, strict=True)) / (k - 1)
    spread = fsum((1 - w / total) ** 2 / (n - 1) for w, n in zip(weights, sizes, strict=True))
    statistic = between / (1 + 2 * (k - 2) / (k * k - 1) * spread)
    df_within = (k * k - 1) / (3 * spread)
    return statistic, k - 1, df_within, f_tails(statistic, k - 1, df_within)[1]


def eta_squared_interval(
    statistic: float, df_between: float, df_within: float, confidence: float
) -> tuple[float, float]:
    """The noncentralities at which the equal-variance F is the upper and the lower alpha/2
    point of the noncentral F (Steiger 2004), as eta^2 = ncp / (ncp + df2): the point
    estimate's F df1 / (F df1 + df2) with F replaced by ncp / df1, as effectsize converts
    them. The CDF falls as the noncentrality rises; a bound is 0 where the central F already sits
    beyond it."""
    alpha = 1 - confidence

    def solve(target: float) -> float:
        def cdf(ncp: float) -> float:
            return noncentral_f_cdf(statistic, df_between, df_within, ncp)

        if cdf(0.0) <= target:
            return 0.0
        low, high = 0.0, max(10.0, statistic * df_between)
        while cdf(high) > target:
            low, high = high, 2 * high
        while high - low > 1e-12 * max(1.0, high):
            middle = (low + high) / 2
            if cdf(middle) > target:
                low = middle
            else:
                high = middle
        return (low + high) / 2

    lower, upper = solve(1 - alpha / 2), solve(alpha / 2)
    return lower / (lower + df_within), upper / (upper + df_within)


def analyze_anova(data: MeasurementData, setup: AnovaSetup) -> AnovaResult:
    names = setup.groups
    if len(names) < MIN_GROUPS:
        raise ValueError(f"Name at least {MIN_GROUPS} groups; for two groups use `evalid means`.")
    named = Counter(names)
    twice = [name for name, count in named.items() if count > 1]
    if twice:
        raise ValueError(f"Group {twice[0]!r} is named twice.")
    if not 0.5 < setup.confidence_level < 1:
        raise ValueError(
            "The confidence level must be between 0.5 and 1 (the eta squared interval is "
            "two-sided at 1 - 2 alpha)."
        )
    compared = [m for m in data.measurements if m.group in named]
    left_out = list(data.left_out)
    others = len(data.measurements) - len(compared)
    if others:
        left_out.append(("rows in other groups", others))
    check_clusters(compared)
    _check_repeats(compared)
    values: dict[str, list[float]] = {name: [] for name in names}
    for m in compared:
        values[m.group].append(m.value)
    groups = [values[name] for name in names]
    for name, found in zip(names, groups, strict=True):
        if not found:
            raise ValueError(f"Group {name!r} has no units in {data.label}.")
        if len(found) < 2:
            raise ValueError(
                f"Welch's ANOVA needs at least 2 units in each group; {name!r} has {len(found)}."
            )
        if stdev(found) <= NEGLIGIBLE_SPREAD * max(abs(v) for v in found):
            raise ValueError(
                f"Group {name!r} has no variation (every value is the same, up to rounding). "
                "Welch's ANOVA weights each group by n / variance, which is then undefined."
            )
    statistic, df_between, df_within, p_value = welch_anova(groups)
    ss_between, ss_within = _sums_of_squares(groups)
    units = sum(len(g) for g in groups)
    classic_df_within = units - len(groups)
    classic_f = (ss_between / df_between) / (ss_within / classic_df_within)
    eta_level = 1 - 2 * (1 - setup.confidence_level)
    eta_lower, eta_upper = eta_squared_interval(statistic, df_between, df_within, eta_level)
    clusters = any(m.cluster is not None for m in compared)
    return AnovaResult(
        label=data.label,
        metric=data.metric,
        setup=setup,
        groups=tuple(
            group_summary(name, found, setup.confidence_level)
            for name, found in zip(names, groups, strict=True)
        ),
        units=units,
        statistic=statistic,
        df_between=df_between,
        df_within=df_within,
        p_value=p_value,
        ss_between=ss_between,
        ss_within=ss_within,
        classic_f=classic_f,
        classic_df_within=classic_df_within,
        eta_squared=statistic * df_between / (statistic * df_between + df_within),
        eta_level=eta_level,
        eta_lower=eta_lower,
        eta_upper=eta_upper,
        left_out=tuple(left_out),
        notes=_notes(clusters),
        warnings=_warnings(names, groups),
    )


def _check_repeats(compared: Sequence[Measurement]) -> None:
    seen: dict[str, str] = {}
    for m in compared:
        if m.unit_id not in seen:
            seen[m.unit_id] = m.group
        elif seen[m.unit_id] == m.group:
            raise ValueError(
                f"Unit {m.unit_id!r} has more than one row in group {m.group!r}. Independent "
                "groups need one value per unit: average each unit's rows first (for example "
                "repeated samples of one ticket), or wait for a method that models repeated "
                "measurements (ticketed)."
            )
        else:
            raise ValueError(
                f"Unit {m.unit_id!r} is in both group {seen[m.unit_id]!r} and group "
                f"{m.group!r}, so the groups are not independent. If the same units (cases) "
                "were measured under every condition, that is a repeated-measures design, "
                "which needs its own method (ticketed); for two conditions use `evalid "
                "means --design paired`."
            )


def _sums_of_squares(groups: Sequence[Sequence[float]]) -> tuple[float, float]:
    """Between- and within-group sums of squares, each from centred values."""
    centre = mean(v for g in groups for v in g)
    between = fsum(len(g) * (mean(g) - centre) ** 2 for g in groups)
    within = fsum((v - mean(g)) ** 2 for g in groups for v in g)
    return between, within


def _notes(clusters: bool) -> tuple[str, ...]:
    clustering = (
        "No cluster holds more than one compared unit."
        if clusters
        else "The data declare no clusters, so units that share a source (one user, "
        "conversation or document) cannot be detected here."
    )
    return (
        "Independent groups: each unit was measured once, in one group, and units are treated "
        "as independent. Welch's ANOVA does not assume equal variances; it assumes each "
        "group's values are roughly normal, or numerous enough for their mean to be.",
        clustering,
        "η² estimates the share of the metric's variance that lies between the groups. It is "
        "computed from Welch's F and df (F·df₁ / (F·df₁ + df₂)), so it rests on the "
        "test's own model, and its interval, at 1 − 2α, excludes 0 exactly when the test "
        "detects a difference at α. It overstates the population value in small samples.",
        "A test that does not detect a difference does not show that the groups match: the "
        "η² interval shows how large a difference the data still allow.",
    )


def _warnings(names: Sequence[str], groups: Sequence[Sequence[float]]) -> tuple[str, ...]:
    warnings = [
        f"Only {len(found)} units in group {name!r}: too few to check whether its values are "
        "roughly normal, which the test assumes."
        for name, found in zip(names, groups, strict=True)
        if len(found) < FEW_UNITS
    ]
    for name, found in zip(names, groups, strict=True):
        shape = skewness(found)
        if shape is not None and abs(shape) > SKEWED:
            warnings.append(
                f"Group {name!r} is skewed (skewness {shape:+.2f}): its mean is pulled by the "
                "long tail, as latency and cost often are, so compare the medians in the "
                "table too. A rank-based test (Kruskal-Wallis) is ticketed."
            )
    every = [v for found in groups for v in found]
    levels = set(every)
    if levels <= {0.0, 1.0}:
        warnings.append(
            "Every value is 0 or 1, so the outcome is pass/fail: the categorical comparison "
            "of independent groups (`evalid categorical`, US-34) fits it better than "
            "a comparison of means."
        )
    elif all(v == int(v) for v in every) and len(levels) <= RATING_LEVELS:
        warnings.append(
            f"The values are whole numbers on what looks like a rating scale of {len(levels)} "
            "levels: a comparison of means treats every step as equal. A rank-based test is "
            "ticketed."
        )
    return tuple(warnings)
