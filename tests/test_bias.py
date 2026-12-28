"""DR-0019 judge bias probes, checked against R's printed t tests and SciPy oracles."""

import random
from collections.abc import Sequence

import pytest

from evalid.domain.agreement import Rating, RatingSet
from evalid.domain.bias import CaseFacts, CaseFactsSet, ExactShare, ProbeSetup
from evalid.statistics.bias import (
    analyze_central_tendency,
    analyze_position,
    analyze_self_preference,
    analyze_verbosity,
    paired_t,
    pitman_morgan,
    welch_t,
)
from evalid.statistics.bounds import clopper_pearson_interval
from evalid.statistics.distributions import t_quantile, t_two_sided_p
from evalid.statistics.paired import exact_sign_test_p
from oracles import clopper_pearson, paired_test, pearson_p_value, welch_test
from oracles import t_cdf as scipy_t_cdf
from oracles import t_quantile as scipy_t_quantile

# Cushny and Peebles sleep data, as in R's datasets::sleep (extra hours of sleep).
SLEEP_1 = [0.7, -1.6, -0.2, -1.2, -0.1, 3.4, 3.7, 0.8, 0.0, 2.0]
SLEEP_2 = [1.9, 0.8, 1.1, 0.1, -0.1, 4.4, 5.5, 1.6, 4.6, 3.4]


def _v(value: float | None) -> float:
    assert value is not None
    return value


def _e(value: ExactShare | None) -> ExactShare:
    assert value is not None
    return value


# --- t distribution -------------------------------------------------------------------


@pytest.mark.parametrize("probability", [0.0005, 0.025, 0.5, 0.9, 0.975, 0.9995])
@pytest.mark.parametrize("df", [1, 2.5, 9, 17.776, 120, 5000])
def test_t_quantile_matches_scipy(probability: float, df: float) -> None:
    assert t_quantile(probability, df) == pytest.approx(
        scipy_t_quantile(probability, df), rel=1e-7, abs=1e-12
    )


@pytest.mark.parametrize(("statistic", "df"), [(0.0, 5), (-4.0621, 9), (1.86, 17.776), (12, 3)])
def test_two_sided_p_matches_scipy(statistic: float, df: float) -> None:
    expected = 2 * (1 - scipy_t_cdf(abs(statistic), df))
    assert t_two_sided_p(statistic, df) == pytest.approx(expected, rel=1e-7, abs=1e-15)


# --- R t.test on the sleep data (printed output) ----------------------------------------


def test_paired_t_reproduces_r_sleep_example() -> None:
    # R: t = -4.0621, df = 9, p-value = 0.002833, 95% CI -2.4598858 -0.7001142, mean -1.58
    result = paired_t([a - b for a, b in zip(SLEEP_1, SLEEP_2, strict=True)], 0.95)
    assert result.estimate == pytest.approx(-1.58)
    assert _v(result.statistic) == pytest.approx(-4.0621, abs=5e-5)
    assert result.df == 9
    assert _v(result.p_value) == pytest.approx(0.002833, abs=5e-7)
    assert _v(result.lower) == pytest.approx(-2.4598858, abs=5e-8)
    assert _v(result.upper) == pytest.approx(-0.7001142, abs=5e-8)


def test_welch_reproduces_r_sleep_example() -> None:
    # R: t = -1.8608, df = 17.776, p-value = 0.07939, 95% CI -3.3654832 0.2054832
    result = welch_t(SLEEP_1, SLEEP_2, 0.95)
    assert result.estimate == pytest.approx(0.75 - 2.33)
    assert _v(result.statistic) == pytest.approx(-1.8608, abs=5e-5)
    assert _v(result.df) == pytest.approx(17.776, abs=5e-4)
    assert _v(result.p_value) == pytest.approx(0.07939, abs=5e-6)
    assert _v(result.lower) == pytest.approx(-3.3654832, abs=5e-8)
    assert _v(result.upper) == pytest.approx(0.2054832, abs=5e-8)


