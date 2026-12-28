"""Score reliability across raters: ICC forms, intervals and SEM (US-24, DR-0018)."""

import random
from collections.abc import Sequence

import pytest

from evalid.domain.agreement import Rating, RatingSet
from evalid.domain.reliability import ReliabilitySetup
from evalid.statistics.distributions import f_quantile
from evalid.statistics.reliability import analyze_reliability, icc_table, mean_squares
from oracles import f_quantile as scipy_f_quantile
from oracles import two_way_mean_squares


def _v(value: float | None) -> float:
    assert value is not None
    return value


# Shrout and Fleiss (1979) Table 2: six targets, four judges.
SHROUT_FLEISS = [
    [9, 2, 5, 8],
    [6, 1, 3, 2],
    [8, 4, 6, 8],
    [7, 1, 2, 6],
    [10, 5, 6, 9],
    [6, 2, 4, 7],
]
# pingouin 0.7.0 `read_dataset("icc")`: eight wines, judges A to D.
WINE = [
    [1, 2, 0, 1],
    [1, 3, 3, 2],
    [3, 8, 1, 4],
    [6, 4, 3, 3],
    [6, 5, 5, 6],
    [7, 5, 6, 2],
    [8, 7, 7, 9],
    [9, 9, 9, 8],
]


def test_one_way_icc_matches_the_nag_g04gaf_example() -> None:
    # NAG Library Manual Mark 26.1, g04gaf section 10.3: 0.17 [-0.13, 0.72], F 1.79 (5, 18).
    row = icc_table(SHROUT_FLEISS, 0.95)["ICC(1,1)"]
    assert round(_v(row.estimate), 2) == 0.17
    assert (round(_v(row.lower), 2), round(_v(row.upper), 2)) == (-0.13, 0.72)
    assert round(row.f_value, 2) == 1.79 and (row.df1, row.df2) == (5, 18)


PINGOUIN = {
    # Type: (ICC, F, df1, df2, CI95) as printed in the pingouin 0.7.0 documentation.
    "ICC(1,1)": (0.728, 11.680, 7, 24, (0.43, 0.93)),
    "ICC(A,1)": (0.728, 11.787, 7, 21, (0.43, 0.93)),
    "ICC(C,1)": (0.729, 11.787, 7, 21, (0.43, 0.93)),
    "ICC(1,k)": (0.914, 11.680, 7, 24, (0.75, 0.98)),
    "ICC(A,k)": (0.914, 11.787, 7, 21, (0.75, 0.98)),
    "ICC(C,k)": (0.915, 11.787, 7, 21, (0.75, 0.98)),
}


@pytest.mark.parametrize("name", sorted(PINGOUIN))
def test_all_six_forms_match_the_pingouin_documentation(name: str) -> None:
    icc, f_value, df1, df2, (lower, upper) = PINGOUIN[name]
    row = icc_table(WINE, 0.95)[name]
    assert round(_v(row.estimate), 3) == icc
    assert round(row.f_value, 3) == f_value
    assert (row.df1, row.df2) == (df1, df2)
    assert (round(_v(row.lower), 2), round(_v(row.upper), 2)) == (lower, upper)


def test_shrout_fleiss_point_estimates() -> None:
    # The six coefficients Shrout and Fleiss report for their example, to two decimals.
    table = icc_table(SHROUT_FLEISS, 0.95)
    rounded = {name: round(_v(row.estimate), 2) for name, row in table.items()}
    assert rounded == {
        "ICC(1,1)": 0.17,
        "ICC(A,1)": 0.29,
        "ICC(C,1)": 0.71,
        "ICC(1,k)": 0.44,
        "ICC(A,k)": 0.62,
        "ICC(C,k)": 0.91,
    }


