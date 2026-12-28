"""US-12: rater agreement (DR-0014). Reference checks, behaviour and coverage."""

import math
import random
from collections.abc import Mapping, Sequence
from statistics import NormalDist

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from evalid.domain.agreement import Rating, RatingSet, Scale
from evalid.statistics.agreement import (
    analyze_agreement,
    kappa_with_standard_error,
    krippendorff_alpha,
)
from oracles import cohens_kappa_and_se, wilson_bounds

# Krippendorff (2011), "Computing Krippendorff's Alpha-Reliability", section C:
# four observers, twelve units, values 1-5, with missing data (None).
KRIPPENDORFF_2011: dict[str, list[int | None]] = {
    "A": [1, 2, 3, 3, 2, 1, 4, 1, 2, None, None, None],
    "B": [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, None, 3],
    "C": [None, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, None],
    "D": [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, None],
}


def _units(data: dict[str, list[int | None]]) -> list[list[str]]:
    width = len(next(iter(data.values())))
    return [
        [str(values[index]) for values in data.values() if values[index] is not None]
        for index in range(width)
    ]


def _rating_set(
    data: Mapping[str, Sequence[str | None]],
    *,
    dimension: str | None = None,
    case_types: list[str | None] | None = None,
) -> RatingSet:
    ratings: list[Rating] = []
    for rater, values in data.items():
        for index, value in enumerate(values):
            if value is None:
                continue
            case_type = case_types[index] if case_types else None
            ratings.append(Rating(f"case-{index:03d}", rater, value, dimension, case_type))
    return RatingSet(label="ratings", ratings=tuple(ratings), blank_ratings=0)


def _two_raters(table: list[list[int]], labels: tuple[str, str] = ("pass", "fail")) -> RatingSet:
    first: list[str | None] = []
    second: list[str | None] = []
    for row, counts in enumerate(table):
        for column, count in enumerate(counts):
            first.extend([labels[row]] * count)
            second.extend([labels[column]] * count)
    return _rating_set({"r1": first, "r2": second})


# --- Reference checks ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("scale", "expected"), [("nominal", 0.743), ("ordinal", 0.815), ("interval", 0.849)]
)
def test_alpha_matches_krippendorff_2011_worked_example(scale: Scale, expected: float) -> None:
    alpha = krippendorff_alpha(_units(KRIPPENDORFF_2011), scale)
    assert alpha is not None
    assert round(alpha, 3) == expected


def test_kappa_matches_the_standard_two_rater_example() -> None:
    # 50 proposals: both yes 20, first yes second no 5, first no second yes 10, both no 15.
    # Observed agreement 0.70, chance agreement 0.50, kappa 0.40.
    first = ["yes"] * 25 + ["no"] * 25
    second = ["yes"] * 20 + ["no"] * 5 + ["yes"] * 10 + ["no"] * 15
    fit = kappa_with_standard_error(first, second)
    assert fit is not None
    assert fit[0] == pytest.approx(0.4)


@pytest.mark.parametrize(
    "table",
    [
        [[20, 5], [10, 15]],
        [[88, 4], [6, 52]],
        [[10, 3, 1], [2, 12, 4], [0, 5, 9]],
        [[1, 9], [9, 81]],
    ],
)
def test_kappa_and_standard_error_match_statsmodels(table: list[list[int]]) -> None:
    labels = [f"c{index}" for index in range(len(table))]
    first: list[str] = []
    second: list[str] = []
    for row, counts in enumerate(table):
        for column, count in enumerate(counts):
            first.extend([labels[row]] * count)
            second.extend([labels[column]] * count)
    fit = kappa_with_standard_error(first, second)
    assert fit is not None
    expected_kappa, expected_se = cohens_kappa_and_se(table)
    assert fit[0] == pytest.approx(expected_kappa, abs=1e-12)
    assert fit[1] == pytest.approx(expected_se, abs=1e-12)


def test_kappa_interval_covers_at_the_nominal_rate_at_the_label_budget() -> None:
    # DR-0013 budget: about 120 held-out cases; a 90%-accurate pair of raters, 40% positive.
    rng = random.Random(20261214)
    truth_positive, accuracy, cases, replicates = 0.4, 0.9, 120, 2000
    p1 = truth_positive * accuracy + (1 - truth_positive) * (1 - accuracy)
    # True kappa of the joint distribution, computed exactly.
    both = truth_positive * accuracy**2 + (1 - truth_positive) * (1 - accuracy) ** 2
    neither = truth_positive * (1 - accuracy) ** 2 + (1 - truth_positive) * accuracy**2
    observed = both + neither
    chance = p1**2 + (1 - p1) ** 2
    true_kappa = (observed - chance) / (1 - chance)
    z = NormalDist().inv_cdf(0.975)
    covered = 0
    for _ in range(replicates):
        first: list[str] = []
        second: list[str] = []
        for _ in range(cases):
            positive = rng.random() < truth_positive
            first.append(str(positive if rng.random() < accuracy else not positive))
            second.append(str(positive if rng.random() < accuracy else not positive))
        fit = kappa_with_standard_error(first, second)
        assert fit is not None
        kappa, se = fit
        covered += kappa - z * se <= true_kappa <= kappa + z * se
    assert 0.93 <= covered / replicates <= 0.97


