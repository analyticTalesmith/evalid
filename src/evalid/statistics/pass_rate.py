"""Uncertainty intervals for binary pass-rate estimates."""

from math import sqrt
from statistics import NormalDist

from evalid.domain.analysis import WilsonInterval


def wilson_interval(
    successes: int,
    trials: int,
    confidence_level: float = 0.95,
) -> WilsonInterval:
    """Calculate a two-sided Wilson score interval for a binomial proportion."""
    if trials <= 0:
        raise ValueError("Wilson interval requires at least one evaluated case.")
    if successes < 0 or successes > trials:
        raise ValueError("Success count must be between zero and the trial count.")
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")

    estimate = successes / trials
    z_score = NormalDist().inv_cdf(0.5 + confidence_level / 2)
    z_squared = z_score**2
    denominator = 1 + z_squared / trials
    center = (estimate + z_squared / (2 * trials)) / denominator
    margin = (
        z_score
        * sqrt(estimate * (1 - estimate) / trials + z_squared / (4 * trials**2))
        / denominator
    )
    return WilsonInterval(
        successes=successes,
        trials=trials,
        confidence_level=confidence_level,
        estimate=estimate,
        lower=0.0 if successes == 0 else max(0.0, center - margin),
        upper=1.0 if successes == trials else min(1.0, center + margin),
    )