@pytest.mark.parametrize("probability", [0.001, 0.025, 0.5, 0.9, 0.975, 0.995, 0.9995])
@pytest.mark.parametrize(
    ("df1", "df2"),
    [(1, 1), (5, 18), (7, 21), (2.7, 39.7), (40, 3.3), (5, 0.3), (0.4, 9), (200, 500)],
)
def test_f_quantile_matches_scipy(probability: float, df1: float, df2: float) -> None:
    assert f_quantile(probability, df1, df2) == pytest.approx(
        scipy_f_quantile(probability, df1, df2), rel=1e-7
    )


def test_icc_equals_its_variance_component_ratio() -> None:
    result = analyze_reliability(_ratings(WINE), _setup("absolute"))
    case, rater, residual = (
        result.case_variance,
        result.rater_variance,
        result.residual_variance,
    )
    assert _v(result.single.estimate) == pytest.approx(case / (case + rater + residual))
    consistency = analyze_reliability(_ratings(WINE), _setup("consistency"))
    assert _v(consistency.single.estimate) == pytest.approx(case / (case + residual))
    assert result.sem_single == pytest.approx((rater + residual) ** 0.5)
    assert result.sem_average == pytest.approx(((rater + residual) / 4) ** 0.5)
    assert consistency.sem_single == pytest.approx(residual**0.5)


def test_intervals_cover_at_about_the_nominal_rate() -> None:
    rng = random.Random(20261217)
    case_sd, rater_sd, residual_sd = 1.0, 0.55, 0.7
    truth = {
        "ICC(A,1)": 1 / (1 + rater_sd**2 + residual_sd**2),
        "ICC(C,1)": 1 / (1 + residual_sd**2),
    }
    covered = dict.fromkeys(truth, 0)
    replicates = 600
    for _ in range(replicates):
        raters = [rng.gauss(0, rater_sd) for _ in range(3)]
        matrix: list[list[float]] = []
        for _ in range(30):
            target = rng.gauss(0, case_sd)
            matrix.append([target + bias + rng.gauss(0, residual_sd) for bias in raters])
        table = icc_table(matrix, 0.95)
        for name, value in truth.items():
            covered[name] += _v(table[name].lower) <= value <= _v(table[name].upper)
    for name in truth:
        assert 0.92 <= covered[name] / replicates <= 0.98, name


# --- analysis over a ratings file ----------------------------------------------------------


def _setup(
    agreement: str = "absolute", raters: str = "random", **extra: object
) -> ReliabilitySetup:
    return ReliabilitySetup(raters, agreement, **extra)  # type: ignore[arg-type]


def _ratings(
    matrix: Sequence[Sequence[float]], names: str = "ABCD", extra: list[Rating] | None = None
) -> RatingSet:
    rows = [
        Rating(f"case-{index:02d}", names[column], f"{value:g}", None, None)
        for index, scores in enumerate(matrix)
        for column, value in enumerate(scores)
    ]
    return RatingSet("scores", tuple(rows + (extra or [])), 0)


def test_the_declared_use_picks_the_form() -> None:
    absolute = analyze_reliability(_ratings(WINE), _setup("absolute"))
    assert (absolute.single.name, absolute.average.name) == ("ICC(A,1)", "ICC(A,k)")
    consistency = analyze_reliability(_ratings(WINE), _setup("consistency", "fixed"))
    assert (consistency.single.name, consistency.average.name) == ("ICC(C,1)", "ICC(C,k)")
    assert absolute.one_way.name == "ICC(1,1)"
    assert absolute.raters == ("A", "B", "C", "D") and absolute.complete_cases == 8


def test_incomplete_cases_are_dropped_counted_and_warned() -> None:
    extra = [Rating("case-x", "A", "5", None, None), Rating("case-y", "B", "4", None, None)]
    result = analyze_reliability(_ratings(WINE, extra=extra), _setup())
    assert result.complete_cases == 8 and result.dropped_cases == 2
    assert {summary.rater: summary.cases for summary in result.rater_summaries} == {
        "A": 9,
        "B": 9,
        "C": 8,
        "D": 8,
    }
    assert any("20.0%" in warning and "dropped" in warning for warning in result.warnings)
    assert any("30" in warning for warning in result.warnings)  # 8 complete cases