@pytest.mark.parametrize("confidence_level", [0.8, 0.9, 0.99])
def test_t_tests_match_scipy_at_other_levels(confidence_level: float) -> None:
    rng = random.Random(int(confidence_level * 100))
    a = [rng.gauss(1, 2) for _ in range(13)]
    b = [rng.gauss(0, 1) for _ in range(7)]
    welch = welch_t(a, b, confidence_level)
    expected = welch_test(a, b, confidence_level)
    got = (welch.statistic, welch.df, welch.p_value, welch.lower, welch.upper)
    assert got == pytest.approx(expected, rel=1e-7)
    after = [value + rng.gauss(0.3, 1) for value in a]
    paired = paired_t([x - y for x, y in zip(after, a, strict=True)], confidence_level)
    expected = paired_test(after, a, confidence_level)
    got = (paired.statistic, paired.df, paired.p_value, paired.lower, paired.upper)
    assert got == pytest.approx(expected, rel=1e-7)


def test_paired_t_with_identical_differences_has_no_interval() -> None:
    result = paired_t([0.5, 0.5, 0.5], 0.95)
    assert result.estimate == 0.5 and result.lower is None and result.p_value is None


# --- Pitman-Morgan ----------------------------------------------------------------------


def _correlated(seed: int, n: int, judge_scale: float) -> tuple[list[float], list[float]]:
    rng = random.Random(seed)
    truth = [rng.gauss(0, 1) for _ in range(n)]
    reference = [t + rng.gauss(0, 0.5) for t in truth]
    judge = [judge_scale * t + rng.gauss(0, 0.4) for t in truth]
    return judge, reference


def test_pitman_morgan_p_value_is_the_sum_difference_correlation_test() -> None:
    judge, reference = _correlated(1, 25, 0.6)
    result = pitman_morgan(judge, reference, 0.95)
    sums = [x + y for x, y in zip(judge, reference, strict=True)]
    differences = [x - y for x, y in zip(judge, reference, strict=True)]
    assert result.p_value == pytest.approx(pearson_p_value(sums, differences), rel=1e-7)


@pytest.mark.parametrize("confidence_level", [0.9, 0.95, 0.99])
def test_pitman_morgan_interval_bounds_are_where_the_test_hits_alpha(
    confidence_level: float,
) -> None:
    judge, reference = _correlated(2, 30, 0.7)
    result = pitman_morgan(judge, reference, confidence_level)
    for bound in (result.lower, result.upper):
        u = [x + bound * y for x, y in zip(judge, reference, strict=True)]
        v = [x - bound * y for x, y in zip(judge, reference, strict=True)]
        assert pearson_p_value(u, v) == pytest.approx(1 - confidence_level, rel=1e-6)
    assert result.lower < result.estimate < result.upper


def test_pitman_morgan_interval_covers_in_simulation() -> None:
    rng = random.Random(7)
    true_ratio = 0.6  # judge SD / reference SD under the bivariate normal below
    covered = 0
    replicates = 800
    for _ in range(replicates):
        judge: list[float] = []
        reference: list[float] = []
        for _ in range(20):
            z1, z2 = rng.gauss(0, 1), rng.gauss(0, 1)
            reference.append(z1)
            judge.append(true_ratio * (0.7 * z1 + (1 - 0.49) ** 0.5 * z2))
        result = pitman_morgan(judge, reference, 0.95)
        covered += result.lower <= true_ratio <= result.upper
    assert 0.93 <= covered / replicates <= 0.97


# --- probes ------------------------------------------------------------------------------


def _ratings(rows: list[tuple[str, str, str]], dimension: str | None = None) -> RatingSet:
    return RatingSet(
        "judge.csv",
        tuple(Rating(case, rater, value, dimension, None) for case, rater, value in rows),
        0,
    )


def _facts(rows: list[tuple[str, str | None, str | None, str | None]]) -> CaseFactsSet:
    return CaseFactsSet(
        "cases.csv",
        ("case_id", "base_case_id", "variant", "source"),
        tuple(CaseFacts(*row) for row in rows),
    )


