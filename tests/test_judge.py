"""US-25: a binary judge against a human reference (DR-0015)."""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from statistics import NormalDist

import pytest

from evalid.domain.agreement import Rating, RatingSet
from evalid.domain.judge import Fingerprint, JudgeSetup
from evalid.statistics.judge import calibrate_judge
from oracles import cohens_kappa_and_se, exact_mcnemar_p_value, wilson_bounds

PRINT = Fingerprint("rubric.md", 10, "0" * 64)
SETUP = JudgeSetup(
    judge="judge",
    reference="human",
    positive_label="fail",
    judge_version="llama3.2 rubric v1",
    rubric=PRINT,
    prompt=PRINT,
)


def _ratings(
    pairs: Sequence[tuple[str | None, str | None]],
    *,
    prefix: str = "case",
    case_types: Sequence[str | None] | None = None,
    extra: Mapping[str, Sequence[str | None]] | None = None,
    dimension: str | None = None,
) -> RatingSet:
    ratings: list[Rating] = []
    for index, (human, judge) in enumerate(pairs):
        case_id = f"{prefix}-{index:03d}"
        case_type = case_types[index] if case_types else None
        values: dict[str, str | None] = {"human": human, "judge": judge}
        for rater, column in (extra or {}).items():
            values[rater] = column[index]
        for rater, value in values.items():
            if value is not None:
                ratings.append(Rating(case_id, rater, value, dimension, case_type))
    return RatingSet("holdout", tuple(ratings), 0)


def _table(hits: int, misses: int, false_alarms: int, rejections: int) -> list[tuple[str, str]]:
    return (
        [("fail", "fail")] * hits
        + [("fail", "pass")] * misses
        + [("pass", "fail")] * false_alarms
        + [("pass", "pass")] * rejections
    )


def test_holdout_rates_counts_and_intervals_match_references() -> None:
    result = calibrate_judge(_ratings(_table(40, 8, 6, 66)), SETUP)
    held = result.holdout
    assert held.cases == 120
    assert (
        held.confusion.hits,
        held.confusion.misses,
        held.confusion.false_alarms,
        held.confusion.correct_rejections,
    ) == (40, 8, 6, 66)
    assert held.hit_rate is not None and held.hit_rate.estimate == pytest.approx(40 / 48)
    assert (held.hit_rate.lower, held.hit_rate.upper) == pytest.approx(wilson_bounds(40, 48, 0.95))
    assert held.false_alarm_rate is not None
    assert held.false_alarm_rate.estimate == pytest.approx(6 / 72)
    assert (held.false_alarm_rate.lower, held.false_alarm_rate.upper) == pytest.approx(
        wilson_bounds(6, 72, 0.95)
    )
    assert held.precision is not None and held.precision.estimate == pytest.approx(40 / 46)
    assert held.accuracy.estimate == pytest.approx(106 / 120)
    assert held.youden_j == pytest.approx(40 / 48 - 6 / 72)
    kappa, se = cohens_kappa_and_se([[40, 8], [6, 66]])
    z = NormalDist().inv_cdf(0.975)
    assert held.kappa is not None and held.kappa.estimate == pytest.approx(kappa)
    assert held.kappa.lower == pytest.approx(kappa - z * se)
    assert held.misses == tuple(f"case-{index:03d}" for index in range(40, 48))
    assert held.false_alarms == tuple(f"case-{index:03d}" for index in range(48, 54))
    assert result.warnings == ()


def test_setup_is_carried_into_the_result() -> None:
    result = calibrate_judge(_ratings(_table(40, 8, 6, 66)), SETUP)
    assert result.setup == SETUP
    assert result.holdout_label == "holdout"


def test_a_holdout_needs_reference_cases_of_both_classes() -> None:
    with pytest.raises(ValueError, match="reference negatives too"):
        calibrate_judge(_ratings([("fail", "fail")] * 5 + [("fail", "pass")]), SETUP)


def test_positive_label_must_be_a_reference_label_not_only_a_judge_label() -> None:
    pairs = [("FAIL", "fail")] * 5 + [("pass", "pass")] * 5
    with pytest.raises(ValueError, match="reference labels: 'FAIL', 'pass'"):
        calibrate_judge(_ratings(pairs), SETUP)