def test_excluded_raters_and_rater_summaries() -> None:
    extra = [Rating(f"case-{i:02d}", "adjudicated", "5", None, None) for i in range(8)]
    result = analyze_reliability(
        _ratings(WINE, extra=extra), _setup(excluded_raters=("adjudicated",))
    )
    assert result.raters == ("A", "B", "C", "D")
    first = result.rater_summaries[0]
    assert first.rater == "A" and first.mean == pytest.approx(41 / 8)
    with pytest.raises(ValueError, match="'adjudicatd'"):
        analyze_reliability(_ratings(WINE), _setup(excluded_raters=("adjudicatd",)))


def test_negative_estimates_are_reported_with_a_note() -> None:
    # Raters disagree more than cases differ.
    result = analyze_reliability(
        _ratings([[1, 5, 3], [5, 1, 3], [3, 3, 4], [2, 4, 3]], "ABC"), _setup("consistency")
    )
    assert _v(result.single.estimate) < 0
    assert any("negative" in note for note in result.notes)


@pytest.mark.parametrize(
    ("matrix", "names", "message"),
    [
        ([[1], [2], [3]], "A", "at least 2 raters"),
        ([[1, 2], [2, 3]], "AB", "at least 3"),
        ([[2, 2], [2, 2], [2, 2]], "AB", "same"),
    ],
)
def test_designs_that_cannot_be_analysed_are_refused(
    matrix: Sequence[Sequence[float]], names: str, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        analyze_reliability(_ratings(matrix, names), _setup())


def test_non_numeric_ratings_and_bad_levels_are_refused() -> None:
    bad = [Rating("case-00", "E", "pass", None, None)]
    with pytest.raises(ValueError, match="'pass'"):
        analyze_reliability(_ratings(WINE, extra=bad), _setup())
    with pytest.raises(ValueError, match="confidence"):
        analyze_reliability(_ratings(WINE), _setup(), confidence_level=1.0)


def test_one_dimension_is_chosen() -> None:
    rows = [
        Rating(f"c{i}", rater, str((i * 3 + j) % 5), dimension, None)
        for i in range(6)
        for j, rater in enumerate("AB")
        for dimension in ("tone", "safety")
    ]
    ratings = RatingSet("scores", tuple(rows), 0)
    with pytest.raises(ValueError, match="--dimension"):
        analyze_reliability(ratings, _setup())
    result = analyze_reliability(ratings, _setup(dimension="tone"))
    assert result.complete_cases == 6


# --- review regressions (DR-0018 edge cases) ------------------------------------------


@pytest.mark.parametrize(
    "matrix",
    [
        [[1.0, 2.0], [2.0, 3.0], [4.0, 1.0], [5.0, 2.0]],
        [[3.5, 1.0, 2.25], [0.5, 4.0, 1.0], [2.0, 2.0, 5.0], [1.0, 3.0, 4.0], [4.0, 0.0, 1.5]],
        [[float(i % 7) + 0.1 * j for j in range(5)] for i in range(120)],
    ],
)
def test_mean_squares_match_statsmodels(matrix: list[list[float]]) -> None:
    ms = mean_squares(matrix)
    expected = two_way_mean_squares(matrix)
    assert (ms.between_cases, ms.between_raters, ms.residual) == pytest.approx(
        expected, rel=1e-9, abs=1e-12
    )


@pytest.mark.parametrize("confidence_level", [0.90, 0.99])
@pytest.mark.parametrize("raters", [2, 4])
def test_intervals_at_other_levels_and_two_raters_match_the_scipy_construction(
    confidence_level: float, raters: int
) -> None:
    rng = random.Random(raters * 100 + int(confidence_level * 100))
    matrix = [[rng.gauss(0, 1) + rng.gauss(0, 0.7) for _ in range(raters)] for _ in range(25)]
    for row in matrix:
        target = rng.gauss(0, 1)
        row[:] = [value + target for value in row]
    msr, _, mse = two_way_mean_squares(matrix)
    n, k = len(matrix), raters
    tail = 1 - (1 - confidence_level) / 2
    f_value = msr / mse
    low = f_value / scipy_f_quantile(tail, n - 1, (n - 1) * (k - 1))
    high = f_value * scipy_f_quantile(tail, (n - 1) * (k - 1), n - 1)
    row = icc_table(matrix, confidence_level)["ICC(C,1)"]
    assert _v(row.lower) == pytest.approx((low - 1) / (low + k - 1), rel=1e-7)
    assert _v(row.upper) == pytest.approx((high - 1) / (high + k - 1), rel=1e-7)


def test_tiny_approximate_df_no_longer_crashes() -> None:
    # Review probe: a negative ICC(A,1) drove the approximate df towards 0.
    result = analyze_reliability(_ratings([[5, 3], [2, 5], [1, 5]], "AB"), _setup())
    for estimate in (result.single, result.average):
        if estimate.lower is not None and estimate.upper is not None:
            assert estimate.lower <= estimate.upper


def test_impossible_average_values_are_not_estimable_not_reported() -> None:
    # Review probe: this matrix gave ICC(A,k) 5.000 [4.500, -1.632].
    result = analyze_reliability(
        _ratings([[1, 5, 3], [5, 1, 3], [3, 3, 4], [2, 4, 3]], "ABC"), _setup("absolute")
    )
    average = result.average
    assert average.estimate is None or average.estimate <= 1
    if average.lower is not None and average.upper is not None:
        assert average.lower <= average.upper <= 1
    assert any("not estimable" in note or "negative" in note for note in result.notes)


def test_random_small_designs_never_report_impossible_values() -> None:
    rng = random.Random(4)
    for _ in range(3000):
        n, k = rng.randint(3, 8), rng.randint(2, 4)
        matrix = [[float(rng.randint(1, 5)) for _ in range(k)] for _ in range(n)]
        try:
            table = icc_table(matrix, 0.95)
        except ValueError:
            continue  # every score identical
        for row in table.values():
            if row.estimate is not None:
                assert row.estimate <= 1 + 1e-9
                if row.name.endswith(",1)"):
                    assert row.estimate >= -1 / (k - 1) - 1e-9
            if row.lower is not None and row.upper is not None:
                assert row.lower <= row.upper + 1e-9 and row.upper <= 1 + 1e-9


def test_a_constant_offset_between_raters_gives_exact_consistency() -> None:
    for matrix in ([[1, 2], [2, 3], [3, 4]], [[0.1, 0.3], [0.2, 0.4], [0.7, 0.9]]):
        consistency = analyze_reliability(_ratings(matrix, "AB"), _setup("consistency"))
        assert _v(consistency.single.estimate) == pytest.approx(1.0)
        assert consistency.single.lower is None
        assert consistency.sem_single == pytest.approx(0.0, abs=1e-9)
        assert any("agree exactly" in note for note in consistency.notes)
        absolute = analyze_reliability(_ratings(matrix, "AB"), _setup("absolute"))
        assert _v(absolute.single.estimate) < 1
        assert absolute.sem_single > 0


def test_perfect_agreement_is_reported_not_refused() -> None:
    result = analyze_reliability(_ratings([[1, 1], [2, 2], [3, 3]], "AB"), _setup())
    assert _v(result.single.estimate) == pytest.approx(1.0)
    assert _v(result.average.estimate) == pytest.approx(1.0)
    assert result.sem_single == 0 and result.single.lower is None


def test_non_numeric_ratings_name_the_case() -> None:
    bad = [Rating("case-03", "E", "pass", None, None)]
    with pytest.raises(ValueError, match="E on case case-03"):
        analyze_reliability(_ratings(WINE, extra=bad), _setup())
