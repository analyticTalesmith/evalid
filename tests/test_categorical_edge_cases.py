"""Edge cases in the categorical analysis that mutation testing found nothing was pinning
(DR-0041): the exact test's refusals and work budget, the Monte Carlo estimate, the bounds
on probabilities, the noncentral chi-square at its edges, the design checks, the sparse-cell
rules, and the wording of the notes and warnings.

Every test checks behaviour a user sees, against a reference where one exists (SciPy,
statsmodels, brute-force enumeration) or a property the quantity must have."""

import dataclasses
from math import sqrt

import pytest

from evalid.domain.categorical import CategoricalResult, CategoricalSetup, Observation
from evalid.statistics import categorical
from evalid.statistics.categorical import (
    analyze_categorical,
    cramers_v_interval,
    freeman_halton,
    monte_carlo_exact,
    noncentral_chi2_cdf,
)
from oracles import scipy_distribution, wilson_bounds

JOB = [[1, 2, 1, 0], [3, 3, 6, 1], [10, 10, 14, 9], [6, 7, 12, 11]]
PARTY = [[762, 327, 468], [484, 239, 477]]


def _observations(table: list[list[int]]) -> tuple[Observation, ...]:
    """Groups g0, g1, ... and outcomes o0, o1, ..., which sort in table order (up to 10)."""
    return tuple(
        Observation(f"u-{i}-{j}-{k}", f"g{i}", f"o{j}")
        for i, row in enumerate(table)
        for j, count in enumerate(row)
        for k in range(count)
    )


def _analyze(table: list[list[int]], confidence: float = 0.95) -> CategoricalResult:
    groups = tuple(f"g{i}" for i in range(len(table)))
    return analyze_categorical("edge", _observations(table), CategoricalSetup(groups, confidence))


# --- the exact test: what it refuses ---------------------------------------------------------


@pytest.mark.parametrize(
    "table",
    [
        [[1, 2], [0, 0]],  # one non-empty row, two non-empty columns
        [[0, 0], [1, 2]],
        [[1, 0], [2, 0]],  # two non-empty rows, one non-empty column
        [[0, 3], [0, 2]],
        [[0, 0, 0], [1, 2, 3], [0, 0, 0]],
    ],
)
def test_exact_test_needs_two_nonempty_rows_and_two_nonempty_columns(
    table: list[list[int]],
) -> None:
    with pytest.raises(ValueError, match="two non-empty rows and columns"):
        freeman_halton(table)


def test_empty_rows_and_columns_do_not_change_the_exact_test() -> None:
    padded = [[1, 0, 2, 0], [0, 0, 0, 0], [3, 0, 4, 0]]
    assert freeman_halton(padded) == pytest.approx(freeman_halton([[1, 2], [3, 4]]), abs=1e-12)


@pytest.mark.parametrize("table", [[[1, 2, 3], [4, 5]], [[1, 2], [3, 4, 5]]])
def test_ragged_tables_are_refused_not_truncated(table: list[list[int]]) -> None:
    with pytest.raises(ValueError, match="shorter|longer"):
        freeman_halton(table)
    with pytest.raises(ValueError, match="shorter|longer"):
        monte_carlo_exact(table, 10, 1)


# --- the exact test: work budget and bounds --------------------------------------------------


@pytest.mark.parametrize(
    ("table", "needed", "p"),
    # The least budget each table needs (column splits listed, a reused list counting again as
    # DR-0040 requires), and its p-value, which brute-force enumeration confirms. These tables
    # reach their last unit of work while reusing a state's list, not while listing it.
    [
        ([[3, 0, 3], [3, 4, 0]], 39, 0.04603729603729628),
        ([[2, 0, 3, 4], [0, 1, 2, 0]], 35, 0.26363636363636367),
        ([[4, 1, 2, 2], [4, 3, 4, 3], [4, 0, 3, 1]], 1510, 0.8645097919815313),
    ],
)
def test_budget_is_spent_exactly_when_a_reused_list_counts_again(
    table: list[list[int]], needed: int, p: float
) -> None:
    assert freeman_halton(table, needed - 1) is None
    assert freeman_halton(table, needed) == pytest.approx(p, rel=1e-12)


@pytest.mark.parametrize(
    "table", [[[6, 2], [1, 1]], [[1, 0], [3, 3]], [[0, 1, 0, 0], [1, 6, 6, 3]], [[0, 4], [1, 4]]]
)
def test_exact_p_value_is_a_probability(table: list[list[int]]) -> None:
    """The observed table is the most probable one here, so every table counts and the sum of
    their probabilities is 1 up to rounding, which must not leak out as p > 1."""
    p = freeman_halton(table)
    assert p is not None
    assert p <= 1.0
    assert p == pytest.approx(1.0, abs=1e-9)


