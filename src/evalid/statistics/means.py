"""A continuous outcome compared between two groups: paired or Welch t-test, Hedges' g with a
noncentral-t interval (US-35, DR-0029)."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from math import exp, lgamma, log, sqrt
from statistics import mean, median, stdev

from evalid.domain.means import (
    GroupSummary,
    MeanResult,
    MeanSetup,
    Measurement,
    MeasurementData,
    Method,
)
from evalid.statistics.distributions import (
    noncentral_t_cdf,
    t_quantile,
    t_two_sided_p,
)

FEW_UNITS = 10
MIN_PAIRS = 3
# Spread below this fraction of the values' size is rounding noise, not variation.
NEGLIGIBLE_SPREAD = 1e-10
SKEWED = 1.0
RATING_LEVELS = 7
SD_RATIO = 2.0


class StatisticalMeanAnalyzer:
    def analyze(self, data: MeasurementData, setup: MeanSetup) -> MeanResult:
        return analyze_means(data, setup)


def small_sample_correction(df: float) -> float:
    """Hedges' exact J(df) = Gamma(df/2) / (sqrt(df/2) Gamma((df - 1)/2))."""
    return exp(lgamma(df / 2) - 0.5 * log(df / 2) - lgamma((df - 1) / 2))


def noncentrality_interval(t: float, df: float, confidence: float) -> tuple[float, float]:
    """Noncentralities at which the observed t is the upper and the lower alpha/2 point of
    the noncentral t distribution (Steiger & Fouladi 1997). The CDF falls as ncp rises."""
    alpha = 1 - confidence

    def solve(target: float) -> float:
        width = 10 + 2 * abs(t)
        low, high = t - width, t + width
        while noncentral_t_cdf(t, df, low) < target:
            low -= width
        while noncentral_t_cdf(t, df, high) > target:
            high += width
        while high - low > 1e-12 * max(1.0, abs(t)):
            middle = (low + high) / 2
            if noncentral_t_cdf(t, df, middle) > target:
                low = middle
            else:
                high = middle
        return (low + high) / 2

    return solve(1 - alpha / 2), solve(alpha / 2)


def skewness(values: Sequence[float]) -> float | None:
    """Adjusted Fisher-Pearson skewness G1; None below 3 values or with no spread."""
    n = len(values)
    if n < 3:
        return None
    centre = mean(values)
    m2 = sum((v - centre) ** 2 for v in values) / n
    if m2 == 0:
        return None
    m3 = sum((v - centre) ** 3 for v in values) / n
    return sqrt(n * (n - 1)) / (n - 2) * m3 / m2**1.5


def analyze_means(data: MeasurementData, setup: MeanSetup) -> MeanResult:
    first_name, second_name = setup.groups
    if first_name == second_name:
        raise ValueError("Name two different groups to compare.")
    if not 0 < setup.confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")
    compared = [m for m in data.measurements if m.group in setup.groups]
    left_out = list(data.left_out)
    others = len(data.measurements) - len(compared)
    if others:
        left_out.append(("rows in other groups", others))
    for name in setup.groups:
        if not any(m.group == name for m in compared):
            raise ValueError(f"Group {name!r} has no units in {data.label}.")
    check_clusters(compared)
    values, averaged = _values_by_unit(compared, setup)
    first, second = values[first_name], values[second_name]
    if setup.design == "paired":
        units = [u for u in first if u in second]
        unmatched = len(first) + len(second) - 2 * len(units)
        if unmatched:
            left_out.append(("values left without a pair", unmatched))
        if len(units) < MIN_PAIRS:
            raise ValueError(
                f"A paired comparison needs at least {MIN_PAIRS} pairs (with 2, the "
                f"effect size's small-sample correction is undefined); {len(units)} unit(s) "
                "have a value in both groups."
            )
        a = [first[u] for u in units]
        b = [second[u] for u in units]
    else:
        a, b = list(first.values()), list(second.values())
        if min(len(a), len(b)) < 2:
            raise ValueError(
                "Welch's t-test needs at least 2 units in each group; "
                f"{first_name!r} has {len(a)} and {second_name!r} has {len(b)}."
            )
    test = _paired(a, b, setup) if setup.design == "paired" else _welch(a, b, setup)
    clusters = any(m.cluster is not None for m in compared)
    return MeanResult(
        label=data.label,
        metric=data.metric,
        setup=setup,
        method=test.method,
        groups=(
            group_summary(first_name, a, setup.confidence_level),
            group_summary(second_name, b, setup.confidence_level),
        ),
        units=len(a) if setup.design == "paired" else len(a) + len(b),
        difference=test.difference,
        lower=test.lower,
        upper=test.upper,
        standard_error=test.standard_error,
        statistic=test.statistic,
        df=test.df,
        p_value=test.p_value,
        standardiser=test.standardiser,
        cohens_d=test.cohens_d,
        hedges_g=test.hedges_g,
        g_lower=test.g_lower,
        g_upper=test.g_upper,
        left_out=tuple(left_out),
        repeats_averaged=averaged,
        notes=_notes(setup, clusters, averaged),
        warnings=_warnings(a, b, setup),
    )


