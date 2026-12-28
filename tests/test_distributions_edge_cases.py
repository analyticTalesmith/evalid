"""Edge cases and precision checks for the distribution functions.

These cover faults found by mutation testing (DR-0041): behaviour that no earlier test pinned.
Each test checks a public result against SciPy (the project's oracle), a published formula or
a mathematical property, not the shape of the code."""

import math
from statistics import NormalDist

import pytest

from evalid.statistics.distributions import (
    chi2_quantile,
    chi2_survival,
    f_cdf,
    f_quantile,
    f_tails,
    noncentral_f_cdf,
    noncentral_t_cdf,
    regularized_beta,
    t_quantile,
)
from oracles import regularized_beta_reference, scipy_distribution

# --- the regularized incomplete beta -------------------------------------------------------

BETA_CASES = [
    (0.3, 2.0, 5.0),
    (0.5, 0.5, 0.5),
    (0.9, 8.0, 1.5),
    (0.01, 0.7, 30.0),
    (0.999, 12.0, 0.3),
    (0.45, 300.0, 310.0),
]


@pytest.mark.parametrize(("x", "a", "b"), BETA_CASES)
def test_regularized_beta_matches_scipy(x: float, a: float, b: float) -> None:
    assert regularized_beta(x, a, b) == pytest.approx(
        regularized_beta_reference(x, a, b), rel=1e-10
    )


@pytest.mark.parametrize(("x", "a", "b"), BETA_CASES)
def test_regularized_beta_complement_symmetry(x: float, a: float, b: float) -> None:
    assert regularized_beta(x, a, b) + regularized_beta(1 - x, b, a) == pytest.approx(
        1.0, abs=1e-12
    )


@pytest.mark.parametrize(("x", "expected"), [(0.0, 0.0), (-0.5, 0.0), (1.0, 1.0), (1.5, 1.0)])
def test_regularized_beta_outside_the_open_interval(x: float, expected: float) -> None:
    assert regularized_beta(x, 2.0, 3.0) == expected


# --- F tails --------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [0.0, -1.0, -1e-300])
def test_f_tails_at_or_below_zero(value: float) -> None:
    assert f_tails(value, 3, 5) == (0.0, 1.0)
    assert f_cdf(value, 3, 5) == 0.0


def test_f_tails_when_the_value_underflows_to_the_lower_end() -> None:
    # The scaled ratio is below the smallest double, so the lower tail is 0, not a domain error.
    assert f_tails(5e-324, 1, 5) == (0.0, 1.0)


def test_f_tails_when_the_value_saturates_to_the_upper_end() -> None:
    # The denominator share is below the smallest double, so the upper tail is 0.
    assert f_tails(1e308, 1, 1e-20) == (1.0, 0.0)


@pytest.mark.parametrize(
    ("value", "d1", "d2"),
    [(0.5, 3, 5), (2.0, 4, 20), (50.0, 3, 5), (1e6, 3, 5), (1e-3, 8, 12), (3.0, 500, 600)],
)
def test_f_tails_match_scipy_in_both_tails(value: float, d1: float, d2: float) -> None:
    lower, upper = f_tails(value, d1, d2)
    assert lower == pytest.approx(float(scipy_distribution("f", "cdf", value, d1, d2)), rel=1e-9)
    assert upper == pytest.approx(float(scipy_distribution("f", "sf", value, d1, d2)), rel=1e-9)


# --- F and t quantiles ---------------------------------------------------------------------


@pytest.mark.parametrize("probability", [1e-10, 0.001, 0.05, 0.3, 0.5, 0.5000001, 0.7, 0.95, 0.999])
@pytest.mark.parametrize(("d1", "d2"), [(1, 1), (3, 5), (10, 40), (0.5, 2.5)])
def test_f_quantile_matches_scipy(probability: float, d1: float, d2: float) -> None:
    assert f_quantile(probability, d1, d2) == pytest.approx(
        float(scipy_distribution("f", "ppf", probability, d1, d2)), rel=1e-9
    )


def test_f_quantile_keeps_precision_in_the_upper_tail() -> None:
    tail = 2.0**-40  # exactly representable, so 1 - tail loses nothing
    assert f_quantile(1 - tail, 3, 5) == pytest.approx(
        float(scipy_distribution("f", "isf", tail, 3, 5)), rel=1e-12
    )