# --- the Monte Carlo estimate ----------------------------------------------------------------


def test_monte_carlo_counts_tables_exactly_as_probable_as_the_observed_one() -> None:
    # Given its margins, [[2, 0], [0, 2]] has probability 1/6, as does [[0, 2], [2, 0]]; the
    # middle table has 4/6. So the exact p-value is 1/3: ties count, as in R.
    p, se = monte_carlo_exact([[2, 0], [0, 2]], 20_000, 5)
    assert freeman_halton([[2, 0], [0, 2]]) == pytest.approx(1 / 3, abs=1e-12)
    assert abs(p - 1 / 3) < 4 * se
    assert se == pytest.approx(sqrt(p * (1 - p) / 20_000), rel=1e-12)


def test_monte_carlo_p_is_one_when_every_permutation_is_as_extreme() -> None:
    # (1 + hits) / (1 + replicates) with every replicate a hit is exactly 1, with no error.
    assert monte_carlo_exact([[1, 1], [1, 1]], 100, 5) == (1.0, 0.0)


def test_monte_carlo_is_reproducible_for_a_seed() -> None:
    runs = {monte_carlo_exact(JOB, 500, 3) for _ in range(3)}
    assert len(runs) == 1


def test_the_analysis_uses_its_published_seed_for_the_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(categorical, "EXACT_BUDGET", 10)
    monkeypatch.setattr(categorical, "MONTE_CARLO_REPLICATES", 1500)
    result = _analyze(JOB)
    assert result.method == "Fisher-Freeman-Halton Monte Carlo"
    expected = monte_carlo_exact(JOB, 1500, categorical.MONTE_CARLO_SEED)
    assert (result.p_value, result.monte_carlo_se) == expected
    assert f"seed {categorical.MONTE_CARLO_SEED}" in result.warnings[-1]


# --- the noncentral chi-square and V's interval ----------------------------------------------


@pytest.mark.parametrize("noncentrality", [0.0, -2.0])
def test_noncentral_chi2_without_noncentrality_is_the_central_chi2(noncentrality: float) -> None:
    for value, df in [(0.5, 1), (3.0, 4), (9.0, 2)]:
        assert noncentral_chi2_cdf(value, df, noncentrality) == pytest.approx(
            float(scipy_distribution("chi2", "cdf", value, df)), abs=1e-12
        )


def test_noncentral_chi2_cdf_never_exceeds_one() -> None:
    cdf = noncentral_chi2_cdf(300.0, 3, 30.0)
    assert cdf <= 1.0
    assert cdf == pytest.approx(1.0, abs=1e-12)


def test_the_upper_end_of_v_never_exceeds_one() -> None:
    # Perfect association: V = 1, and the noncentrality that puts the statistic at the lower
    # tail has V above 1 until clamped.
    lower, upper = cramers_v_interval(60.0, 1, 60, 2, 0.90)
    assert upper == 1.0
    assert 0.7 < lower < 1.0
    result = _analyze([[30, 0], [0, 30]])
    assert result.cramers_v == pytest.approx(1.0)
    assert result.v_upper == 1.0


@pytest.mark.parametrize("confidence", [0.6, 0.9, 0.99])
def test_v_interval_level_is_one_minus_two_alpha(confidence: float) -> None:
    result = _analyze(PARTY, confidence)
    assert result.v_level == pytest.approx(1 - 2 * (1 - confidence), abs=1e-12)
    assert result.v_lower < result.cramers_v < result.v_upper


# --- the design checks -----------------------------------------------------------------------


@pytest.mark.parametrize("confidence", [0.2, 0.5, 1.0, 1.5])
def test_confidence_level_outside_the_open_interval_is_refused(confidence: float) -> None:
    with pytest.raises(ValueError, match="between 0.5 and 1"):
        _analyze([[20, 22], [21, 19]], confidence)


def test_confidence_level_just_inside_the_interval_is_accepted() -> None:
    for confidence in (0.51, 0.999):
        assert _analyze([[20, 22], [21, 19]], confidence).v_level == pytest.approx(
            1 - 2 * (1 - confidence)
        )


def _repeating(units: int) -> tuple[Observation, ...]:
    rows: list[Observation] = []
    for i in range(1, units + 1):
        rows += [Observation(f"u{i}", "a", "x"), Observation(f"u{i}", "b", "y")]
    return (*rows, Observation("w1", "a", "y"), Observation("w2", "b", "x"))


@pytest.mark.parametrize(
    ("units", "message"),
    [
        (1, "Unit 'u1' appears more than once. Repeated"),
        (2, "Unit 'u1' appears more than once (1 other unit repeat too). Repeated"),
        (4, "Unit 'u1' appears more than once (3 other units repeat too). Repeated"),
    ],
)
def test_repeated_units_are_named_and_counted(units: int, message: str) -> None:
    with pytest.raises(ValueError) as caught:
        analyze_categorical("x", _repeating(units), CategoricalSetup(("a", "b")))
    assert message in str(caught.value)