# --- Properties ---------------------------------------------------------------------


@settings(max_examples=60, deadline=None)
@given(
    st.lists(
        st.lists(st.sampled_from(["a", "b", "c"]), min_size=2, max_size=4),
        min_size=2,
        max_size=15,
    )
)
def test_nominal_alpha_ignores_category_names(units: list[list[str]]) -> None:
    renamed = [
        [{"a": "zebra", "b": "apple", "c": "mango"}[value] for value in unit] for unit in units
    ]
    original = krippendorff_alpha(units, "nominal")
    relabelled = krippendorff_alpha(renamed, "nominal")
    if original is None:
        assert relabelled is None
    else:
        assert relabelled == pytest.approx(original, abs=1e-9)


@settings(max_examples=60, deadline=None)
@given(
    st.lists(
        st.lists(st.integers(min_value=1, max_value=5), min_size=2, max_size=4),
        min_size=2,
        max_size=15,
    )
)
def test_interval_alpha_ignores_linear_rescaling(units: list[list[int]]) -> None:
    original = krippendorff_alpha([[str(value) for value in unit] for unit in units], "interval")
    rescaled = krippendorff_alpha(
        [[str(3 * value + 10) for value in unit] for unit in units], "interval"
    )
    if original is None:
        assert rescaled is None
    else:
        assert rescaled == pytest.approx(original, abs=1e-9)


@settings(max_examples=60, deadline=None)
@given(
    st.lists(
        st.lists(st.integers(min_value=1, max_value=5), min_size=2, max_size=4),
        min_size=2,
        max_size=15,
    )
)
def test_ordinal_alpha_depends_only_on_order(units: list[list[int]]) -> None:
    squash = {1: 1, 2: 10, 3: 11, 4: 50, 5: 51}
    original = krippendorff_alpha([[str(value) for value in unit] for unit in units], "ordinal")
    monotone = krippendorff_alpha(
        [[str(squash[value]) for value in unit] for unit in units], "ordinal"
    )
    if original is None:
        assert monotone is None
    else:
        assert monotone == pytest.approx(original, abs=1e-9)


# --- Analysis behaviour ---------------------------------------------------------------


def test_two_raters_on_pass_fail_report_kappa_alpha_and_raw_agreement() -> None:
    result = analyze_agreement(_two_raters([[20, 5], [10, 15]]), "nominal", seed=3)
    (dimension,) = result.dimensions
    assert dimension.raters == ("r1", "r2")
    assert dimension.pairable_cases == 50
    assert dimension.raw_agreement.estimate == pytest.approx(0.7)
    assert (dimension.raw_agreement.lower, dimension.raw_agreement.upper) == pytest.approx(
        wilson_bounds(35, 50, 0.95)
    )
    assert "Wilson" in dimension.raw_agreement.method
    assert dimension.kappa is not None
    assert dimension.kappa.estimate == pytest.approx(0.4)
    expected_kappa, expected_se = cohens_kappa_and_se([[20, 5], [10, 15]])
    z = NormalDist().inv_cdf(0.975)
    assert dimension.kappa.lower == pytest.approx(expected_kappa - z * expected_se)
    assert dimension.kappa.upper == pytest.approx(expected_kappa + z * expected_se)
    assert dimension.alpha is not None
    assert dimension.alpha.lower is not None and dimension.alpha.upper is not None
    assert dimension.alpha.lower < dimension.alpha.estimate < dimension.alpha.upper
    assert dimension.rater_counts[0].counts == (("fail", 25), ("pass", 25))
    assert dimension.rater_counts[1].counts == (("fail", 20), ("pass", 30))
    assert len(dimension.disagreements) == 15


def test_bootstrap_is_reproducible_with_a_seed_and_reports_it() -> None:
    ratings = _rating_set(
        {
            rater: [str(v) if v is not None else None for v in values]
            for rater, values in KRIPPENDORFF_2011.items()
        }
    )
    first = analyze_agreement(ratings, "interval", seed=11, iterations=500)
    second = analyze_agreement(ratings, "interval", seed=11, iterations=500)
    other = analyze_agreement(ratings, "interval", seed=12, iterations=500)
    assert first == second
    assert first.dimensions[0].alpha != other.dimensions[0].alpha
    assert (first.seed, first.bootstrap_iterations) == (11, 500)


