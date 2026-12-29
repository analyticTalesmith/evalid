"""Sample-size and precision planning before a study (US-26).

Plans use the same 95% two-sided interval convention as the comparison verdicts, so a
non-inferiority plan corresponds to a one-sided test at half the two-sided alpha.
"""

from math import ceil, log, sqrt
from statistics import NormalDist

from evalid.domain.analysis import SamplePlan
from evalid.domain.interpretation import confidence_text
from evalid.statistics.pass_rate import wilson_interval


def cases_for_zero_failure_claim(max_failure_rate: float, confidence_level: float = 0.95) -> int:
    """Smallest n where zero failures bound the true failure rate at or below the target."""
    if not 0 < max_failure_rate < 1:
        raise ValueError("The target failure rate must be between zero and one.")
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")
    return ceil(log(1 - confidence_level) / log(1 - max_failure_rate) - 1e-12)


def cases_for_pass_rate_precision(
    expected_rate: float, half_width: float, confidence_level: float = 0.95
) -> int:
    """Smallest n whose Wilson interval half-width at the expected rate meets the target."""
    if not 0 < expected_rate < 1:
        raise ValueError("The expected pass rate must be between zero and one.")
    if not 0 < half_width < 0.5:
        raise ValueError("The half-width must be between zero and 0.5.")
    cases = 1
    while True:
        interval = wilson_interval(round(expected_rate * cases), cases, confidence_level)
        if (interval.upper - interval.lower) / 2 <= half_width:
            return cases
        cases += 1


def paired_comparison_cases(
    discordant_rate: float,
    expected_difference: float,
    margin: float | None = None,
    power: float = 0.80,
    confidence_level: float = 0.95,
) -> SamplePlan:
    """Cases needed for a paired pass/fail comparison to reach the target power.

    Without a margin this is Connor's (1987) superiority formula for McNemar-type designs.
    With a margin it is the normal-approximation non-inferiority formula for a paired
    difference, n = (z_a + z_b)^2 (psi - d^2) / (d + margin)^2.
    """
    _check_paired_inputs(discordant_rate, expected_difference, power, confidence_level)
    z_alpha = NormalDist().inv_cdf(0.5 + confidence_level / 2)
    z_beta = NormalDist().inv_cdf(power)
    variance = discordant_rate - expected_difference**2
    assumptions = (
        f"discordant rate {discordant_rate:.0%} (share of cases whose outcome differs "
        "between versions)",
        f"expected difference {expected_difference * 100:+.1f} points",
        f"{power:.0%} power",
        f"{confidence_text(confidence_level)} two-sided interval",
    )
    if margin is None:
        if expected_difference <= 0:
            raise ValueError(
                "A superiority plan needs a positive expected difference; use a margin to "
                "plan a non-inferiority check."
            )
        raw = (
            z_alpha * sqrt(discordant_rate) + z_beta * sqrt(variance)
        ) ** 2 / expected_difference**2
        return SamplePlan(
            cases=max(1, ceil(raw - 1e-9)),
            method="Connor (1987) paired superiority",
            assumptions=assumptions,
        )
    if not 0 < margin < 1:
        raise ValueError("The margin must be a positive fraction below one, such as 0.05.")
    if expected_difference + margin <= 0:
        raise ValueError("The expected decline is at least as large as the margin.")
    raw = (z_alpha + z_beta) ** 2 * variance / (expected_difference + margin) ** 2
    return SamplePlan(
        cases=max(1, ceil(raw - 1e-9)),
        method="paired non-inferiority (normal approximation)",
        assumptions=(
            *assumptions,
            f"margin {margin * 100:.1f} points",
            "approximation; at low discordance (under about 5%) it can undershoot the "
            "target power, so add a margin of cases",
        ),
    )


def detectable_paired_difference(
    cases: int,
    discordant_rate: float,
    power: float = 0.80,
    confidence_level: float = 0.95,
) -> float | None:
    """Smallest improvement the suite detects with the target power, or None if none can be.

    A difference cannot exceed the discordant rate, so a small suite with little
    discordance may have no reliably detectable difference at all.
    """
    if cases < 1:
        raise ValueError("Cases must be positive.")
    _check_paired_inputs(discordant_rate, 0.0, power, confidence_level)

    def needed(difference: float) -> float:
        z_alpha = NormalDist().inv_cdf(0.5 + confidence_level / 2)
        z_beta = NormalDist().inv_cdf(power)
        return (
            z_alpha * sqrt(discordant_rate) + z_beta * sqrt(discordant_rate - difference**2)
        ) ** 2 / difference**2

    if needed(discordant_rate) > cases:
        return None
    low, high = 1e-9, discordant_rate
    for _ in range(200):
        middle = (low + high) / 2
        if needed(middle) > cases:
            low = middle
        else:
            high = middle
    return high


def smallest_checkable_margin(
    cases: int,
    discordant_rate: float,
    expected_difference: float = 0.0,
    power: float = 0.80,
    confidence_level: float = 0.95,
) -> float | None:
    """Smallest non-inferiority margin the suite can check at the target power.

    Inverts `paired_comparison_cases` with a margin. None if the margin would have to be 100
    points or more. Zero when the expected gain alone is enough.
    """
    if cases < 1:
        raise ValueError("Cases must be positive.")
    _check_paired_inputs(discordant_rate, expected_difference, power, confidence_level)
    z_total = NormalDist().inv_cdf(0.5 + confidence_level / 2) + NormalDist().inv_cdf(power)
    spread = sqrt(max(0.0, discordant_rate - expected_difference**2) / cases)
    margin = max(0.0, z_total * spread - expected_difference)
    return margin if margin < 1 else None


def _check_paired_inputs(
    discordant_rate: float, expected_difference: float, power: float, confidence_level: float
) -> None:
    if not 0 < discordant_rate <= 1:
        raise ValueError("The discordant rate must be greater than zero and at most one.")
    if abs(expected_difference) > discordant_rate:
        raise ValueError("The expected difference cannot exceed the discordant rate.")
    if not 0 < power < 1:
        raise ValueError("Power must be between zero and one.")
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")