def test_a_missing_group_is_reported_with_the_data_label() -> None:
    rows = (Observation("u1", "a", "x"), Observation("u2", "a", "y"))
    with pytest.raises(ValueError, match="Group 'b' has no units in my-label"):
        analyze_categorical("my-label", rows, CategoricalSetup(("a", "b")))


def test_clusters_of_one_unit_each_are_accepted() -> None:
    plain = _observations([[6, 4], [3, 7]])
    clustered = tuple(dataclasses.replace(o, cluster=f"c{i}") for i, o in enumerate(plain))
    setup = CategoricalSetup(("g0", "g1"))
    result = analyze_categorical("c", clustered, setup)
    assert result.statistic == analyze_categorical("c", plain, setup).statistic
    assert "no cluster holds more than one of them" in result.notes[0]
    assert "declares no clusters" not in result.notes[0]


# --- the sparse-cell rules (Cochran: expected counts below 5 and below 1) --------------------


def test_expected_counts_of_exactly_five_are_not_sparse() -> None:
    result = _analyze([[5, 5], [5, 5]])
    assert result.sparse_cells == 0
    assert result.method == "chi-square"


def test_expected_counts_just_above_five_are_not_sparse() -> None:
    result = _analyze([[5, 6], [6, 5]])  # every expected count is 5.5
    assert result.sparse_cells == 0
    assert result.method == "chi-square"


def test_one_sparse_cell_in_ten_does_not_switch_to_the_exact_test() -> None:
    result = _analyze([[20, 21, 20, 12, 6], [10, 20, 31, 11, 4]])  # smallest expected 4.9
    assert (result.sparse_cells, result.cells_total) == (1, 10)
    assert result.method == "chi-square"


def test_exactly_a_fifth_of_cells_sparse_does_not_switch_to_the_exact_test() -> None:
    result = _analyze([[38, 37, 14, 12, 26], [5, 7, 3, 3, 12]])  # two of ten, both above 1
    assert (result.sparse_cells, result.cells_total) == (2, 10)
    assert result.method == "chi-square"


def test_an_expected_count_of_exactly_one_does_not_switch_to_the_exact_test() -> None:
    # One cell expects exactly 1 (6 x 25 / 150) and the others at least 5.
    result = _analyze([[1, 5], [6, 30], [6, 30], [6, 30], [6, 30]])
    assert (result.sparse_cells, result.cells_total) == (1, 10)
    assert result.cells[0][0].expected == 1.0
    assert result.method == "chi-square"


def test_an_expected_count_below_one_switches_to_the_exact_test() -> None:
    result = _analyze([[39, 38, 33, 4, 37], [10, 5, 2, 2, 11]])  # smallest expected 0.99
    assert result.sparse_cells == 1
    assert result.method.startswith("Fisher-Freeman-Halton")


# --- what the result reports -----------------------------------------------------------------


def test_cells_report_their_observed_counts() -> None:
    result = _analyze(PARTY)
    assert [[cell.observed for cell in row] for row in result.cells] == PARTY


def test_shares_report_the_count_the_group_total_and_the_wilson_interval_at_the_confidence() -> (
    None
):
    result = _analyze(PARTY, 0.99)
    for row, group in zip(PARTY, result.groups, strict=True):
        assert group.total == sum(row)
        for count, share in zip(row, group.shares, strict=True):
            lower, upper = wilson_bounds(count, sum(row), 0.99)
            assert (share.count, share.total) == (count, sum(row))
            assert share.share == pytest.approx(count / sum(row), abs=1e-15)
            assert share.lower == pytest.approx(lower, abs=1e-12)
            assert share.upper == pytest.approx(upper, abs=1e-12)


def test_notes_say_whether_clusters_were_declared() -> None:
    plain = _analyze([[6, 4], [3, 7]])
    assert len(plain.notes) == 3
    assert plain.notes[0].startswith(
        "Units are treated as independent, as declared: each compared unit appears once. "
    )
    assert "declares no clusters" in plain.notes[0]
    assert "Adjusted residuals" in plain.notes[1]
    assert "does not show that the groups match" in plain.notes[2]


def test_groups_with_fewer_than_five_units_are_named_in_a_warning() -> None:
    result = _analyze([[3, 2], [2, 2]])  # five units and four units
    assert result.warnings == (
        "Groups with fewer than 5 units: g1; their shares are very imprecise.",
    )


def test_groups_of_exactly_five_units_draw_no_warning() -> None:
    assert _analyze([[3, 2], [2, 3]]).warnings == ()
