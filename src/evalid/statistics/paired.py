"""Exact paired binary tests, and bootstrap and t intervals for paired scores."""

import random
from math import exp, lgamma, log, sqrt

from evalid.domain.analysis import DifferenceInterval, McNemarResult, PairedBootstrapInterval
from evalid.statistics.distributions import t_quantile


def exact_mcnemar(
    baseline: tuple[bool, ...],
    candidate: tuple[bool, ...],
) -> McNemarResult:
    """Calculate the exact two-sided McNemar test for paired binary outcomes."""
    if not baseline or len(baseline) != len(candidate):
        raise ValueError("McNemar comparison requires non-empty aligned outcome pairs.")
    baseline_only_passes = sum(
        left and not right for left, right in zip(baseline, candidate, strict=True)
    )
    candidate_only_passes = sum(
        not left and right for left, right in zip(baseline, candidate, strict=True)
    )
    discordant = baseline_only_passes + candidate_only_passes
    p_value = exact_sign_test_p(
        discordant,
        min(baseline_only_passes, candidate_only_passes),
    )
    difference = sum(candidate) / len(candidate) - sum(baseline) / len(baseline)
    return McNemarResult(
        baseline_pass_candidate_fail=baseline_only_passes,
        baseline_fail_candidate_pass=candidate_only_passes,
        discordant_count=discordant,
        p_value=p_value,
        pass_rate_difference=difference,
    )


def paired_bootstrap_interval(
    baseline: tuple[float, ...],
    candidate: tuple[float, ...],
    confidence_level: float = 0.95,
    iterations: int = 10_000,
    seed: int = 0,
) -> PairedBootstrapInterval:
    """Estimate a percentile interval by resampling aligned case pairs."""
    if len(baseline) < 2 or len(baseline) != len(candidate):
        raise ValueError("Paired bootstrap requires at least two aligned score pairs.")
    if iterations < 1:
        raise ValueError("Bootstrap iterations must be positive.")
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")

    differences = tuple(new - old for old, new in zip(baseline, candidate, strict=True))
    rng = random.Random(seed)  # noqa: S311 - seeded statistical resampling, not security (DR-0042)
    samples = sorted(
        sum(rng.choice(differences) for _ in differences) / len(differences)
        for _ in range(iterations)
    )
    tail = (1 - confidence_level) / 2
    return PairedBootstrapInterval(
        pair_count=len(differences),
        mean_difference=sum(differences) / len(differences),
        confidence_level=confidence_level,
        lower=percentile(samples, tail),
        upper=percentile(samples, 1 - tail),
        iterations=iterations,
        seed=seed,
    )


def paired_t_interval(
    baseline: tuple[float, ...],
    candidate: tuple[float, ...],
    confidence_level: float,
) -> DifferenceInterval:
    """Two-sided t interval for the mean of per-case differences (candidate minus baseline),
    with n - 1 degrees of freedom. Holds its level in the far tails better than a percentile
    bootstrap on few cases (DR-0054). If every case changed by the same amount,
    the interval has no width.

    Raises ValueError for fewer than two aligned cases."""
    if len(baseline) < 2 or len(baseline) != len(candidate):
        raise ValueError("A paired t interval needs at least two aligned cases.")
    differences = tuple(new - old for old, new in zip(baseline, candidate, strict=True))
    count = len(differences)
    mean = sum(differences) / count
    variance = sum((d - mean) ** 2 for d in differences) / (count - 1)
    half = t_quantile(1 - (1 - confidence_level) / 2, count - 1) * sqrt(variance / count)
    return DifferenceInterval(
        estimate=mean,
        lower=mean - half,
        upper=mean + half,
        confidence_level=confidence_level,
        method=f"paired t interval on per-case pass-rate differences ({count - 1} df)",
    )


def exact_sign_test_p(trials: int, lower_tail: int) -> float:
    """Exact two-sided binomial (sign) test p-value at one half; lower_tail is the smaller count."""
    if trials == 0:
        return 1.0
    log_probabilities = tuple(
        lgamma(trials + 1)
        - lgamma(successes + 1)
        - lgamma(trials - successes + 1)
        - trials * log(2)
        for successes in range(lower_tail + 1)
    )
    maximum = max(log_probabilities)
    log_tail = maximum + log(sum(exp(value - maximum) for value in log_probabilities))
    return min(1.0, exp(min(0.0, log_tail + log(2))))


def percentile(sorted_values: list[float], share: float) -> float:
    """Linearly interpolated percentile of already sorted values (share between 0 and 1)."""
    position = (len(sorted_values) - 1) * share
    lower_index = int(position)
    upper_index = min(lower_index + 1, len(sorted_values) - 1)
    fraction = position - lower_index
    return sorted_values[lower_index] + fraction * (
        sorted_values[upper_index] - sorted_values[lower_index]
    )