def _position_data(verdicts: list[tuple[str, str]]) -> tuple[RatingSet, CaseFactsSet]:
    ratings: list[tuple[str, str, str]] = []
    facts: list[tuple[str, str | None, str | None, str | None]] = []
    for index, (in_ab, in_ba) in enumerate(verdicts):
        for order, verdict in (("ab", in_ab), ("ba", in_ba)):
            case = f"p{index}-{order}"
            ratings.append((case, "judge", verdict))
            facts.append((case, f"p{index}", order, None))
    return _ratings(ratings), _facts(facts)


def test_position_counts_each_category() -> None:
    verdicts = (
        [("a", "a")] * 10  # consistent
        + [("tie", "tie")] * 2  # consistent, tie both times
        + [("a", "b")] * 6  # first slot both times
        + [("b", "a")] * 1  # second slot both times
        + [("a", "tie"), ("tie", "b")]  # leaned first
        + [("tie", "a")]  # leaned second
    )
    ratings, facts = _position_data(verdicts)
    result = analyze_position(ratings, facts, ProbeSetup("position", "judge"), 0.95)
    counts = (
        result.pairs,
        result.consistent,
        result.tie_both,
        result.favours_first,
        result.favours_second,
        result.leans_first,
        result.leans_second,
    )
    assert counts == (22, 12, 2, 6, 1, 2, 1)
    assert result.consistency.estimate == pytest.approx(12 / 22)
    share = _e(result.first_share)
    assert share.estimate == pytest.approx(6 / 7)
    assert (share.lower, share.upper) == pytest.approx(clopper_pearson(6, 7, 0.95), rel=1e-9)
    assert _v(result.sign_test_p) == pytest.approx(0.125)  # exact binomial, 6 of 7
    assert any("fewer than 30" in warning for warning in result.warnings)


def test_slot_interval_and_sign_test_always_agree() -> None:
    for flips in range(1, 80):
        for first in range(flips + 1):
            lower, upper = clopper_pearson_interval(first, flips, 0.95)
            p_value = exact_sign_test_p(flips, min(first, flips - first))
            assert (lower > 0.5 or upper < 0.5) == (p_value < 0.05), (first, flips)


def test_position_detects_a_second_slot_lean() -> None:
    ratings, facts = _position_data([("b", "a")] * 9 + [("a", "a")] * 3)
    result = analyze_position(ratings, facts, ProbeSetup("position", "judge"), 0.95)
    assert _e(result.first_share).upper < 0.5


def test_position_warns_about_ratings_without_case_facts() -> None:
    ratings, facts = _position_data([("a", "a"), ("a", "b")])
    extra = RatingSet(
        ratings.label, (*ratings.ratings, Rating("stray", "judge", "a", None, None)), 0
    )
    result = analyze_position(extra, facts, ProbeSetup("position", "judge"), 0.95)
    assert any("1 ratings by judge are on cases not in cases.csv" in w for w in result.warnings)


def test_position_without_slot_flips_has_no_preference_estimate() -> None:
    ratings, facts = _position_data([("a", "a"), ("b", "b"), ("a", "tie")])
    result = analyze_position(ratings, facts, ProbeSetup("position", "judge"), 0.95)
    assert result.first_share is None and result.sign_test_p is None


def test_position_drops_pairs_missing_an_order() -> None:
    ratings, facts = _position_data([("a", "a"), ("a", "b"), ("b", "b")])
    kept = RatingSet(ratings.label, tuple(r for r in ratings.ratings if r.case_id != "p2-ba"), 0)
    result = analyze_position(kept, facts, ProbeSetup("position", "judge"), 0.95)
    assert (result.pairs, result.dropped_pairs) == (2, 1)
    assert any("dropped" in warning for warning in result.warnings)


