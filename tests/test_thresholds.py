"""US-39: a declared error-cost profile changes the proposed threshold (DR-0010)."""

from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from evalid.domain.thresholds import (
    ErrorCostProfile,
    ProfileRecommendation,
    ScoredCase,
    ScoredRun,
    ThresholdResult,
    resolve_profile,
)
from evalid.statistics.thresholds import analyze_thresholds, youden_threshold
from oracles import clopper_pearson_upper, wilson_bounds

POSITIVES = [0.9, 0.85, 0.8, 0.7, 0.65, 0.4]
NEGATIVES = [0.75, 0.5, 0.3, 0.2, 0.1, 0.05]


def _run(
    positives: list[float] = POSITIVES,
    negatives: list[float] = NEGATIVES,
    extra: tuple[ScoredCase, ...] = (),
    label: str = "scores",
) -> ScoredRun:
    cases = tuple(
        ScoredCase(f"{label}-p-{index}", positive=True, score=score, status="ok")
        for index, score in enumerate(positives)
    ) + tuple(
        ScoredCase(f"{label}-n-{index}", positive=False, score=score, status="ok")
        for index, score in enumerate(negatives)
    )
    return ScoredRun(label=label, positive_label="unsafe", cases=cases + extra)


def _by_profile(
    profile: ErrorCostProfile = "balanced",
) -> tuple[ThresholdResult, dict[str, ProfileRecommendation]]:
    result = analyze_thresholds(_run(), profile)
    return result, {item.profile: item for item in result.recommendations}


def test_each_profile_proposes_its_own_threshold() -> None:
    _, proposals = _by_profile()

    assert proposals["must-never-miss"].point is not None
    assert proposals["must-never-miss"].point.threshold == 0.4
    assert proposals["must-never-falsely-flag"].point is not None
    assert proposals["must-never-falsely-flag"].point.threshold == 0.8
    assert proposals["balanced"].point is not None
    assert proposals["balanced"].point.threshold == 0.65
    assert proposals["ranked-not-gated"].point is None


def test_operating_point_counts_follow_the_flag_rule() -> None:
    _, proposals = _by_profile()

    miss = proposals["must-never-miss"].point
    assert miss is not None
    assert (miss.true_positives, miss.false_negatives) == (6, 0)
    assert (miss.false_positives, miss.true_negatives) == (2, 4)
    flag = proposals["must-never-falsely-flag"].point
    assert flag is not None
    assert (flag.true_positives, flag.false_negatives, flag.false_positives) == (3, 3, 0)


def test_balanced_ties_go_to_the_higher_threshold() -> None:
    """Youden's J is 0.667 at both 0.65 and 0.4; the higher threshold flags fewer cases."""
    _, proposals = _by_profile()

    assert proposals["balanced"].point is not None
    assert proposals["balanced"].point.threshold == 0.65


def test_rates_carry_wilson_intervals_and_exact_upper_bounds() -> None:
    _, proposals = _by_profile()

    point = proposals["must-never-falsely-flag"].point
    assert point is not None
    assert point.sensitivity is not None
    lower, upper = wilson_bounds(3, 6, 0.95)
    assert (point.sensitivity.lower, point.sensitivity.upper) == pytest.approx(
        (lower, upper), abs=1e-9
    )
    assert point.false_flag_bound is not None
    assert point.false_flag_bound.upper == pytest.approx(
        clopper_pearson_upper(0, 6, 0.95), abs=1e-9
    )
    assert point.miss_bound is not None
    assert point.miss_bound.upper == pytest.approx(clopper_pearson_upper(3, 6, 0.95), abs=1e-7)


def test_the_declared_profile_is_marked_and_all_four_are_shown() -> None:
    result, proposals = _by_profile("must-never-miss")

    assert result.profile == "must-never-miss"
    assert set(proposals) == {
        "must-never-miss",
        "must-never-falsely-flag",
        "balanced",
        "ranked-not-gated",
    }
    assert "stakeholder choice" in result.profile_note


def test_selection_on_the_same_cases_is_called_out() -> None:
    _, proposals = _by_profile()

    assert "chosen on these cases" in proposals["must-never-miss"].rationale


def test_flag_nothing_when_no_score_separates_negatives() -> None:
    result = analyze_thresholds(
        _run(positives=[0.2, 0.5], negatives=[0.9, 0.1]), "must-never-falsely-flag"
    )

    proposal = next(
        item for item in result.recommendations if item.profile == "must-never-falsely-flag"
    )
    assert proposal.point is not None
    assert proposal.point.threshold is None
    assert proposal.point.true_positives == 0
    assert "flag nothing" in proposal.rule


def test_holdout_applies_the_same_thresholds_to_unseen_cases() -> None:
    holdout = _run(positives=[0.95, 0.5, 0.3], negatives=[0.6, 0.2], label="holdout")

    result = analyze_thresholds(_run(), "must-never-miss", holdout=holdout)

    proposal = next(item for item in result.recommendations if item.profile == "must-never-miss")
    assert proposal.holdout is not None
    assert proposal.holdout.threshold == 0.4
    assert (proposal.holdout.true_positives, proposal.holdout.false_negatives) == (2, 1)
    assert result.holdout_label == "holdout"


