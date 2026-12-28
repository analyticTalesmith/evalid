"""Comparisons of pass rates between two independent groups (US-43)."""

from collections.abc import Callable
from math import exp, inf, lgamma, log, sqrt
from statistics import NormalDist

from evalid.domain.analysis import DifferenceInterval, RatioInterval
from evalid.statistics.pass_rate import wilson_interval


def fisher_exact_two_sided(passes1: int, total1: int, passes2: int, total2: int) -> float:
    """Two-sided Fisher exact p-value: tables no more probable than the one observed."""
    passes = passes1 + passes2
    everyone = total1 + total2
    low, high = max(0, passes - total2), min(passes, total1)

    def log_probability(count: int) -> float:
        return (
            _log_comb(total1, count)
            + _log_comb(total2, passes - count)
            - _log_comb(everyone, passes)
        )

    observed = log_probability(passes1)
    tolerance = log(1 + 1e-7)
    p_value = sum(
        exp(log_probability(count))
        for count in range(low, high + 1)
        if log_probability(count) <= observed + tolerance
    )
    return min(1.0, p_value)


def newcombe_independent_difference(
    passes1: int, total1: int, passes2: int, total2: int, confidence_level: float = 0.95
) -> DifferenceInterval:
    """Newcombe (1998) hybrid score interval for p1 - p2 from independent groups."""
    first = wilson_interval(passes1, total1, confidence_level)
    second = wilson_interval(passes2, total2, confidence_level)
    estimate = first.estimate - second.estimate
    lower = estimate - sqrt(
        (first.estimate - first.lower) ** 2 + (second.upper - second.estimate) ** 2
    )
    upper = estimate + sqrt(
        (first.upper - first.estimate) ** 2 + (second.estimate - second.lower) ** 2
    )
    return DifferenceInterval(
        estimate=estimate,
        lower=lower,
        upper=upper,
        confidence_level=confidence_level,
        method="Newcombe hybrid score (independent groups)",
    )


def score_ratio_interval(
    passes1: int, total1: int, passes2: int, total2: int, confidence_level: float = 0.95
) -> RatioInterval | None:
    """Miettinen-Nurminen score interval for (passes1/total1) / (passes2/total2).

    The interval holds every ratio whose score statistic, using the restricted maximum
    likelihood rates (Farrington-Manning) and the N/(N-1) variance correction, lies within
    the critical value. Unlike the Katz log interval it stays honest for small groups with
    rates near 0 or 1. None when the second group has no passes (ratio undefined).
    """
    if passes2 == 0:
        return None
    estimate = (passes1 / total1) / (passes2 / total2)
    critical = NormalDist().inv_cdf(0.5 + confidence_level / 2)

    def statistic(ratio: float) -> float:
        return score_ratio_statistic(passes1, total1, passes2, total2, ratio)

    lower = 0.0 if passes1 == 0 else _bisect(statistic, 1e-12, estimate, critical)
    ceiling = max(estimate, 1.0) * 2
    while statistic(ceiling) > -critical:
        ceiling *= 2
    upper = _bisect(statistic, estimate, ceiling, -critical)
    return RatioInterval(
        estimate=estimate,
        lower=lower,
        upper=upper,
        confidence_level=confidence_level,
        method="Miettinen-Nurminen score",
    )


def score_ratio_statistic(
    passes1: int, total1: int, passes2: int, total2: int, ratio: float
) -> float:
    """Score statistic for H0: p1 / p2 = ratio; decreasing in ratio."""
    everyone = total1 + total2
    a = everyone * ratio
    b = -(total1 * ratio + passes1 + total2 + passes2 * ratio)
    c = passes1 + passes2
    # Smaller root of a*x^2 + b*x + c in the cancellation-free form 2c / (-b + sqrt(disc)).
    restricted2 = 2 * c / (-b + sqrt(max(b * b - 4 * a * c, 0.0)))
    restricted1 = ratio * restricted2
    variance = (
        (
            restricted1 * (1 - restricted1) / total1
            + ratio**2 * restricted2 * (1 - restricted2) / total2
        )
        * everyone
        / (everyone - 1)
    )
    gap = passes1 / total1 - ratio * passes2 / total2
    if variance <= 0:
        return 0.0 if gap == 0 else (inf if gap > 0 else -inf)
    return gap / sqrt(variance)


def _bisect(function: Callable[[float], float], low: float, high: float, target: float) -> float:
    """Find x in [low, high] with function(x) = target for a decreasing function."""
    for _ in range(200):
        middle = (low + high) / 2
        if function(middle) > target:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def _log_comb(total: int, chosen: int) -> float:
    return lgamma(total + 1) - lgamma(chosen + 1) - lgamma(total - chosen + 1)