@pytest.mark.parametrize("probability", [0.0, 1.0, -0.1, 1.5, float("nan")])
def test_f_quantile_rejects_probabilities_outside_the_open_interval(probability: float) -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        f_quantile(probability, 3, 5)


@pytest.mark.parametrize(
    ("d1", "d2"),
    [
        (0, 5),
        (3, 0),
        (-1, 5),
        (3, -1),
        (-1, -1),
        (float("inf"), 5),
        (3, float("inf")),
        (float("nan"), 5),
        (1e308, 1e308),  # the sum overflows even though each is finite
    ],
)
def test_f_quantile_rejects_invalid_degrees_of_freedom(d1: float, d2: float) -> None:
    with pytest.raises(ValueError, match="positive, finite"):
        f_quantile(0.9, d1, d2)


@pytest.mark.parametrize(
    ("probability", "d1", "d2"),
    [
        (0.999, 1, 0.01),  # the quantile is above 1e300
        (0.001, 0.01, 5),  # the quantile is below 1e-300
    ],
)
def test_f_quantile_refuses_an_unrepresentable_answer(
    probability: float, d1: float, d2: float
) -> None:
    with pytest.raises(ValueError, match="representable"):
        f_quantile(probability, d1, d2)


def test_f_quantile_round_trips_through_the_cdf() -> None:
    for probability in (0.01, 0.4, 0.9):
        assert f_cdf(f_quantile(probability, 6, 9), 6, 9) == pytest.approx(probability, abs=1e-12)


def test_t_quantile_is_antisymmetric_and_zero_at_the_median() -> None:
    assert t_quantile(0.5, 7) == 0.0
    for probability in (0.6, 0.9, 0.975, 0.9999):
        upper = t_quantile(probability, 7)
        assert upper > 0
        assert t_quantile(1 - probability, 7) == pytest.approx(-upper, rel=1e-9)
        assert upper == pytest.approx(
            float(scipy_distribution("t", "ppf", probability, 7)), rel=1e-9
        )


# --- chi-square -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "df"),
    [(0.5, 1), (3.0, 4), (30.0, 4), (120.0, 100), (1e-6, 3), (400.0, 20), (60.0, 0.5)],
)
def test_chi2_survival_matches_scipy(value: float, df: float) -> None:
    assert chi2_survival(value, df) == pytest.approx(
        float(scipy_distribution("chi2", "sf", value, df)), rel=1e-9
    )


def test_chi2_survival_at_or_below_zero() -> None:
    assert chi2_survival(0.0, 3) == 1.0
    assert chi2_survival(-2.0, 3) == 1.0


def test_chi2_survival_just_above_the_mean_with_very_many_degrees_of_freedom() -> None:
    df = 2e7
    for offset in (2.0, 3.0, 3.9):  # chi-square value = df + offset, just above the mean
        value = df + offset
        assert chi2_survival(value, df) == pytest.approx(
            float(scipy_distribution("chi2", "sf", value, df)), abs=1e-7
        )


@pytest.mark.parametrize("probability", [1e-5, 0.001, 0.05, 0.5, 0.95, 0.999])
@pytest.mark.parametrize("df", [1, 4, 30, 0.5])
def test_chi2_quantile_matches_scipy(probability: float, df: float) -> None:
    assert chi2_quantile(probability, df) == pytest.approx(
        float(scipy_distribution("chi2", "ppf", probability, df)), rel=1e-9
    )


def test_chi2_quantile_keeps_precision_in_the_upper_tail() -> None:
    tail = 2.0**-40
    assert chi2_quantile(1 - tail, 4) == pytest.approx(
        float(scipy_distribution("chi2", "isf", tail, 4)), rel=1e-12
    )


@pytest.mark.parametrize("probability", [0.0, 1.0, -0.1, 1.5])
def test_chi2_quantile_rejects_probabilities_outside_the_open_interval(probability: float) -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        chi2_quantile(probability, 4)


def test_chi2_quantile_underflows_to_zero_when_the_mass_is_below_the_smallest_double() -> None:
    # With 0.01 degrees of freedom, 3% of the mass lies below e^-690, the smallest value searched.
    mass_below = 1 - chi2_survival(math.exp(math.log(1e-300)), 0.01)
    assert 0 < mass_below < 0.5
    assert chi2_quantile(mass_below, 0.01) == 0.0
    assert chi2_quantile(mass_below / 2, 0.01) == 0.0
    assert chi2_quantile(0.2, 0.01) > 0.0


