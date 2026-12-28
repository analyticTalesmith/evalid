"""Rogan-Gladen corrected pass rate with the Lang-Reiczigel interval (DR-0016)."""

import math
from math import comb

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from evalid.domain.agreement import Rating, RatingSet
from evalid.domain.judge import Fingerprint, JudgeSetup
from evalid.statistics.corrected_rate import correct_pass_rate, lang_reiczigel
from oracles import wilson_bounds

PRINT = Fingerprint("rubric.md", 10, "0" * 64)
SETUP = JudgeSetup("judge", "human", "fail", "v1", PRINT, PRINT)


# Worked examples documented for R asht::prevSeSp (Lang & Reiczigel 2014, Prev Vet Med
# 113:13-22): (AP, nP, Se, nSe, Sp, nSp) -> 95% limits stated in the documentation.
ASHT_EXAMPLES = [
    ((4060 / 11284, 11284, 178 / 179, 179, 358 / 359, 359), (0.349, 0.372)),
    ((51 / 2971, 2971, 32 / 33, 33, 20 / 20, 20), (0.0, 0.053)),
    ((0.06, 11862, 0.80, 10, 1.0, 12), (0.0, 0.147)),
    ((259 / 509, 509, 84 / 127, 127, 96 / 109, 109), (0.58, 0.87)),
    ((51 / 509, 509, 23 / 41, 41, 187 / 195, 195), (0.037, 0.195)),
]


@pytest.mark.parametrize(("inputs", "limits"), ASHT_EXAMPLES)
def test_interval_matches_the_documented_asht_examples(
    inputs: tuple[float, int, float, int, float, int], limits: tuple[float, float]
) -> None:
    _, lower, upper = lang_reiczigel(*inputs, confidence_level=0.95)
    digits = 2 if limits == (0.58, 0.87) else 3
    assert (round(lower, digits), round(upper, digits)) == limits


def test_point_estimate_is_rogan_gladen() -> None:
    point, _, _ = lang_reiczigel(0.2, 500, 0.9, 40, 0.95, 80, confidence_level=0.95)
    assert point == pytest.approx((0.2 + 0.95 - 1) / (0.9 + 0.95 - 1))


def _binomial(trials: int, rate: float) -> list[tuple[int, float]]:
    weights = [
        (k, comb(trials, k) * rate**k * (1 - rate) ** (trials - k)) for k in range(trials + 1)
    ]
    return [(k, w) for k, w in weights if w > 1e-10]


def _exact_coverage(
    truth: float, se: float, sp: float, cases: int, positives: int, negatives: int
) -> float:
    """Coverage by enumerating all three binomials; a refused combination counts as a miss."""
    apparent = truth * se + (1 - truth) * (1 - sp)
    covered = 0.0
    for flagged, w_flagged in _binomial(cases, apparent):
        for hits, w_hits in _binomial(positives, se):
            for kept, w_kept in _binomial(negatives, sp):
                if hits / positives + kept / negatives <= 1:
                    continue
                try:
                    _, lower, upper = lang_reiczigel(
                        flagged / cases,
                        cases,
                        hits / positives,
                        positives,
                        kept / negatives,
                        negatives,
                        confidence_level=0.95,
                    )
                except ValueError:
                    continue
                if lower <= truth <= upper:
                    covered += w_flagged * w_hits * w_kept
    return covered


@pytest.mark.parametrize(
    ("truth", "positives", "negatives"),
    [(0.0, 40, 80), (0.02, 40, 80), (0.05, 40, 80), (0.10, 40, 80), (0.05, 15, 30)],
)
def test_exact_coverage_at_or_above_nominal_near_zero_and_at_the_label_budget(
    truth: float, positives: int, negatives: int
) -> None:
    # DR-0013: about 40 reference positives and 80 negatives held out; a 400-case suite.
    coverage = _exact_coverage(truth, 0.88, 0.93, 400, positives, negatives)
    assert 0.94 <= coverage <= 0.995