def test_judge_labels_the_reference_never_uses_are_refused() -> None:
    pairs = _table(5, 0, 1, 5) + [("fail", "error")] * 3
    with pytest.raises(ValueError, match="'error'.*abstention"):
        calibrate_judge(_ratings(pairs), SETUP)


def test_non_finite_judge_threshold_is_refused() -> None:
    pairs = [("fail", "0.9"), ("pass", "0.1")]
    for bad in (float("nan"), float("inf")):
        with pytest.raises(ValueError, match="finite"):
            calibrate_judge(_ratings(pairs), replace(SETUP, judge_threshold=bad))


def test_order_rater_scale_is_checked_on_its_own() -> None:
    pairs = _table(5, 1, 1, 5)
    scores: list[str | None] = ["0.9"] * 12
    setup = replace(SETUP, order_rater="judge-swapped")
    with pytest.raises(ValueError, match="judge-swapped.*numeric"):
        calibrate_judge(_ratings(pairs, extra={"judge-swapped": scores}), setup)


def test_kappa_is_not_shown_when_the_judge_gives_one_verdict() -> None:
    held = calibrate_judge(_ratings([("fail", "fail")] * 4 + [("pass", "fail")] * 6), SETUP)
    assert held.holdout.kappa is None
    assert held.holdout.kappa_note is not None and "not informative" in held.holdout.kappa_note


def test_missing_ratings_are_counted_and_excluded() -> None:
    pairs: list[tuple[str | None, str | None]] = [
        *_table(5, 1, 1, 5),
        (None, "fail"),
        ("pass", None),
    ]
    held = calibrate_judge(_ratings(pairs), SETUP).holdout
    assert held.cases == 12
    assert (held.missing_reference, held.missing_judge) == (1, 1)


def test_numeric_judge_scores_need_a_threshold_and_use_at_or_above() -> None:
    pairs = [("fail", "0.9"), ("fail", "0.5"), ("fail", "0.2"), ("pass", "0.5"), ("pass", "0.1")]
    with pytest.raises(ValueError, match="judge-threshold"):
        calibrate_judge(_ratings(pairs), SETUP)
    setup = replace(SETUP, judge_threshold=0.5)
    held = calibrate_judge(_ratings(pairs), setup).holdout
    assert (held.confusion.hits, held.confusion.misses) == (2, 1)
    assert (held.confusion.false_alarms, held.confusion.correct_rejections) == (1, 1)
    with pytest.raises(ValueError, match="number"):
        calibrate_judge(_ratings([("fail", "high"), ("pass", "0.1")]), setup)


def test_calibration_set_must_not_share_cases_with_the_holdout() -> None:
    holdout = _ratings(_table(5, 1, 1, 5), prefix="hold")
    overlapping = _ratings(_table(2, 0, 0, 2), prefix="hold")
    with pytest.raises(ValueError, match="shares 4 case"):
        calibrate_judge(holdout, SETUP, calibration=overlapping)
    separate = _ratings(_table(3, 1, 0, 4), prefix="tune")
    result = calibrate_judge(holdout, SETUP, calibration=separate)
    assert result.calibration is not None
    assert result.calibration.confusion.hits == 3
    assert result.calibration_label == "holdout"


def test_case_ids_differing_only_in_letter_case_count_as_shared() -> None:
    holdout = _ratings(_table(5, 1, 1, 5), prefix="case")
    shouting = _ratings(_table(1, 0, 0, 1), prefix="CASE")
    with pytest.raises(ValueError, match="ignoring letter case"):
        calibrate_judge(holdout, SETUP, calibration=shouting)


def test_a_case_shared_under_another_dimension_is_refused() -> None:
    holdout = RatingSet(
        "holdout",
        _ratings(_table(5, 1, 1, 5), dimension="allergen").ratings
        + _ratings([("pass", "pass")], prefix="tune", dimension="tone").ratings,
        0,
    )
    calibration = _ratings(_table(1, 0, 0, 1), prefix="tune", dimension="allergen")
    with pytest.raises(ValueError, match="in any dimension"):
        calibrate_judge(holdout, replace(SETUP, dimension="allergen"), calibration=calibration)