# --- noncentral t ---------------------------------------------------------------------------


def _as_26_7_10(t: float, df: float, ncp: float) -> float:
    """Abramowitz and Stegun 26.7.10, written out independently of the library."""
    z = (t * (1 - 1 / (4 * df)) - ncp) / math.sqrt(1 + t**2 / (2 * df))
    return NormalDist().cdf(z)


@pytest.mark.parametrize(
    ("t", "df", "ncp"),
    [
        (1500.0, 5, 1400.0),
        (1100.0, 30, 1200.0),
        (1250.0, 12, 1001.0),
        (100.0, 8, -1500.0),
        (2e4, 100, 1.5e4),
    ],
)
def test_noncentral_t_cdf_beyond_the_series_range_is_the_documented_approximation(
    t: float, df: float, ncp: float
) -> None:
    assert noncentral_t_cdf(t, df, ncp) == pytest.approx(_as_26_7_10(t, df, ncp), abs=1e-12)


def test_noncentral_t_cdf_beyond_the_series_range_is_close_to_scipy_for_many_df() -> None:
    # The stated error is about 1e-4 at 100,000 df.
    assert noncentral_t_cdf(1100.0, 1e5, 1050.0) == pytest.approx(
        float(scipy_distribution("nct", "cdf", 1100.0, 1e5, 1050.0)), abs=3e-4
    )


def test_noncentral_t_cdf_at_the_series_limit_uses_the_exact_series() -> None:
    # ncp = 1000 is the last value the series handles; the approximation is off by about 1e-3 here.
    assert noncentral_t_cdf(990.0, 20, 1000.0) == pytest.approx(
        float(scipy_distribution("nct", "cdf", 990.0, 20, 1000.0)), abs=1e-9
    )


def test_noncentral_t_cdf_when_t_squared_overflows() -> None:
    assert noncentral_t_cdf(1e200, 5, 2.0) == 1.0
    assert noncentral_t_cdf(1e200, 5, 2000.0) == 1.0
    assert noncentral_t_cdf(float("inf"), 5, 2.0) == 1.0
    assert noncentral_t_cdf(-1e200, 5, 2.0) == 0.0


def test_noncentral_t_cdf_at_zero_and_one() -> None:
    assert noncentral_t_cdf(0.0, 5, 1.0) == pytest.approx(NormalDist().cdf(-1.0), abs=1e-15)
    assert noncentral_t_cdf(1e-200, 5, 1.0) == pytest.approx(NormalDist().cdf(-1.0), abs=1e-15)
    assert noncentral_t_cdf(1.0, 5, 1.0) == pytest.approx(
        float(scipy_distribution("nct", "cdf", 1.0, 5, 1.0)), abs=1e-12
    )


@pytest.mark.parametrize(("df", "ncp"), [(1, 0.0), (5, 1e-160), (30, -1e-170)])
def test_noncentral_t_cdf_for_a_vanishing_noncentrality_is_the_central_t(
    df: float, ncp: float
) -> None:
    for t in (0.5, 2.0, 40.0):
        assert noncentral_t_cdf(t, df, ncp) == pytest.approx(
            float(scipy_distribution("t", "cdf", t, df)), abs=1e-12
        )
    assert noncentral_t_cdf(5e9, 1, 0.0) <= 1.0


@pytest.mark.parametrize("ncp", [-20.0, -3.0, 0.7, 4.0, 25.0, 300.0, -300.0])
@pytest.mark.parametrize("df", [2, 9, 60])
def test_noncentral_t_cdf_matches_scipy(df: float, ncp: float) -> None:
    for t in (-5.0, 0.3, 2.0, ncp, ncp * 1.1 + 1.0):
        assert noncentral_t_cdf(t, df, ncp) == pytest.approx(
            float(scipy_distribution("nct", "cdf", t, df, ncp)), abs=1e-10
        )


@pytest.mark.parametrize(
    ("t", "df", "ncp"), [(5669.5, 5, -5.0), (179.1, 10, -5.0), (90.0, 10, -5.0)]
)
def test_noncentral_t_cdf_never_exceeds_one(t: float, df: float, ncp: float) -> None:
    # The series sums to 1 plus rounding error here; the result must still be a probability.
    result = noncentral_t_cdf(t, df, ncp)
    assert 0.0 <= result <= 1.0