def test_more_than_two_raters_use_alpha_and_explain_why_there_is_no_kappa() -> None:
    ratings = _rating_set(
        {
            rater: [str(v) if v is not None else None for v in values]
            for rater, values in KRIPPENDORFF_2011.items()
        }
    )
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=200).dimensions
    assert dimension.kappa is None
    assert dimension.kappa_note is not None and "two raters" in dimension.kappa_note
    assert dimension.alpha is not None
    assert round(dimension.alpha.estimate, 3) == 0.743
    assert dimension.single_rated_cases == 1
    assert dimension.pairable_cases == 11
    assert dimension.pairable_ratings == 40
    assert "bootstrap" in dimension.raw_agreement.method


def test_kappa_is_shown_only_for_nominal_scales() -> None:
    ratings = _rating_set({"r1": ["1", "2", "3", "4"], "r2": ["1", "2", "4", "4"]})
    (dimension,) = analyze_agreement(ratings, "ordinal", iterations=200).dimensions
    assert dimension.kappa is None
    assert dimension.kappa_note is not None and "nominal" in dimension.kappa_note


def test_perfect_agreement_withholds_intervals_that_cannot_show_uncertainty() -> None:
    ratings = _rating_set({"r1": ["pass", "fail"] * 10, "r2": ["pass", "fail"] * 10})
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=200).dimensions
    assert dimension.kappa is not None
    assert dimension.kappa.estimate == 1
    assert dimension.kappa.lower is None and dimension.kappa.note is not None
    assert dimension.alpha is not None
    assert dimension.alpha.estimate == 1
    assert dimension.alpha.lower is None and dimension.alpha.note is not None
    # Raw agreement keeps its Wilson interval: 20 of 20 agree does not prove 100%.
    assert dimension.raw_agreement.lower is not None and dimension.raw_agreement.lower < 1


def test_one_value_everywhere_leaves_kappa_and_alpha_undefined() -> None:
    ratings = _rating_set({"r1": ["pass"] * 8, "r2": ["pass"] * 8})
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=200).dimensions
    assert dimension.kappa is None and dimension.alpha is None
    assert dimension.kappa_note is not None and "undefined" in dimension.kappa_note
    assert dimension.alpha_note is not None and "undefined" in dimension.alpha_note
    assert dimension.raw_agreement.estimate == 1


def test_dimensions_are_analysed_separately_and_never_pooled() -> None:
    safety = _rating_set(
        {"r1": ["pass"] * 5 + ["fail"] * 5, "r2": ["pass"] * 5 + ["fail"] * 5}, dimension="safety"
    )
    tone = _rating_set({"r1": ["pass", "fail"] * 5, "r2": ["fail", "pass"] * 5}, dimension="tone")
    both = RatingSet("ratings", safety.ratings + tone.ratings, 0)
    result = analyze_agreement(both, "nominal", iterations=200)
    by_name = {item.dimension: item for item in result.dimensions}
    assert set(by_name) == {"safety", "tone"}
    assert by_name["safety"].raw_agreement.estimate == 1
    assert by_name["tone"].raw_agreement.estimate == 0
    assert len(by_name["tone"].disagreements) == 10


def test_disagreement_is_broken_down_by_case_type() -> None:
    ratings = _rating_set(
        {
            "r1": ["pass", "pass", "fail", "fail", "pass", "fail"],
            "r2": ["pass", "fail", "fail", "pass", "pass", "fail"],
        },
        case_types=["simple", "simple", "simple", "multi-day", "multi-day", None],
    )
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=200).dimensions
    rows = {row.case_type: row for row in dimension.by_case_type}
    assert rows["simple"].cases == 3 and rows["simple"].disagreeing_cases == 1
    assert rows["simple"].raw_agreement == pytest.approx(2 / 3)
    assert rows["multi-day"].disagreeing_cases == 1
    assert rows["(no case type)"].cases == 1
    assert dimension.disagreements == ("case-001", "case-003")


def test_ordinal_and_interval_scales_need_numeric_ratings() -> None:
    ratings = _rating_set({"r1": ["good", "bad"], "r2": ["good", "good"]})
    with pytest.raises(ValueError, match="numeric"):
        analyze_agreement(ratings, "interval")
    for text in ["nan", "inf", "1_0", "0x10", " "]:
        with pytest.raises(ValueError, match="numeric"):
            analyze_agreement(_rating_set({"r1": [text, "1"], "r2": ["1", "1"]}), "ordinal")


def test_numeric_ratings_compare_by_value_on_numeric_scales() -> None:
    ratings = _rating_set({"r1": ["1", "2.0", "3"], "r2": ["1.0", "2", "3"]})
    (dimension,) = analyze_agreement(ratings, "interval", iterations=200).dimensions
    assert dimension.raw_agreement.estimate == 1
    assert dimension.disagreements == ()