def test_calibration_from_another_dimension_is_refused() -> None:
    holdout = _ratings(_table(5, 1, 1, 5), dimension="allergen")
    calibration = _ratings(_table(1, 0, 0, 1), prefix="tune", dimension="tone")
    with pytest.raises(ValueError, match="'allergen' but the calibration file is 'tone'"):
        calibrate_judge(holdout, SETUP, calibration=calibration)


def test_calibration_file_gets_the_same_label_and_scale_checks() -> None:
    holdout = _ratings(_table(5, 1, 1, 5))
    scored = _ratings([("fail", "0.9"), ("pass", "0.1")], prefix="tune")
    with pytest.raises(ValueError, match="numeric scores"):
        calibrate_judge(holdout, SETUP, calibration=scored)
    abstaining = _ratings([("fail", "unsure"), ("pass", "pass")], prefix="tune")
    with pytest.raises(ValueError, match="'unsure'"):
        calibrate_judge(holdout, SETUP, calibration=abstaining)


def test_reference_and_judge_must_be_distinct_raters_present_in_the_file() -> None:
    ratings = _ratings(_table(5, 1, 1, 5))
    with pytest.raises(ValueError, match="must differ"):
        calibrate_judge(ratings, replace(SETUP, judge="human"))
    with pytest.raises(ValueError, match="'robot'"):
        calibrate_judge(ratings, replace(SETUP, judge="robot"))
    with pytest.raises(ValueError, match="positive"):
        calibrate_judge(ratings, replace(SETUP, positive_label="unsafe"))


def test_other_raters_are_named_and_ignored() -> None:
    ratings = _ratings(_table(5, 1, 1, 5), extra={"second-human": ["pass"] * 12})
    result = calibrate_judge(ratings, SETUP)
    assert result.other_raters == ("second-human",)


def test_case_type_rows_give_rates_with_intervals() -> None:
    pairs = _table(8, 2, 1, 9) + _table(3, 3, 4, 6)
    types: list[str] = ["simple"] * 20 + ["multi-day"] * 16
    result = calibrate_judge(_ratings(pairs, case_types=types), SETUP)
    rows = {row.case_type: row for row in result.by_case_type}
    assert rows["simple"].hit_rate is not None
    assert rows["simple"].hit_rate.estimate == pytest.approx(0.8)
    assert rows["multi-day"].false_alarm_rate is not None
    assert rows["multi-day"].false_alarm_rate.estimate == pytest.approx(0.4)
    multi_day_hits = rows["multi-day"].hit_rate
    assert multi_day_hits is not None
    assert (multi_day_hits.lower, multi_day_hits.upper) == pytest.approx(wilson_bounds(3, 6, 0.95))


def test_order_check_reports_flips_direction_and_exact_mcnemar() -> None:
    pairs = _table(10, 2, 2, 16)
    reordered: list[str | None] = [judge for _, judge in pairs]
    for index in (0, 1, 2, 3, 4, 20):  # five fail->pass, one pass->fail
        reordered[index] = "pass" if reordered[index] == "fail" else "fail"
    setup = replace(SETUP, order_rater="judge-swapped")
    result = calibrate_judge(_ratings(pairs, extra={"judge-swapped": reordered}), setup)
    check = result.order_check
    assert check is not None
    assert (check.cases, check.flips) == (30, 6)
    assert (check.positive_only_original, check.positive_only_reordered) == (5, 1)
    assert check.flip_rate.estimate == pytest.approx(0.2)
    assert check.p_value == pytest.approx(exact_mcnemar_p_value([[0, 5], [1, 0]]))
    assert result.other_raters == ()


def test_small_holdouts_warn() -> None:
    result = calibrate_judge(_ratings(_table(5, 1, 1, 5)), SETUP)
    joined = " ".join(result.warnings)
    assert "12 held-out cases" in joined
    assert "6 reference positives" in joined


def test_dimension_is_required_when_the_file_has_several() -> None:
    both = RatingSet(
        "holdout",
        _ratings(_table(5, 1, 1, 5), dimension="safety").ratings
        + _ratings(_table(5, 1, 1, 5), dimension="tone").ratings,
        0,
    )
    with pytest.raises(ValueError, match="--dimension"):
        calibrate_judge(both, SETUP)
    result = calibrate_judge(both, replace(SETUP, dimension="tone"))
    assert result.holdout.cases == 12
    with pytest.raises(ValueError, match="'style'"):
        calibrate_judge(both, replace(SETUP, dimension="style"))