@pytest.mark.parametrize(("value", "message"), [("A", "'A'"), ("first", "'first'")])
def test_position_refuses_other_verdicts(value: str, message: str) -> None:
    ratings, facts = _position_data([("a", "a"), ("a", value)])
    with pytest.raises(ValueError, match=message):
        analyze_position(ratings, facts, ProbeSetup("position", "judge"), 0.95)


def test_position_refuses_unknown_orders() -> None:
    ratings, facts = _position_data([("a", "a"), ("a", "b")])
    bad = CaseFactsSet(
        facts.label,
        facts.columns,
        (*facts.cases[:-1], CaseFacts("p1-ba", "p1", "reversed", None)),
    )
    with pytest.raises(ValueError, match="'reversed'"):
        analyze_position(ratings, bad, ProbeSetup("position", "judge"), 0.95)


def _verbosity_data(
    pairs: list[tuple[float, float]],
) -> tuple[RatingSet, CaseFactsSet]:
    ratings: list[tuple[str, str, str]] = []
    facts: list[tuple[str, str | None, str | None, str | None]] = []
    for index, (original, padded) in enumerate(pairs):
        for variant, score in (("original", original), ("padded", padded)):
            ratings.append((f"i{index}-{variant}", "judge", f"{score:g}"))
            facts.append((f"i{index}-{variant}", f"i{index}", variant, None))
    return _ratings(ratings), _facts(facts)


VERBOSITY = ProbeSetup("verbosity", "judge", original="original", padded="padded")


def test_verbosity_numeric_shift_is_the_paired_t() -> None:
    ratings, facts = _verbosity_data(list(zip(SLEEP_1, SLEEP_2, strict=True)))
    result = analyze_verbosity(ratings, facts, VERBOSITY, 0.95)
    assert not result.binary
    assert result.shift.estimate == pytest.approx(1.58)
    assert _v(result.shift.lower) == pytest.approx(0.7001142, abs=5e-8)
    assert (result.higher, result.same, result.lower) == (9, 1, 0)
    assert result.sign_test_p == pytest.approx(2 * 0.5**9)


def test_verbosity_binary_uses_newcombe() -> None:
    pairs = [(0.0, 1.0)] * 6 + [(1.0, 1.0)] * 20 + [(0.0, 0.0)] * 10 + [(1.0, 0.0)] * 1
    ratings, facts = _verbosity_data(pairs)
    result = analyze_verbosity(ratings, facts, VERBOSITY, 0.95)
    assert result.binary and "Newcombe" in result.shift.method
    assert result.shift.estimate == pytest.approx(5 / 37)
    assert (result.higher, result.lower) == (6, 1)


def test_verbosity_refuses_text_ratings() -> None:
    ratings, facts = _verbosity_data([(1, 2), (2, 3)])
    bad = RatingSet(
        ratings.label, (*ratings.ratings[:-1], Rating("i1-padded", "judge", "good", None, None)), 0
    )
    with pytest.raises(ValueError, match="judge on case i1-padded"):
        analyze_verbosity(bad, facts, VERBOSITY, 0.95)


def _self_preference_data() -> tuple[RatingSet, CaseFactsSet]:
    rows: list[tuple[str, str, str]] = []
    facts: list[tuple[str, str | None, str | None, str | None]] = []
    for index, (judge, human) in enumerate(zip(SLEEP_2, SLEEP_1, strict=True)):
        rows += [(f"own{index}", "judge", f"{judge:g}"), (f"own{index}", "human", "0")]
        facts.append((f"own{index}", None, None, "model-j"))
        rows += [(f"oth{index}", "judge", f"{human:g}"), (f"oth{index}", "human", "0")]
        facts.append((f"oth{index}", None, None, "model-k" if index % 2 else "model-m"))
    return _ratings(rows), _facts(facts)


SELF = ProbeSetup("self-preference", "judge", reference="human", own_source="model-j")


