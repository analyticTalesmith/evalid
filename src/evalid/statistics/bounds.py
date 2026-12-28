"""Exact upper bounds on a failure or miss rate from a finite sample."""

from math import exp, lgamma, log

from evalid.domain.analysis import FailureBound


def failure_rate_upper_bound(
    failures: int, trials: int, confidence_level: float = 0.95
) -> FailureBound:
    """One-sided exact (Clopper-Pearson) upper bound on a binomial failure rate.

    With zero failures this is ``1 - (1 - confidence_level) ** (1 / trials)``; the rule of
    three (``3 / trials``) is its familiar 95% approximation and is reported alongside.
    """
    if trials <= 0:
        raise ValueError("A failure-rate bound needs at least one evaluated case.")
    if not 0 <= failures <= trials:
        raise ValueError("Failure count must be between zero and the number of cases.")
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")

    alpha = 1 - confidence_level
    if failures == trials:
        upper = 1.0
    elif failures == 0:
        upper = 1 - alpha ** (1 / trials)
    else:
        upper = _solve_upper(failures, trials, alpha)
    return FailureBound(
        failures=failures,
        trials=trials,
        confidence_level=confidence_level,
        upper=upper,
        rule_of_three=3 / trials if failures == 0 else None,
    )


def clopper_pearson_interval(
    successes: int, trials: int, confidence_level: float
) -> tuple[float, float]:
    """Two-sided exact (Clopper-Pearson) interval for a binomial proportion.

    At one half it inverts the doubled exact binomial test, so it excludes 0.5 exactly when
    that test's p-value is below 1 - confidence_level.
    """
    alpha = (1 - confidence_level) / 2
    upper = 1.0 if successes == trials else _solve_upper(successes, trials, alpha)
    lower = 0.0 if successes == 0 else 1 - _solve_upper(trials - successes, trials, alpha)
    return lower, upper


def _solve_upper(failures: int, trials: int, alpha: float) -> float:
    """Find p with P(X <= failures | trials, p) = alpha by bisection (CDF falls in p)."""
    low, high = failures / trials, 1.0
    for _ in range(200):
        middle = (low + high) / 2
        if _binomial_cdf(failures, trials, middle) > alpha:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def _binomial_cdf(successes: int, trials: int, probability: float) -> float:
    """Binomial CDF summed in log space so large suites do not overflow a float."""
    if probability <= 0:
        return 1.0
    if probability >= 1:
        return 0.0
    log_p, log_q = log(probability), log(1 - probability)
    log_terms = [
        lgamma(trials + 1)
        - lgamma(count + 1)
        - lgamma(trials - count + 1)
        + count * log_p
        + (trials - count) * log_q
        for count in range(successes + 1)
    ]
    peak = max(log_terms)
    return exp(peak) * sum(exp(term - peak) for term in log_terms)


def binomial_upper_tail(successes: int, trials: int, probability: float) -> float:
    """P(X >= successes) for X ~ Binomial(trials, probability): the one-sided exact test.

    Summed over the upper terms in log space, so a tiny tail keeps its precision.
    """
    if successes <= 0:
        return 1.0
    if probability <= 0:
        return 0.0
    if probability >= 1:
        return 1.0
    log_p, log_q = log(probability), log(1 - probability)
    log_terms = [
        lgamma(trials + 1)
        - lgamma(count + 1)
        - lgamma(trials - count + 1)
        + count * log_p
        + (trials - count) * log_q
        for count in range(successes, trials + 1)
    ]
    peak = max(log_terms)
    return min(1.0, exp(peak) * sum(exp(term - peak) for term in log_terms))