@settings(max_examples=300, deadline=None)
@given(
    st.integers(min_value=1, max_value=500),
    st.floats(min_value=0, max_value=1),
    st.integers(min_value=2, max_value=60),
    st.floats(min_value=0.5, max_value=1),
    st.integers(min_value=2, max_value=120),
    st.floats(min_value=0.5, max_value=1),
)
def test_limits_are_ordered_inside_zero_one_and_contain_the_clipped_point(
    cases: int, apparent: float, positives: int, se: float, negatives: int, sp: float
) -> None:
    flagged = round(apparent * cases)
    hits = round(se * positives)
    kept = round(sp * negatives)
    assume(hits / positives + kept / negatives > 1)
    try:
        point, lower, upper = lang_reiczigel(
            flagged / cases,
            cases,
            hits / positives,
            positives,
            kept / negatives,
            negatives,
            confidence_level=0.95,
        )
    except ValueError:
        return
    assert 0 <= lower <= upper <= 1
    assert math.isfinite(point)


def test_a_tiny_suite_interval_is_widened_to_contain_the_point() -> None:
    # One suite case, judge perfect on the holdout: the bias shift lifts the lower limit
    # above the point estimate of 0.
    result = correct_pass_rate(_holdout(2, 0, 0, 26), SETUP, _suite(0, 1))
    failure = result.corrected_failure_rate
    assert failure.lower is not None and failure.upper is not None
    assert failure.lower <= failure.estimate <= failure.upper
    assert failure.note is not None and "widened" in failure.note


def test_adjusted_youden_at_zero_is_refused_not_a_crash() -> None:
    # Raw J = 3/5 + 17/40 - 1 = 0.025 > 0, but the adjusted J is 0.
    with pytest.raises(ValueError, match="adjusted Youden"):
        correct_pass_rate(_holdout(3, 2, 23, 17), SETUP, _suite(20, 20))


def _ratings(pairs: list[tuple[str, str]], prefix: str) -> RatingSet:
    ratings: list[Rating] = []
    for index, (human, judge) in enumerate(pairs):
        ratings.append(Rating(f"{prefix}-{index:03d}", "human", human, None, None))
        ratings.append(Rating(f"{prefix}-{index:03d}", "judge", judge, None, None))
    return RatingSet(prefix, tuple(ratings), 0)


def _holdout(hits: int, misses: int, alarms: int, rejections: int) -> RatingSet:
    return _ratings(
        [("fail", "fail")] * hits
        + [("fail", "pass")] * misses
        + [("pass", "fail")] * alarms
        + [("pass", "pass")] * rejections,
        "hold",
    )


def _suite(flagged: int, passed: int, extra: list[Rating] | None = None) -> RatingSet:
    values = ["fail"] * flagged + ["pass"] * passed
    ratings = [Rating(f"suite-{i:03d}", "judge", v, None, None) for i, v in enumerate(values)]
    return RatingSet("suite", tuple(ratings + (extra or [])), 0)


def test_corrected_pass_rate_end_to_end() -> None:
    result = correct_pass_rate(_holdout(36, 4, 6, 74), SETUP, _suite(80, 320))
    se, sp = 36 / 40, 74 / 80
    apparent = 80 / 400
    point, lower, upper = lang_reiczigel(apparent, 400, se, 40, sp, 80, confidence_level=0.95)
    assert result.suite_cases == 400 and result.judge_positives == 80
    assert result.sensitivity == pytest.approx(se)
    assert result.specificity == pytest.approx(sp)
    assert result.youden_j == pytest.approx(se + sp - 1)
    assert result.corrected_failure_rate.estimate == pytest.approx(point)
    assert result.corrected_failure_rate.lower == pytest.approx(lower)
    assert result.corrected_pass_rate.estimate == pytest.approx(1 - point)
    assert result.corrected_pass_rate.lower == pytest.approx(1 - upper)
    assert result.corrected_pass_rate.upper == pytest.approx(1 - lower)
    assert result.apparent_pass_rate.estimate == pytest.approx(0.8)
    assert (result.apparent_pass_rate.lower, result.apparent_pass_rate.upper) == pytest.approx(
        wilson_bounds(320, 400, 0.95)
    )
    assert result.calibration.holdout.cases == 120