@dataclass(frozen=True, slots=True)
class _TTest:
    method: Method
    difference: float
    lower: float
    upper: float
    standard_error: float
    statistic: float
    df: float
    p_value: float
    standardiser: float
    cohens_d: float
    hedges_g: float
    g_lower: float
    g_upper: float


def _t_test(
    method: Method,
    difference: float,
    standard_error: float,
    df: float,
    standardiser: float,
    effect: tuple[float, float],
    confidence: float,
) -> _TTest:
    """The t test of `difference`, and Hedges' g = J d with d = difference / standardiser.

    effect = (df, scale): d / scale is a noncentral t variable on that df, whose
    noncentrality interval, times scale and J, is the interval for g (effectsize's method).
    """
    statistic = difference / standard_error
    margin = t_quantile(1 - (1 - confidence) / 2, df) * standard_error
    effect_df, scale = effect
    d = difference / standardiser
    j = small_sample_correction(effect_df)
    low, high = noncentrality_interval(d / scale, effect_df, confidence)
    return _TTest(
        method=method,
        difference=difference,
        lower=difference - margin,
        upper=difference + margin,
        standard_error=standard_error,
        statistic=statistic,
        df=df,
        p_value=t_two_sided_p(statistic, df),
        standardiser=standardiser,
        cohens_d=d,
        hedges_g=j * d,
        g_lower=j * low * scale,
        g_upper=j * high * scale,
    )


def _paired(first: list[float], second: list[float], setup: MeanSetup) -> _TTest:
    differences = [b - a for a, b in zip(first, second, strict=True)]
    n = len(differences)
    spread = stdev(differences)
    if spread <= NEGLIGIBLE_SPREAD * max(abs(d) for d in differences):
        raise ValueError(
            f"Every difference is {differences[0]:g}: with no variation in the differences "
            "a t statistic is undefined."
        )
    return _t_test(
        "paired t-test",
        mean(differences),
        spread / sqrt(n),
        n - 1,
        spread,
        (n - 1, 1 / sqrt(n)),
        setup.confidence_level,
    )


def _welch(first: list[float], second: list[float], setup: MeanSetup) -> _TTest:
    n1, n2 = len(first), len(second)
    s1, s2 = stdev(first), stdev(second)
    v1, v2 = s1 * s1 / n1, s2 * s2 / n2
    size = max(abs(v) for v in first + second)
    if max(s1, s2) <= NEGLIGIBLE_SPREAD * size:
        raise ValueError(
            "Both groups have no variation (every value in each group is the same, up to "
            "rounding), so a t statistic is undefined."
        )
    df = (v1 + v2) ** 2 / (v1 * v1 / (n1 - 1) + v2 * v2 / (n2 - 1))
    pooled = sqrt(((n1 - 1) * s1 * s1 + (n2 - 1) * s2 * s2) / (n1 + n2 - 2))
    return _t_test(
        "Welch's t-test",
        mean(second) - mean(first),
        sqrt(v1 + v2),
        df,
        pooled,
        (n1 + n2 - 2, sqrt(1 / n1 + 1 / n2)),
        setup.confidence_level,
    )


def group_summary(name: str, values: Sequence[float], confidence: float) -> GroupSummary:
    """A group's n, mean with its own t interval, SD and median."""
    n = len(values)
    centre = mean(values)
    spread = stdev(values) if n > 1 else 0.0
    margin = t_quantile(1 - (1 - confidence) / 2, n - 1) * spread / sqrt(n)
    return GroupSummary(name, n, centre, spread, median(values), centre - margin, centre + margin)


def check_clusters(compared: Sequence[Measurement]) -> None:
    """Refuse a cluster that holds more than one compared unit."""
    members: dict[str, set[str]] = {}
    for m in compared:
        if m.cluster is not None:
            members.setdefault(m.cluster, set()).add(m.unit_id)
    crowded = [(c, len(units)) for c, units in members.items() if len(units) > 1]
    if crowded:
        cluster, size = crowded[0]
        raise ValueError(
            f"Cluster {cluster!r} holds {size} compared units. Units that share a cluster are "
            "not independent. Average the values in each cluster and use the cluster as the "
            "unit; a method that models the clustering is ticketed."
        )