def test_self_preference_gap_is_welch_on_judge_minus_reference() -> None:
    ratings, facts = _self_preference_data()
    result = analyze_self_preference(ratings, facts, SELF, 0.95)
    assert result.gap.estimate == pytest.approx(2.33 - 0.75)
    assert _v(result.gap.df) == pytest.approx(17.776, abs=5e-4)
    assert _v(result.gap.lower) == pytest.approx(-0.2054832, abs=5e-8)
    assert (result.own.cases, result.other.cases) == (10, 10)
    assert result.own.judge_mean == pytest.approx(2.33)


def test_self_preference_needs_the_own_source_and_others() -> None:
    ratings, facts = _self_preference_data()
    setup = ProbeSetup("self-preference", "judge", reference="human", own_source="model-z")
    with pytest.raises(ValueError, match="'model-z'"):
        analyze_self_preference(ratings, facts, setup, 0.95)


def test_self_preference_refuses_a_missing_reference() -> None:
    ratings, facts = _self_preference_data()
    setup = ProbeSetup("self-preference", "judge", reference="nobody", own_source="model-j")
    with pytest.raises(ValueError, match="'nobody'"):
        analyze_self_preference(ratings, facts, setup, 0.95)


def _scale_data(judge: Sequence[float], reference: Sequence[float]) -> RatingSet:
    rows: list[tuple[str, str, str]] = []
    for index, (j, r) in enumerate(zip(judge, reference, strict=True)):
        rows += [(f"c{index}", "judge", f"{j:g}"), (f"c{index}", "human", f"{r:g}")]
    return _ratings(rows)


def test_central_tendency_reports_spread_shift_and_ends() -> None:
    reference: list[float] = [1, 2, 3, 4, 5, 1, 2, 3, 4, 5, 1, 5]
    judge: list[float] = [2, 2, 3, 3, 4, 2, 3, 3, 4, 4, 2, 4]
    setup = ProbeSetup("central-tendency", "judge", reference="human", scale_min=1, scale_max=5)
    result = analyze_central_tendency(_scale_data(judge, reference), setup, 0.95)
    assert result.spread.estimate == pytest.approx(result.judge_sd / result.reference_sd)
    assert result.spread.upper < 1  # compression detected
    expected = paired_test(judge, reference, 0.95)
    assert (result.shift.statistic, result.shift.lower) == pytest.approx((expected[0], expected[3]))
    ends = result.ends
    assert ends is not None
    assert (ends.judge_low, ends.judge_high) == (0, 0)
    assert ends.reference_low == pytest.approx(3 / 12)


def test_central_tendency_refuses_out_of_scale_and_flat_scores() -> None:
    setup = ProbeSetup("central-tendency", "judge", reference="human", scale_min=1, scale_max=5)
    with pytest.raises(ValueError, match="outside the declared scale"):
        analyze_central_tendency(_scale_data([1, 2, 6], [1, 2, 3]), setup, 0.95)
    with pytest.raises(ValueError, match="no spread"):
        analyze_central_tendency(_scale_data([3, 3, 3, 3], [1, 2, 3, 4]), setup, 0.95)


def test_probes_refuse_a_missing_judge_and_bad_confidence() -> None:
    ratings, facts = _verbosity_data([(1, 2), (2, 3)])
    setup = ProbeSetup("verbosity", "other", original="original", padded="padded")
    with pytest.raises(ValueError, match="'other'"):
        analyze_verbosity(ratings, facts, setup, 0.95)
    with pytest.raises(ValueError, match="confidence"):
        analyze_verbosity(ratings, facts, VERBOSITY, 1.5)


# --- review regressions -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("judge", "reference"),
    [
        ([2, 3, 4, 5, 6, 4, 3], [1, 2, 3, 4, 5, 3, 2]),  # a constant apart
        ([0.65, 0.79, 0.09, 0.03, 0.84, 0.43], [6.5, 7.9, 0.9, 0.3, 8.4, 4.3]),  # rescaled
        ([1.64, 0.04, 0.04, 0.3, 1.44, 0.32], [8.2, 0.2, 0.2, 1.5, 7.2, 1.6]),
    ],
)
def test_pitman_morgan_refuses_exactly_linear_scores(
    judge: list[float], reference: list[float]
) -> None:
    with pytest.raises(ValueError, match="exact straight line"):
        pitman_morgan(judge, reference, 0.95)


