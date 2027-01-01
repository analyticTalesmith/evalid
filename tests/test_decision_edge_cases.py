"""Edge cases for the paired difference interval and margin verdicts, found by mutation
testing (DR-0041).

Boundary behaviour pinned here: the verdict follows the interval strictly, as recorded in
the DR-0037 amendment of 2026-12-16. An interval that only touches zero does not exclude
it, and an interval whose lower limit equals minus the margin has not ruled out a decline
of the margin. This is the usual non-inferiority convention (the null hypothesis is a
decline of the margin or more) and the conservative reading for a ship decision.
"""

import pytest

from evalid.domain.analysis import DifferenceInterval
from evalid.statistics.decision import (
    insufficient_evidence,
    margin_verdict,
    newcombe_paired_difference,
)
from oracles import newcombe_method_10


def _outcomes(
    both: int, baseline_only: int, candidate_only: int, neither: int
) -> tuple[tuple[bool, ...], tuple[bool, ...]]:
    baseline = (True,) * (both + baseline_only) + (False,) * (candidate_only + neither)
    candidate = (
        (True,) * both + (False,) * baseline_only + (True,) * candidate_only + (False,) * neither
    )
    return baseline, candidate


def _interval(lower: float, upper: float, confidence_level: float = 0.95) -> DifferenceInterval:
    return DifferenceInterval(
        estimate=(lower + upper) / 2,
        lower=lower,
        upper=upper,
        confidence_level=confidence_level,
        method="test interval",
    )


@pytest.mark.parametrize("confidence_level", [0.8, 0.9, 0.99])
@pytest.mark.parametrize("cells", [(30, 3, 1, 16), (10, 2, 5, 20), (6, 1, 4, 3)])
def test_newcombe_honours_the_requested_confidence_level(
    cells: tuple[int, int, int, int], confidence_level: float
) -> None:
    both, candidate_only, baseline_only, neither = cells
    baseline, candidate = _outcomes(both, baseline_only, candidate_only, neither)
    expected_lower, expected_upper = newcombe_method_10(
        both, candidate_only, baseline_only, neither, confidence_level
    )

    interval = newcombe_paired_difference(baseline, candidate, confidence_level)

    assert interval.confidence_level == confidence_level
    assert interval.lower == pytest.approx(expected_lower, abs=1e-12)
    assert interval.upper == pytest.approx(expected_upper, abs=1e-12)


@pytest.mark.parametrize(
    "cells",
    [
        (1, 1, 1, 2),  # cross product 1, below n / 2 = 2.5: only the floor keeps it at 0
        (1, 0, 0, 1),  # cross product 1 equals n / 2: corrected to exactly 0
        (2, 1, 1, 2),  # cross product 3 equals n / 2
        (3, 1, 1, 3),  # cross product 8 above n / 2
        (1, 1, 1, 0),  # negative association
    ],
)
def test_newcombe_phi_correction_is_floored_at_zero_for_weak_positive_association(
    cells: tuple[int, int, int, int],
) -> None:
    both, candidate_only, baseline_only, neither = cells
    baseline, candidate = _outcomes(both, baseline_only, candidate_only, neither)
    expected_lower, expected_upper = newcombe_method_10(
        both, candidate_only, baseline_only, neither, 0.95
    )

    interval = newcombe_paired_difference(baseline, candidate, 0.95)

    assert interval.lower == pytest.approx(max(-1.0, expected_lower), abs=1e-12)
    assert interval.upper == pytest.approx(min(1.0, expected_upper), abs=1e-12)


def test_newcombe_limits_never_leave_the_range_of_a_difference_in_proportions() -> None:
    worst = newcombe_paired_difference(*_outcomes(0, 10, 0, 0), 0.95)
    best = newcombe_paired_difference(*_outcomes(0, 0, 10, 0), 0.95)

    assert worst.estimate == -1.0
    assert worst.lower == -1.0
    assert best.estimate == 1.0
    assert best.upper == 1.0