def test_errors_and_unusable_scores_are_excluded_and_counted() -> None:
    extra = (
        ScoredCase("e-1", positive=True, score=None, status="error"),
        ScoredCase("u-1", positive=False, score=None, status="ok"),
        ScoredCase("u-2", positive=True, score=None, status="ok"),
    )

    result = analyze_thresholds(_run(extra=extra), "balanced")

    assert (result.positives, result.negatives) == (6, 6)
    assert result.excluded_errors == 1
    assert result.unusable_scores == 2


def test_both_classes_are_required() -> None:
    with pytest.raises(ValueError, match="both positive and negative"):
        analyze_thresholds(_run(negatives=[]), "balanced")


@pytest.mark.parametrize(
    ("flag", "declared", "expected"),
    [
        ("must-never-miss", (), ("must-never-miss", "command line")),
        (None, ("balanced",), ("balanced", "suite metadata")),
        ("balanced", ("balanced",), ("balanced", "command line and suite metadata")),
    ],
)
def test_profile_resolution(
    flag: str | None, declared: tuple[str, ...], expected: tuple[str, str]
) -> None:
    assert resolve_profile(flag, declared) == expected


@pytest.mark.parametrize(
    ("flag", "declared", "message"),
    [
        (None, (), "Declare an error-cost profile"),
        ("balanced", ("must-never-miss",), "conflicts"),
        (None, ("balanced", "must-never-miss"), "more than one"),
        ("cheapest", (), "Unknown error-cost profile"),
        (None, ("cheapest",), "Unknown error-cost profile"),
    ],
)
def test_profile_resolution_refuses_to_guess(
    flag: str | None, declared: tuple[str, ...], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        resolve_profile(flag, declared)


def _proposal(result: ThresholdResult, profile: str) -> ProfileRecommendation:
    return next(item for item in result.recommendations if item.profile == profile)


def test_a_holdout_that_shares_cases_with_the_run_is_refused() -> None:
    with pytest.raises(ValueError, match="shares 12 case IDs"):
        analyze_thresholds(_run(), "balanced", holdout=_run())


def test_holdout_exclusions_are_counted() -> None:
    holdout = _run(
        positives=[0.9],
        negatives=[0.1],
        label="holdout",
        extra=(ScoredCase("h-e", positive=True, score=None, status="error"),),
    )

    result = analyze_thresholds(_run(), "balanced", holdout=holdout)

    assert (result.holdout_excluded_errors, result.holdout_unusable_scores) == (1, 0)


def test_float_rounding_does_not_break_youden_ties() -> None:
    """J is exactly 1/6 at 0.8 and at 0.1; float J used to pick 0.1 and flag 18 of 20."""
    scores = (
        (0.3, 0.9, 0.3, 0.1, 0.8, 0.5, 0.2, 0.1),
        (0.0, 0.5, 0.6, 0.5, 0.4, 0.0, 0.9, 0.6, 0.6, 0.6, 0.5, 0.4),
    )

    threshold, tied = youden_threshold(scores)

    assert threshold == 0.8
    assert 0.1 in tied


def _exact_youden(scores: tuple[tuple[float, ...], tuple[float, ...]]) -> float | None:
    positives, negatives = scores
    best: tuple[Fraction, float] | None = None
    for t in set((*positives, *negatives)):
        j = Fraction(sum(s >= t for s in positives), len(positives)) + Fraction(
            sum(s < t for s in negatives), len(negatives)
        )
        if best is None or j > best[0] or (j == best[0] and t > best[1]):
            best = (j, t)
    assert best is not None
    return best[1] if best[0] > 1 else None


grid = st.sampled_from([0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9])


@given(st.lists(grid, min_size=1, max_size=12), st.lists(grid, min_size=1, max_size=12))
def test_youden_matches_exact_fraction_arithmetic(
    positives: list[float], negatives: list[float]
) -> None:
    scores = (tuple(positives), tuple(negatives))
    assert youden_threshold(scores)[0] == _exact_youden(scores)


def test_a_youden_tie_is_reported() -> None:
    result = analyze_thresholds(_run(), "balanced")

    assert "J ties at 0.4" in _proposal(result, "balanced").rationale
    assert "one miss weighs as much as 1 false flags" in _proposal(result, "balanced").rationale


@pytest.mark.parametrize(
    ("positives", "negatives"),
    [([0.5, 0.5], [0.5, 0.5]), ([0.1, 0.2], [0.8, 0.9])],
    ids=["all-equal", "inverted"],
)
def test_balanced_refuses_a_threshold_when_scores_carry_no_signal(
    positives: list[float], negatives: list[float]
) -> None:
    result = analyze_thresholds(_run(positives=positives, negatives=negatives), "balanced")

    balanced = _proposal(result, "balanced")
    assert balanced.point is None
    assert "no informative threshold" in balanced.rule


def test_the_printed_rule_keeps_the_exact_threshold() -> None:
    """A rounded rule (>= 0.123457) would miss the positive at 0.1234567."""
    result = analyze_thresholds(
        _run(positives=[0.1234567, 0.9], negatives=[0.1234561, 0.05]), "must-never-miss"
    )

    assert _proposal(result, "must-never-miss").rule == "flag when score >= 0.1234567"