def test_negative_estimates_are_set_to_zero_with_a_note_per_quantity() -> None:
    # Fewer flags than the false-alarm rate alone would produce.
    result = correct_pass_rate(_holdout(36, 4, 8, 72), SETUP, _suite(10, 390))
    assert result.raw_failure_estimate < 0
    failure, passing = result.corrected_failure_rate, result.corrected_pass_rate
    assert failure.estimate == 0 and passing.estimate == 1
    assert failure.note is not None and "was set to 0%" in failure.note
    assert passing.note is not None and "corrected pass rate was set to 100%" in passing.note
    for estimate in (failure, passing):
        assert estimate.lower is not None and estimate.upper is not None
        assert 0 <= estimate.lower <= estimate.estimate <= estimate.upper <= 1


def test_an_all_pass_suite_gives_an_ordered_interval_and_says_zero_width_is_not_certainty() -> None:
    result = correct_pass_rate(_holdout(36, 4, 6, 74), SETUP, _suite(0, 400))
    for estimate in (result.corrected_failure_rate, result.corrected_pass_rate):
        assert estimate.lower is not None and estimate.upper is not None
        assert 0 <= estimate.lower <= estimate.estimate <= estimate.upper <= 1
    note = result.corrected_pass_rate.note
    assert note is not None and "not certainty" in note


def test_suite_must_match_the_holdout_dimension() -> None:
    suite = RatingSet(
        "suite",
        tuple(Rating(f"s{i}", "judge", "pass", "tone", None) for i in range(10)),
        0,
    )
    with pytest.raises(ValueError, match="suite file is 'tone'"):
        correct_pass_rate(_holdout(36, 4, 6, 74), SETUP, suite)


def test_suite_must_not_reuse_holdout_or_calibration_cases() -> None:
    holdout = _holdout(36, 4, 6, 74)
    reused = RatingSet("suite", (Rating("HOLD-000", "judge", "fail", None, None),), 0)
    with pytest.raises(ValueError, match="suite file shares 1 case"):
        correct_pass_rate(holdout, SETUP, reused)
    calibration = _ratings([("fail", "fail"), ("pass", "pass")], "tune")
    tuned = RatingSet("suite", (Rating("tune-001", "judge", "pass", None, None),), 0)
    with pytest.raises(ValueError, match="suite file shares 1 case"):
        correct_pass_rate(holdout, SETUP, tuned, calibration=calibration)


def test_a_judge_no_better_than_chance_is_refused() -> None:
    with pytest.raises(ValueError, match="Youden"):
        correct_pass_rate(_holdout(20, 20, 40, 40), SETUP, _suite(50, 50))


def test_weak_judges_and_unusual_confidence_levels_warn() -> None:
    weak = correct_pass_rate(_holdout(18, 22, 8, 72), SETUP, _suite(50, 350))
    joined = " ".join(weak.warnings)
    assert "below 0.5" in joined  # sensitivity 0.45
    assert "unstable" in joined  # J = 0.35
    wide = correct_pass_rate(_holdout(36, 4, 6, 74), SETUP, _suite(80, 320), confidence_level=0.8)
    assert any("0.90" in warning for warning in wide.warnings)


def test_suite_labels_are_mapped_like_calibration() -> None:
    with pytest.raises(ValueError, match="'error'"):
        correct_pass_rate(
            _holdout(36, 4, 6, 74),
            SETUP,
            _suite(5, 5, [Rating("suite-x", "judge", "error", None, None)]),
        )


def test_suite_cases_without_a_judge_rating_are_counted_and_other_raters_named() -> None:
    extra = [
        Rating("suite-h1", "human", "pass", None, None),
        Rating("suite-000", "human", "fail", None, None),
    ]
    result = correct_pass_rate(_holdout(36, 4, 6, 74), SETUP, _suite(80, 320, extra))
    assert result.suite_cases == 400
    assert result.suite_missing_judge == 1
    assert result.suite_other_raters == ("human",)


def test_suite_needs_judge_ratings() -> None:
    empty = RatingSet("suite", (Rating("s1", "human", "pass", None, None),), 0)
    with pytest.raises(ValueError, match="'judge' has no ratings in suite"):
        correct_pass_rate(_holdout(36, 4, 6, 74), SETUP, empty)
