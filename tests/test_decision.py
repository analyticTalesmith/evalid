"""Paired pass-rate difference interval and predeclared-margin verdicts (US-15, US-37)."""

import random

import pytest

from evalid.domain.analysis import DifferenceInterval
from evalid.statistics.decision import margin_verdict, newcombe_paired_difference
from oracles import newcombe_method_10


def _outcomes(
    both: int, baseline_only: int, candidate_only: int, neither: int
) -> tuple[tuple[bool, ...], tuple[bool, ...]]:
    baseline = (True,) * (both + baseline_only) + (False,) * (candidate_only + neither)
    candidate = (
        (True,) * both + (False,) * baseline_only + (True,) * candidate_only + (False,) * neither
    )
    return baseline, candidate


def test_newcombe_interval_reports_candidate_minus_baseline_and_contains_estimate() -> None:
    baseline, candidate = _outcomes(both=6, baseline_only=1, candidate_only=4, neither=3)

    interval = newcombe_paired_difference(baseline, candidate, 0.95)

    assert interval.estimate == pytest.approx(3 / 14)
    assert -1 <= interval.lower < interval.estimate < interval.upper <= 1
    assert interval.confidence_level == 0.95
    assert "Newcombe" in interval.method


def test_newcombe_matches_published_worked_example() -> None:
    """Newcombe (1998), Stat Med 17:2635, Table II example (a): cells 36, 12, 2, 0.

    Published method-10 limits 0.0569 to 0.3404. The values were recalled independently by
    the author and a reviewer and match this implementation; confirm against the paper.
    """
    baseline, candidate = _outcomes(both=36, baseline_only=2, candidate_only=12, neither=0)

    interval = newcombe_paired_difference(baseline, candidate, 0.95)

    assert interval.estimate == pytest.approx(0.2)
    assert interval.lower == pytest.approx(0.0569, abs=5e-5)
    assert interval.upper == pytest.approx(0.3404, abs=5e-5)


@pytest.mark.parametrize(
    "cells",
    [(30, 3, 1, 16), (10, 2, 5, 20), (5, 0, 0, 5), (40, 1, 9, 0), (12, 6, 2, 30)],
)
def test_newcombe_matches_a_plain_transcription_including_the_phi_correction(
    cells: tuple[int, int, int, int],
) -> None:
    both, candidate_only, baseline_only, neither = cells
    baseline, candidate = _outcomes(both, baseline_only, candidate_only, neither)
    expected_lower, expected_upper = newcombe_method_10(
        both, candidate_only, baseline_only, neither, 0.95
    )

    interval = newcombe_paired_difference(baseline, candidate, 0.95)

    assert interval.lower == pytest.approx(expected_lower, abs=1e-12)
    assert interval.upper == pytest.approx(expected_upper, abs=1e-12)


def test_newcombe_interval_is_symmetric_when_runs_are_identical() -> None:
    baseline, candidate = _outcomes(both=10, baseline_only=0, candidate_only=0, neither=10)

    interval = newcombe_paired_difference(baseline, candidate, 0.95)

    assert interval.estimate == 0
    assert interval.lower == pytest.approx(-interval.upper)
    assert interval.lower < 0 < interval.upper


def test_newcombe_interval_narrows_as_paired_sample_grows() -> None:
    small = newcombe_paired_difference(*_outcomes(4, 1, 2, 3), 0.95)
    large = newcombe_paired_difference(*_outcomes(40, 10, 20, 30), 0.95)

    assert (large.upper - large.lower) < (small.upper - small.lower)


def test_newcombe_interval_rejects_unaligned_outcomes() -> None:
    with pytest.raises(ValueError, match="aligned"):
        newcombe_paired_difference((True, False), (True,), 0.95)


def test_newcombe_interval_has_near_nominal_coverage_by_simulation() -> None:
    """Monte Carlo coverage check (DR-0006: no library oracle implements this interval).

    Newcombe (1998) reports coverage close to nominal for method 10. With a seeded
    simulation of 2,000 paired samples of n = 40, coverage should fall near 95%.
    """
    rng = random.Random(20261213)
    cell_probabilities = (0.55, 0.10, 0.15, 0.20)  # both, baseline-only, candidate-only, neither
    true_difference = cell_probabilities[2] - cell_probabilities[1]
    covered = 0
    simulations = 2_000
    for _ in range(simulations):
        counts = [0, 0, 0, 0]
        for _ in range(40):
            draw = rng.random()
            cumulative = 0.0
            for cell, probability in enumerate(cell_probabilities):
                cumulative += probability
                if draw < cumulative:
                    counts[cell] += 1
                    break
            else:
                counts[3] += 1
        interval = newcombe_paired_difference(*_outcomes(*counts), 0.95)
        covered += interval.lower <= true_difference <= interval.upper

    assert 0.93 <= covered / simulations <= 0.975


def _interval(lower: float, upper: float) -> DifferenceInterval:
    return DifferenceInterval(
        estimate=(lower + upper) / 2,
        lower=lower,
        upper=upper,
        confidence_level=0.95,
        method="test interval",
    )


@pytest.mark.parametrize(
    ("lower", "upper", "margin", "verdict"),
    [
        (0.02, 0.30, 0.05, "improved"),
        (-0.03, 0.20, 0.05, "non_inferior"),
        (-0.04, -0.01, 0.05, "equivalent"),
        (-0.03, 0.04, 0.05, "equivalent"),
        (0.01, 0.04, 0.05, "improved"),
        (-0.01, 0.01, None, "inconclusive"),
        (-0.20, -0.01, 0.05, "regressed"),
        (-0.20, 0.10, 0.05, "inconclusive"),
        (0.02, 0.30, None, "improved"),
        (-0.03, 0.20, None, "inconclusive"),
        (-0.20, -0.01, None, "regressed"),
    ],
)
def test_margin_verdict_classifies_the_interval(
    lower: float, upper: float, margin: float | None, verdict: str
) -> None:
    decision = margin_verdict(_interval(lower, upper), margin)

    assert decision.verdict == verdict
    assert decision.margin == margin


def test_verdict_without_margin_never_claims_non_inferiority() -> None:
    decision = margin_verdict(_interval(-0.01, 0.01), None)

    assert decision.verdict == "inconclusive"
    assert "margin" in decision.explanation.lower()


def test_inconclusive_verdict_does_not_claim_no_effect() -> None:
    decision = margin_verdict(_interval(-0.20, 0.10), 0.05)

    assert "not evidence of no change" in decision.explanation
    assert "more cases" in decision.explanation


def test_small_real_decline_within_margin_is_called_out() -> None:
    decision = margin_verdict(_interval(-0.04, -0.01), 0.05)

    assert decision.verdict == "equivalent"
    assert "smaller than the margin" in decision.explanation


@pytest.mark.parametrize("margin", [0.0, -0.05, 1.0, 1.5])
def test_margin_must_be_a_positive_fraction_below_one(margin: float) -> None:
    with pytest.raises(ValueError, match="margin"):
        margin_verdict(_interval(-0.1, 0.1), margin)