# --- noncentral F ---------------------------------------------------------------------------


def _as_26_6_27(value: float, d1: float, d2: float, ncp: float) -> float:
    """Abramowitz and Stegun 26.6.27, written out independently of the library."""
    h = d1 + ncp
    b = 2 * (d1 + 2 * ncp) / (9 * h * h)
    c = 2 / (9 * d2)
    cube_root = (d1 * value / h) ** (1 / 3)
    return NormalDist().cdf(((1 - c) * cube_root - (1 - b)) / math.sqrt(c * cube_root**2 + b))


LARGE_NCF_CASES = [(3, 20, 2e4), (5, 100, 1.5e4), (2, 1000, 5e4), (1, 40, 10_001.0)]


@pytest.mark.parametrize(("d1", "d2", "ncp"), LARGE_NCF_CASES)
def test_noncentral_f_cdf_beyond_the_series_range_is_the_documented_approximation(
    d1: float, d2: float, ncp: float
) -> None:
    for level in (0.1, 0.5, 0.9):  # points where the CDF is neither 0 nor 1
        value = float(scipy_distribution("ncf", "ppf", level, d1, d2, ncp))
        assert noncentral_f_cdf(value, d1, d2, ncp) == pytest.approx(
            _as_26_6_27(value, d1, d2, ncp), abs=1e-12
        )
        # The stated error of the approximation is below 0.003.
        assert noncentral_f_cdf(value, d1, d2, ncp) == pytest.approx(level, abs=0.003)


def test_noncentral_f_cdf_at_the_series_limit_uses_the_exact_series() -> None:
    # ncp = 1e4 is the last value the series handles.
    for level in (0.1, 0.5, 0.9):
        value = float(scipy_distribution("ncf", "ppf", level, 3, 40, 1e4))
        assert noncentral_f_cdf(value, 3, 40, 1e4) == pytest.approx(level, abs=1e-9)


@pytest.mark.parametrize("value", [0.0, -1.0, -1e-300])
def test_noncentral_f_cdf_at_or_below_zero(value: float) -> None:
    assert noncentral_f_cdf(value, 3, 5, 2.0) == 0.0
    assert noncentral_f_cdf(value, 3, 5, 0.0) == 0.0


def test_noncentral_f_cdf_with_no_noncentrality_is_the_central_f() -> None:
    assert noncentral_f_cdf(2.5, 3, 5, 0.0) == f_cdf(2.5, 3, 5)


@pytest.mark.parametrize(
    ("value", "d1", "d2", "ncp"),
    [
        (3440.0393446470057, 30, 100, 20.0),
        (62891.94837231806, 5, 10, 20.0),
        (172.2490617955101, 10, 100, 200.0),
    ],
)
def test_noncentral_f_cdf_never_exceeds_one(value: float, d1: float, d2: float, ncp: float) -> None:
    # The mixture sums to 1 plus rounding error here; the result must still be a probability.
    assert 0.0 <= noncentral_f_cdf(value, d1, d2, ncp) <= 1.0


@pytest.mark.parametrize("ncp", [0.4, 3.0, 20.0, 150.0, 2500.0])
@pytest.mark.parametrize(("d1", "d2"), [(1, 5), (4, 30), (12, 400)])
def test_noncentral_f_cdf_matches_scipy(d1: float, d2: float, ncp: float) -> None:
    for value in (0.2, 1.0, 2.5, 9.0):
        expected = float(scipy_distribution("ncf", "cdf", value, d1, d2, ncp))
        if math.isnan(expected):
            # The SciPy that Python 3.11 gets returns NaN here; newer versions return about 0.
            assert (d1, d2, ncp) == (4, 30, 2500.0)
            expected = 0.0
        assert noncentral_f_cdf(value, d1, d2, ncp) == pytest.approx(expected, abs=1e-10)


def test_the_normal_cdf_keeps_its_far_tail_on_every_python() -> None:
    # Python 3.11 to 3.13's NormalDist().cdf returns 0 below about -8.3.
    from evalid.statistics.distributions import normal_cdf

    for z in (-37.0, -33.46, -9.0, -5.0, -1.96, -0.1, 0.0, 0.1, 1.96, 9.0):
        assert normal_cdf(z) == pytest.approx(
            float(scipy_distribution("norm", "cdf", z)), rel=1e-12
        )