def _values_by_unit(
    compared: list[Measurement], setup: MeanSetup
) -> tuple[dict[str, dict[str, float]], int]:
    """Each group's value for each unit, in order of first appearance, and the number of
    (unit, group) values averaged from repeats."""
    if setup.design == "independent" and not setup.average_repeats:
        counts = Counter(m.unit_id for m in compared)
        repeated = [u for u, c in counts.items() if c > 1]
        if repeated:
            raise ValueError(
                f"Unit {repeated[0]!r} appears more than once among the compared groups. "
                "Independent groups need one row per unit; for units measured in both "
                "groups use --design paired, and repeated measurements need a method that "
                "models them (ticketed)."
            )
    raw: dict[str, dict[str, list[float]]] = {name: {} for name in setup.groups}
    for m in compared:
        raw[m.group].setdefault(m.unit_id, []).append(m.value)
    averaged = 0
    values: dict[str, dict[str, float]] = {}
    for group, units in raw.items():
        values[group] = {}
        for unit, found in units.items():
            if len(found) > 1:
                if not setup.average_repeats:
                    raise ValueError(
                        f"Unit {unit!r} is measured more than once in group {group!r}. A "
                        "paired comparison needs one value per unit and group: average "
                        "repeated measurements first, or wait for a repeated-measures "
                        "method (ticketed)."
                    )
                averaged += 1
            values[group][unit] = mean(found)
    return values, averaged


def _notes(setup: MeanSetup, clusters: bool, averaged: int) -> tuple[str, ...]:
    first, second = setup.groups
    if setup.design == "paired":
        design = (
            "Paired design, as declared: each unit was measured in both groups, and the test "
            f"uses each unit's difference ({second} − {first}). Pairs are treated as "
            "independent of each other. The t-test assumes the differences are roughly "
            "normal, or numerous enough for their mean to be."
        )
    else:
        design = (
            "Independent groups, as declared: each unit was measured once, in one group, and "
            "units are treated as independent. Welch's test does not assume equal variances; "
            "it assumes each group's values are roughly normal, or numerous enough for their "
            "mean to be."
        )
    clustering = (
        "No cluster holds more than one compared unit."
        if clusters
        else "The data declare no clusters, so units that share a source (one user, "
        "conversation or document) cannot be detected here."
    )
    notes = [design, clustering]
    if averaged:
        notes.append(
            f"{averaged} unit value(s) came from repeated runs of a case; the case's mean "
            "was used, since the case is the unit of analysis."
        )
    notes.append(
        "A test that does not detect a difference does not show that the groups match: the "
        "interval shows how large a difference the data still allow."
    )
    return tuple(notes)


def _skewed(
    names: tuple[str, str], groups: tuple[list[float], list[float]]
) -> list[tuple[str, float]]:
    found: list[tuple[str, float]] = []
    for name, values in zip(names, groups, strict=True):
        shape = skewness(values)
        if shape is not None and abs(shape) > SKEWED:
            found.append((name, shape))
    return found


def _warnings(first: list[float], second: list[float], setup: MeanSetup) -> tuple[str, ...]:
    warnings: list[str] = []
    names = setup.groups
    if setup.design == "paired":
        if len(first) < FEW_UNITS:
            warnings.append(
                f"Only {len(first)} pairs: too few to check whether the differences are "
                "roughly normal, which the t-test assumes."
            )
        shape = skewness([b - a for a, b in zip(first, second, strict=True)])
        if shape is not None and abs(shape) > SKEWED:
            warnings.append(
                f"The differences are skewed (skewness {shape:+.2f}): their mean is pulled by "
                "the long tail, as latency and cost often are, and the t interval is less "
                "reliable with few pairs. A median or rank-based comparison is ticketed."
            )
        warnings.extend(
            f"Group {name!r} is skewed (skewness {shape:+.2f}): its mean is pulled by the "
            "long tail, as latency and cost often are, so a difference in means may come from "
            "a few extreme cases; compare the medians in the table. The test itself relies on "
            "the differences. A median or rank-based comparison is ticketed."
            for name, shape in _skewed(names, (first, second))
        )
    else:
        warnings.extend(
            f"Only {len(values)} units in group {name!r}: too few to check whether its "
            "values are roughly normal, which the t-test assumes."
            for name, values in zip(names, (first, second), strict=True)
            if len(values) < FEW_UNITS
        )
        warnings.extend(
            f"Group {name!r} is skewed (skewness {shape:+.2f}): its mean is pulled by the "
            "long tail, as latency and cost often are, and the t interval is less reliable "
            "with few units. A median or rank-based comparison is ticketed."
            for name, shape in _skewed(names, (first, second))
        )
        spreads = sorted((stdev(first), stdev(second)))
        if spreads[1] > SD_RATIO * spreads[0]:
            warnings.append(
                f"The groups' SDs differ by more than a factor of {SD_RATIO:g} "
                f"({spreads[0]:.3g} and {spreads[1]:.3g}). Welch's test allows this, but "
                "Hedges' g divides by the pooled SD, a compromise between them."
            )
    every = first + second
    levels = set(every)
    if levels <= {0.0, 1.0}:
        warnings.append(
            "Every value is 0 or 1, so the outcome is pass/fail: `evalid compare` "
            "(paired, US-15) or the pass-rate comparison of independent groups (US-43) fits "
            "it better than a mean difference."
        )
    elif all(v == int(v) for v in every) and len(levels) <= RATING_LEVELS:
        warnings.append(
            f"The values are whole numbers on what looks like a rating scale of {len(levels)} "
            "levels: a mean difference treats every step as equal. A rank-based test is "
            "ticketed."
        )
    return tuple(warnings)
