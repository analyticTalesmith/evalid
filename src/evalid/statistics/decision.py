"""Paired pass-rate difference intervals and predeclared-margin verdicts."""

from math import sqrt

from evalid.domain.analysis import DifferenceInterval, MarginDecision, Verdict
from evalid.domain.interpretation import confidence_text
from evalid.statistics.pass_rate import wilson_interval


def newcombe_paired_difference(
    baseline: tuple[bool, ...],
    candidate: tuple[bool, ...],
    confidence_level: float = 0.95,
) -> DifferenceInterval:
    """Newcombe (1998) hybrid score interval, method 10, for a paired difference.

    The difference is candidate pass rate minus baseline pass rate on the same cases. The
    interval combines Wilson intervals for each marginal rate with the observed pairing
    correlation, using Newcombe's continuity-corrected phi when the correlation is positive.
    """
    if not baseline or len(baseline) != len(candidate):
        raise ValueError("Paired difference requires non-empty aligned outcome pairs.")
    pairs = tuple(zip(baseline, candidate, strict=True))
    both = sum(old and new for old, new in pairs)
    baseline_only = sum(old and not new for old, new in pairs)
    candidate_only = sum(new and not old for old, new in pairs)
    neither = len(pairs) - both - baseline_only - candidate_only
    count = len(pairs)

    candidate_passes = both + candidate_only
    baseline_passes = both + baseline_only
    candidate_rate = candidate_passes / count
    baseline_rate = baseline_passes / count
    candidate_interval = wilson_interval(candidate_passes, count, confidence_level)
    baseline_interval = wilson_interval(baseline_passes, count, confidence_level)
    phi = _newcombe_phi(both, candidate_only, baseline_only, neither)

    lower_distance = sqrt(
        max(
            0.0,
            (candidate_rate - candidate_interval.lower) ** 2
            - 2
            * phi
            * (candidate_rate - candidate_interval.lower)
            * (baseline_interval.upper - baseline_rate)
            + (baseline_interval.upper - baseline_rate) ** 2,
        )
    )
    upper_distance = sqrt(
        max(
            0.0,
            (candidate_interval.upper - candidate_rate) ** 2
            - 2
            * phi
            * (candidate_interval.upper - candidate_rate)
            * (baseline_rate - baseline_interval.lower)
            + (baseline_rate - baseline_interval.lower) ** 2,
        )
    )
    difference = (candidate_only - baseline_only) / count  # exact for one-way flips
    return DifferenceInterval(
        estimate=difference,
        lower=max(-1.0, difference - lower_distance),
        upper=min(1.0, difference + upper_distance),
        confidence_level=confidence_level,
        method="Newcombe hybrid score interval (paired, method 10)",
    )


def insufficient_evidence(
    interval: DifferenceInterval, margin: float | None, reason: str
) -> MarginDecision:
    """An inconclusive decision for an interval that cannot support a verdict."""
    return MarginDecision(
        "inconclusive",
        margin,
        interval,
        f"No verdict: {reason} This is not evidence of no change.",
        no_verdict=True,
    )


def _newcombe_phi(both: int, candidate_only: int, baseline_only: int, neither: int) -> float:
    count = both + candidate_only + baseline_only + neither
    denominator = sqrt(
        (both + candidate_only)
        * (baseline_only + neither)
        * (both + baseline_only)
        * (candidate_only + neither)
    )
    if denominator == 0:
        return 0.0
    cross = both * neither - candidate_only * baseline_only
    if cross > 0:
        return max(cross - count / 2, 0.0) / denominator
    return cross / denominator


def margin_verdict(interval: DifferenceInterval, margin: float | None) -> MarginDecision:
    """Classify a candidate-minus-baseline interval against a predeclared margin.

    - improved: the whole interval is above zero.
    - non_inferior: the interval's lower limit lies strictly above minus the margin, so it
      rules out a decline as large as the margin (the usual non-inferiority test, whose null
      hypothesis is a decline of the margin or more).
    - equivalent: the whole interval lies strictly within the margin on both sides, so it rules
      out a change of the margin or more in either direction (two one-sided tests, each at
      half the interval's alpha). An interval entirely above zero is still `improved`.
    - regressed: the whole interval is below zero and a decline of the margin or more is
      still possible.

    Limits are compared strictly: a limit exactly on zero or on minus the margin does not
    clear it (DR-0037 amendment of 2026-12-16).
    - inconclusive: anything else, including every case with no margin and an interval
      that spans zero.
    """
    if margin is not None and not 0 < margin < 1:
        raise ValueError("The margin must be a positive fraction below one, such as 0.05.")
    level = f"{confidence_text(interval.confidence_level)}"
    if interval.lower > 0:
        return MarginDecision(
            "improved",
            margin,
            interval,
            f"The {level} interval lies entirely above no change: the data indicate the "
            "candidate is better.",
        )
    if margin is not None and interval.lower > -margin:
        points = f"{margin * 100:.1f} percentage points"
        verdict: Verdict = "equivalent" if interval.upper < margin else "non_inferior"
        explanation = (
            f"The {level} interval rules out a change, up or down, as large as the predeclared "
            f"margin of {points}: the two are about the same, to within the margin."
            if verdict == "equivalent"
            else f"The {level} interval rules out a decline larger than the predeclared margin "
            f"of {points}: the candidate is not worse by more than the margin."
        )
        if interval.upper < 0:
            explanation += (
                " The interval also excludes no change, which indicates a decline, but one "
                "smaller than the margin you said would matter."
            )
        return MarginDecision(verdict, margin, interval, explanation)
    if interval.upper < 0:
        return MarginDecision(
            "regressed",
            margin,
            interval,
            f"The {level} interval lies entirely below no change: the data indicate the "
            "candidate is worse.",
        )
    if margin is None:
        explanation = (
            f"The {level} interval includes no change. No practical margin was declared, so "
            "the result cannot show the candidate is safe to ship; declare a margin before "
            "running to allow a non-inferiority decision. This is not evidence of no change."
        )
    else:
        explanation = (
            f"The {level} interval includes both no change and a decline larger than the "
            f"{margin * 100:.1f}-point margin. This is not evidence of no change; more cases "
            "or repeated runs are needed to decide."
        )
    return MarginDecision("inconclusive", margin, interval, explanation)