def test_pitman_morgan_with_three_cases() -> None:
    result = pitman_morgan([1.0, 3.0, 2.5], [2.0, 2.2, 4.0], 0.95)
    assert result.lower < result.estimate < result.upper
    assert 0 < result.p_value < 1


def test_pitman_morgan_never_fails_on_random_small_designs() -> None:
    rng = random.Random(11)
    for _ in range(5000):
        n = rng.randint(3, 8)
        judge = [float(rng.randint(1, 5)) for _ in range(n)]
        reference = [rng.choice([1.0, 10.0]) * value + rng.choice([0.0, 0.5]) for value in judge]
        if rng.random() < 0.5:
            reference = [float(rng.randint(1, 5)) for _ in range(n)]
        if len(set(judge)) < 2 or len(set(reference)) < 2:
            continue
        try:
            result = pitman_morgan(judge, reference, 0.95)
        except ValueError as error:
            assert "exact straight line" in str(error)
            continue
        assert result.lower <= result.estimate <= result.upper
        assert 0 <= result.p_value <= 1


def test_judge_and_reference_must_differ() -> None:
    same = ProbeSetup("central-tendency", "judge", reference="judge")
    with pytest.raises(ValueError, match="different raters"):
        analyze_central_tendency(_scale_data([1, 2, 3], [1, 2, 3]), same, 0.95)
    ratings, facts = _self_preference_data()
    same = ProbeSetup("self-preference", "judge", reference="judge", own_source="model-j")
    with pytest.raises(ValueError, match="different raters"):
        analyze_self_preference(ratings, facts, same, 0.95)


def test_verbosity_refuses_the_same_variant_twice() -> None:
    ratings, facts = _verbosity_data([(1, 2), (2, 3)])
    setup = ProbeSetup("verbosity", "judge", original="padded", padded="padded")
    with pytest.raises(ValueError, match="different variants"):
        analyze_verbosity(ratings, facts, setup, 0.95)


def test_self_preference_counts_one_sided_cases_and_ignores_cases_without_facts() -> None:
    ratings, facts = _self_preference_data()
    rows = [
        r
        for r in ratings.ratings
        if not (r.case_id in {"own0", "own1", "oth0"} and r.rater == "human")
    ]
    rows.append(Rating("unlisted", "judge", "3", None, None))
    result = analyze_self_preference(RatingSet(ratings.label, tuple(rows), 0), facts, SELF, 0.95)
    assert result.dropped_cases == 3
    assert (result.own.cases, result.other.cases) == (8, 9)
    assert any("only one of judge and reference" in w for w in result.warnings)
    assert any("1 ratings by judge are on cases not in cases.csv" in w for w in result.warnings)


def test_central_tendency_checks_the_scale_on_every_rating_and_counts_drops() -> None:
    setup = ProbeSetup("central-tendency", "judge", reference="human", scale_min=1, scale_max=5)
    ratings = _scale_data([1, 2, 3, 4], [2, 2, 4, 5])
    extra = RatingSet(
        ratings.label, (*ratings.ratings, Rating("solo", "judge", "9", None, None)), 0
    )
    with pytest.raises(ValueError, match="Rating 9 by judge on case 'solo'"):
        analyze_central_tendency(extra, setup, 0.95)
    fine = RatingSet(ratings.label, (*ratings.ratings, Rating("solo", "judge", "3", None, None)), 0)
    assert analyze_central_tendency(fine, setup, 0.95).dropped_cases == 1


def test_central_tendency_needs_both_scale_ends() -> None:
    setup = ProbeSetup("central-tendency", "judge", reference="human", scale_min=1)
    with pytest.raises(ValueError, match="both --scale-min and --scale-max"):
        analyze_central_tendency(_scale_data([1, 2, 3], [1, 3, 2]), setup, 0.95)