def test_too_few_doubly_rated_cases_is_refused() -> None:
    ratings = _rating_set({"r1": ["pass", "fail", None], "r2": ["pass", None, "fail"]})
    with pytest.raises(ValueError, match="at least two cases"):
        analyze_agreement(ratings, "nominal")


def test_invalid_settings_are_refused() -> None:
    ratings = _two_raters([[5, 1], [1, 5]])
    with pytest.raises(ValueError, match="Confidence"):
        analyze_agreement(ratings, "nominal", confidence_level=1.0)
    with pytest.raises(ValueError, match="iterations"):
        analyze_agreement(ratings, "nominal", iterations=0)


def test_adjudication_protocol_and_blank_ratings_are_carried_through() -> None:
    ratings = _two_raters([[5, 1], [1, 5]])
    ratings = RatingSet(ratings.label, ratings.ratings, blank_ratings=4)
    result = analyze_agreement(
        ratings, "nominal", adjudication="Third rater decides", iterations=200
    )
    assert result.adjudication == "Third rater decides"
    assert result.blank_ratings == 4


def test_alpha_interval_drops_and_counts_undefined_resamples() -> None:
    # Only one case disagrees, so some resamples see a single value everywhere.
    ratings = _rating_set({"r1": ["pass"] * 9 + ["fail"], "r2": ["pass"] * 10})
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=400, seed=1).dimensions
    assert dimension.alpha is not None
    assert dimension.alpha.note is not None and "undefined" in dimension.alpha.note
    assert dimension.alpha.lower is None  # well over 10% of resamples were undefined
    assert math.isfinite(dimension.alpha.estimate)


def test_a_few_undefined_resamples_are_dropped_and_reported() -> None:
    # Three disagreeing cases of 30: a resample misses all three with probability ~4%.
    ratings = _rating_set({"r1": ["pass"] * 27 + ["fail"] * 3, "r2": ["pass"] * 30})
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=1000, seed=2).dimensions
    assert dimension.alpha is not None
    assert dimension.alpha.lower is not None
    assert dimension.alpha.note is not None and "dropped" in dimension.alpha.note


def test_multi_rater_raw_agreement_matches_the_coincidence_matrix_of_krippendorff_2011() -> None:
    # Observed agreement 1 - D_o (nominal) for the published data: 32 of the 40 pairable
    # values are matched, 0.800 (an independent hand computation in review agreed).
    ratings = _rating_set(
        {
            rater: [str(v) if v is not None else None for v in values]
            for rater, values in KRIPPENDORFF_2011.items()
        }
    )
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=200).dimensions
    assert dimension.raw_agreement.estimate == pytest.approx(0.8)


def test_kappa_interval_is_clipped_at_one() -> None:
    result = analyze_agreement(_two_raters([[10, 0], [1, 10]]), "nominal", iterations=200)
    kappa = result.dimensions[0].kappa
    assert kappa is not None and kappa.upper == 1.0
    assert "clipped" in kappa.method


def test_a_rater_only_on_single_rated_cases_does_not_block_kappa() -> None:
    ratings = _rating_set(
        {
            "r1": ["pass", "fail", "pass", None],
            "r2": ["pass", "fail", "fail", None],
            "r3": [None, None, None, "pass"],
        }
    )
    (dimension,) = analyze_agreement(ratings, "nominal", iterations=200).dimensions
    assert dimension.raters == ("r1", "r2")
    assert dimension.unpaired_raters == ("r3",)
    assert dimension.kappa is not None
    assert [counts.rater for counts in dimension.rater_counts] == ["r1", "r2"]


def test_a_sparse_dimension_is_skipped_not_fatal() -> None:
    safety = _rating_set(
        {"r1": ["pass", "fail", "pass"], "r2": ["pass", "fail", "fail"]}, dimension="safety"
    )
    tone = _rating_set({"r1": ["warm", None], "r2": ["warm", "flat"]}, dimension="tone")
    result = analyze_agreement(
        RatingSet("ratings", safety.ratings + tone.ratings, 0), "nominal", iterations=200
    )
    assert [item.dimension for item in result.dimensions] == ["safety"]
    assert [(item.dimension, item.pairable_cases) for item in result.skipped] == [("tone", 1)]


def test_small_or_skewed_dimensions_carry_warnings() -> None:
    balanced = analyze_agreement(_two_raters([[30, 5], [5, 30]]), "nominal", iterations=200)
    assert balanced.dimensions[0].warnings == ()
    skewed = analyze_agreement(_two_raters([[1, 1], [1, 27]]), "nominal", iterations=200)
    warnings = " ".join(skewed.dimensions[0].warnings)
    assert "Only 30 cases" in warnings
    assert "rarest category (pass) has only 4 ratings" in warnings
