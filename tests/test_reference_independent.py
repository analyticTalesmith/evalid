"""Two independent groups: Fisher exact, Newcombe difference, score ratio (DR-0006, DR-0009)."""

import pytest

from evalid.statistics.independent import (
    fisher_exact_two_sided,
    newcombe_independent_difference,
    score_ratio_interval,
    score_ratio_statistic,
)
from oracles import (
    fisher_exact_p_value,
    independent_interval,
    normal_quantile,
    score_ratio_test_statistic,
)

TABLES = [
    (12, 40, 25, 45),
    (0, 10, 7, 12),
    (5, 5, 3, 9),
    (30, 31, 29, 30),
    (1, 200, 9, 210),
    (45, 60, 160, 200),
    (3, 4, 1, 4),
]


@pytest.mark.parametrize(("x1", "n1", "x2", "n2"), TABLES)
def test_fisher_matches_scipy(x1: int, n1: int, x2: int, n2: int) -> None:
    expected = fisher_exact_p_value([[x1, n1 - x1], [x2, n2 - x2]])

    assert fisher_exact_two_sided(x1, n1, x2, n2) == pytest.approx(expected, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize(("x1", "n1", "x2", "n2"), TABLES)
def test_newcombe_difference_matches_statsmodels(x1: int, n1: int, x2: int, n2: int) -> None:
    interval = newcombe_independent_difference(x1, n1, x2, n2, 0.95)

    assert (interval.lower, interval.upper) == pytest.approx(
        independent_interval(x1, n1, x2, n2, "diff", "newcomb"), abs=1e-9
    )
    assert interval.estimate == pytest.approx(x1 / n1 - x2 / n2)


@pytest.mark.parametrize(
    ("x1", "n1", "x2", "n2"), [t for t in TABLES if t[2] and t[0] < t[1]] + [(10, 12, 160, 200)]
)
def test_score_ratio_matches_statsmodels(x1: int, n1: int, x2: int, n2: int) -> None:
    interval = score_ratio_interval(x1, n1, x2, n2, 0.95)

    assert interval is not None
    assert (interval.lower, interval.upper) == pytest.approx(
        independent_interval(x1, n1, x2, n2, "ratio", "score"), rel=1e-7, abs=1e-9
    )
    assert interval.estimate == pytest.approx((x1 / n1) / (x2 / n2))


@pytest.mark.parametrize(
    ("x1", "n1", "x2", "n2"),
    [(5, 5, 3, 9), (20, 20, 20, 20), (12, 12, 9, 10), (3, 131, 5, 5), (40, 50, 20, 20)],
)
def test_score_ratio_bounds_solve_the_score_equation_when_a_group_passes_every_case(
    x1: int, n1: int, x2: int, n2: int
) -> None:
    """statsmodels' root search returns a bracket edge here, so check the definition.

    The statistic itself is checked against statsmodels in the next test, so this is not
    circular.
    """
    interval = score_ratio_interval(x1, n1, x2, n2, 0.95)
    critical = normal_quantile(0.975)

    assert interval is not None
    assert interval.lower < interval.estimate < interval.upper
    assert score_ratio_statistic(x1, n1, x2, n2, interval.lower) == pytest.approx(critical)
    assert score_ratio_statistic(x1, n1, x2, n2, interval.upper) == pytest.approx(-critical)


@pytest.mark.parametrize(
    ("x1", "n1", "x2", "n2", "ratio"),
    [
        (3, 131, 5, 5, 0.05),
        (40, 50, 20, 20, 0.7),
        (20, 20, 20, 20, 1.1),
        (5, 5, 3, 9, 2.0),
        (10, 12, 160, 200, 0.69),
        (0, 10, 7, 12, 0.3),
    ],
)
def test_score_statistic_matches_statsmodels_at_boundary_rates(
    x1: int, n1: int, x2: int, n2: int, ratio: float
) -> None:
    assert score_ratio_statistic(x1, n1, x2, n2, ratio) == pytest.approx(
        score_ratio_test_statistic(x1, n1, x2, n2, ratio), rel=1e-9, abs=1e-12
    )


def test_small_high_pass_group_is_not_given_a_falsely_narrow_ratio() -> None:
    """10/12 against 160/200: Katz gives a lower limit of 0.80; the score interval 0.69."""
    interval = score_ratio_interval(10, 12, 160, 200, 0.95)

    assert interval is not None
    assert interval.lower == pytest.approx(0.686, abs=1e-3)


def test_ratio_is_undefined_only_when_the_reference_has_no_passes() -> None:
    assert score_ratio_interval(4, 10, 0, 12, 0.95) is None
    zero = score_ratio_interval(0, 10, 7, 12, 0.95)
    assert zero is not None
    assert zero.lower == 0.0
    assert zero.upper > 0


def test_newcombe_independent_matches_published_example() -> None:
    """Newcombe (1998) independent-proportions paper, example (a): 56/70 vs 48/80."""
    interval = newcombe_independent_difference(56, 70, 48, 80, 0.95)

    assert (round(interval.lower, 4), round(interval.upper, 4)) == (0.0524, 0.3339)
