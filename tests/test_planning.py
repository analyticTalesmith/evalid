"""Sample-size and precision planning before a study (US-26)."""

import random

import pytest

from evalid.cli import main
from evalid.statistics.bounds import failure_rate_upper_bound
from evalid.statistics.decision import margin_verdict, newcombe_paired_difference
from evalid.statistics.pass_rate import wilson_interval
from evalid.statistics.planning import (
    cases_for_pass_rate_precision,
    cases_for_zero_failure_claim,
    detectable_paired_difference,
    paired_comparison_cases,
)
from oracles import normal_quantile


@pytest.mark.parametrize(
    ("max_rate", "confidence_level", "expected"),
    [(0.05, 0.95, 59), (0.01, 0.95, 299), (0.10, 0.90, 22), (0.01, 0.99, 459)],
)
def test_zero_failure_plan_is_the_smallest_sample_whose_bound_meets_the_target(
    max_rate: float, confidence_level: float, expected: int
) -> None:
    cases = cases_for_zero_failure_claim(max_rate, confidence_level)

    assert cases == expected
    assert failure_rate_upper_bound(0, cases, confidence_level).upper <= max_rate
    assert failure_rate_upper_bound(0, cases - 1, confidence_level).upper > max_rate


@pytest.mark.parametrize(("expected_rate", "half_width"), [(0.8, 0.05), (0.5, 0.10), (0.95, 0.03)])
def test_pass_rate_plan_is_the_smallest_sample_meeting_the_wilson_half_width(
    expected_rate: float, half_width: float
) -> None:
    cases = cases_for_pass_rate_precision(expected_rate, half_width, 0.95)

    def width(count: int) -> float:
        interval = wilson_interval(round(expected_rate * count), count, 0.95)
        return (interval.upper - interval.lower) / 2

    assert width(cases) <= half_width
    assert width(cases - 1) > half_width or round(expected_rate * (cases - 1)) != round(
        expected_rate * cases
    )


def test_superiority_plan_matches_connor_formula() -> None:
    """Connor (1987): n = [z(1-a/2) sqrt(psi) + z(1-b) sqrt(psi - d^2)]^2 / d^2."""
    psi, difference = 0.25, 0.10
    z_alpha, z_beta = normal_quantile(0.975), normal_quantile(0.80)
    expected = ((z_alpha * psi**0.5 + z_beta * (psi - difference**2) ** 0.5) / difference) ** 2

    plan = paired_comparison_cases(discordant_rate=psi, expected_difference=difference)

    assert plan.cases == int(-(-expected // 1))
    assert "Connor" in plan.method


def _simulated_power(
    cases: int,
    discordant_rate: float,
    expected_difference: float,
    margin: float | None,
    simulations: int,
    seed: int,
) -> float:
    rng = random.Random(seed)
    candidate_only = (discordant_rate + expected_difference) / 2
    baseline_only = (discordant_rate - expected_difference) / 2
    successes = 0
    for _ in range(simulations):
        baseline: list[bool] = []
        candidate: list[bool] = []
        for _ in range(cases):
            draw = rng.random()
            if draw < candidate_only:
                baseline.append(False)
                candidate.append(True)
            elif draw < candidate_only + baseline_only:
                baseline.append(True)
                candidate.append(False)
            else:
                both_pass = rng.random() < 0.7
                baseline.append(both_pass)
                candidate.append(both_pass)
        interval = newcombe_paired_difference(tuple(baseline), tuple(candidate), 0.95)
        verdict = margin_verdict(interval, margin).verdict
        wanted = ("improved",) if margin is None else ("improved", "equivalent", "non_inferior")
        successes += verdict in wanted
    return successes / simulations


@pytest.mark.parametrize(
    ("discordant_rate", "expected_difference", "margin"),
    [(0.20, 0.10, None), (0.20, 0.0, 0.08), (0.10, 0.0, 0.05)],
)
def test_planned_sample_reaches_target_power_under_the_tools_own_verdict(
    discordant_rate: float, expected_difference: float, margin: float | None
) -> None:
    """Monte Carlo check: the plan must deliver about 80% power for the real decision rule."""
    plan = paired_comparison_cases(
        discordant_rate=discordant_rate, expected_difference=expected_difference, margin=margin
    )

    power = _simulated_power(plan.cases, discordant_rate, expected_difference, margin, 600, 11)

    assert 0.72 <= power <= 0.92


def test_detectable_difference_is_the_inverse_of_the_superiority_plan() -> None:
    detectable = detectable_paired_difference(cases=100, discordant_rate=0.3)

    assert detectable is not None
    plan = paired_comparison_cases(discordant_rate=0.3, expected_difference=detectable)
    assert plan.cases == pytest.approx(100, abs=1)


def test_small_suite_has_no_reliably_detectable_difference() -> None:
    """At 12 cases with 30% discordance even a 30-point swing needs about 24 cases."""
    assert detectable_paired_difference(cases=12, discordant_rate=0.3) is None


@pytest.mark.parametrize(
    "kwargs",
    [
        {"discordant_rate": 0.0, "expected_difference": 0.1},
        {"discordant_rate": 0.2, "expected_difference": 0.3},
        {"discordant_rate": 0.2, "expected_difference": 0.0},
    ],
)
def test_paired_plan_rejects_impossible_or_undefined_inputs(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        paired_comparison_cases(**kwargs)


def test_cli_plan_prints_cases_and_assumptions(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["plan", "zero-failure", "--max-rate", "0.05"])
    zero_failure = capsys.readouterr().out
    main(["plan", "paired", "--discordant-rate", "0.2", "--margin", "0.08"])
    paired = capsys.readouterr().out
    main(["plan", "detectable", "--cases", "12", "--discordant-rate", "0.3"])
    detectable = capsys.readouterr().out

    assert exit_code == 0
    assert "59 cases" in zero_failure
    assert "Assumes" in paired
    assert "non-inferiority" in paired
    assert "12 cases" in detectable
    assert "no difference" in detectable.lower()


def test_cli_plan_output_is_ascii_for_legacy_windows_consoles(
    capsys: pytest.CaptureFixture[str],
) -> None:
    main(["plan", "pass-rate", "--expected", "0.8", "--half-width", "0.05"])
    main(["plan", "paired", "--discordant-rate", "0.2", "--margin", "0.05"])

    assert capsys.readouterr().out.isascii()


def test_plan_never_returns_zero_cases() -> None:
    plan = paired_comparison_cases(discordant_rate=1.0, expected_difference=1.0, margin=0.05)

    assert plan.cases >= 1


def test_non_inferiority_plan_names_its_approximation() -> None:
    plan = paired_comparison_cases(discordant_rate=0.04, expected_difference=0.0, margin=0.05)

    assert any("low discordance" in assumption for assumption in plan.assumptions)