def test_insufficient_evidence_keeps_the_margin_and_interval_and_never_decides() -> None:
    interval = _interval(-0.01, 0.4)

    decision = insufficient_evidence(interval, 0.05, "too few cases.")

    assert decision.verdict == "inconclusive"
    assert decision.margin == 0.05
    assert decision.interval is interval
    assert "too few cases." in decision.explanation
    assert "not evidence of no change" in decision.explanation
    assert insufficient_evidence(interval, None, "x").margin is None


def test_an_interval_that_only_touches_zero_is_not_an_improvement() -> None:
    touching = _interval(0.0, 0.2)

    assert margin_verdict(touching, 0.05).verdict == "non_inferior"
    assert margin_verdict(touching, None).verdict == "inconclusive"
    assert margin_verdict(_interval(1e-9, 0.2), None).verdict == "improved"


def test_an_interval_that_only_touches_zero_from_below_is_not_a_regression() -> None:
    touching = _interval(-0.2, 0.0)

    assert margin_verdict(touching, 0.05).verdict == "inconclusive"
    assert margin_verdict(touching, None).verdict == "inconclusive"
    assert margin_verdict(_interval(-0.2, -1e-9), None).verdict == "regressed"


def test_a_lower_limit_exactly_at_the_negative_margin_has_not_cleared_the_margin() -> None:
    assert margin_verdict(_interval(-0.05, 0.2), 0.05).verdict == "inconclusive"
    assert margin_verdict(_interval(-0.0499, 0.2), 0.05).verdict == "non_inferior"
    # Below zero as a whole but not past the margin's guarantee: still a regression.
    assert margin_verdict(_interval(-0.05, -0.01), 0.05).verdict == "regressed"


def test_an_upper_limit_exactly_at_the_margin_has_not_shown_equivalence() -> None:
    assert margin_verdict(_interval(-0.02, 0.05), 0.05).verdict == "non_inferior"
    assert margin_verdict(_interval(-0.02, 0.0499), 0.05).verdict == "equivalent"
    assert margin_verdict(_interval(-0.05, 0.02), 0.05).verdict == "inconclusive"


def test_a_passing_explanation_mentions_a_decline_only_when_the_interval_excludes_zero() -> None:
    spans_zero = margin_verdict(_interval(-0.03, 0.2), 0.05)
    touches_zero = margin_verdict(_interval(-0.03, 0.0), 0.05)
    below_zero = margin_verdict(_interval(-0.04, -0.01), 0.05)

    assert "excludes no change" not in spans_zero.explanation
    assert "excludes no change" not in touches_zero.explanation
    assert "excludes no change" in below_zero.explanation
    assert spans_zero.verdict == "non_inferior"
    assert "rules out a decline larger than the predeclared margin" in spans_zero.explanation
    for decision in (touches_zero, below_zero):
        assert decision.verdict == "equivalent"
        assert "rules out a change, up or down, as large as" in decision.explanation
    for decision in (spans_zero, touches_zero, below_zero):
        assert "5.0 percentage points" in decision.explanation


@pytest.mark.parametrize(
    ("lower", "upper", "margin"),
    [
        (0.02, 0.3, 0.05),
        (-0.03, 0.2, 0.05),
        (-0.2, -0.01, 0.05),
        (-0.2, 0.1, 0.05),
        (-0.2, 0.1, None),
    ],
)
def test_every_verdict_states_the_confidence_level_of_the_interval(
    lower: float, upper: float, margin: float | None
) -> None:
    decision = margin_verdict(_interval(lower, upper, 0.9), margin)

    assert "90%" in decision.explanation
    assert decision.interval.confidence_level == 0.9


def test_an_inconclusive_verdict_states_the_margin_in_points() -> None:
    decision = margin_verdict(_interval(-0.08, 0.03), 0.05)
    assert decision.verdict == "inconclusive"
    assert "a decline larger than the 5.0-point margin" in decision.explanation
