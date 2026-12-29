"""Calls and cost of a plan, and what a smaller budget can do (US-78, DR-0061)."""

import json
from pathlib import Path

import pytest

from evalid.cli import main
from evalid.statistics.planning import paired_comparison_cases, smallest_checkable_margin

DETECTABLE = ["plan", "detectable", "--cases", "200", "--discordant-rate", "0.2"]
PAIRED = ["plan", "paired", "--discordant-rate", "0.2"]


def _cost(tmp_path: Path, *args: str) -> dict[str, object]:
    target = tmp_path / "plan.json"
    assert main([*args, "--json", str(target)]) == 0
    return json.loads(target.read_text(encoding="utf-8"))["result"]["cost"]


def _refused(capsys: pytest.CaptureFixture[str], *args: str) -> str:
    assert main(list(args)) == 2
    return capsys.readouterr().err


def test_repeats_versions_and_judge_calls_multiply(tmp_path: Path) -> None:
    """200 cases x 5 repeats, one new version, one judge call each: 2,000 calls."""
    cost = _cost(
        tmp_path, *DETECTABLE, "--repeats", "5", "--saved-baseline", "--judge-calls", "1",
        "--price-per-call", "0.01", "--judge-price-per-call", "0.002",
    )  # fmt: skip

    assert cost["model_calls"] == 1000
    assert cost["judge_calls"] == 1000
    assert cost["total_calls"] == 2000
    assert cost["total_cost"] == 12.0


def test_a_comparison_runs_both_versions_unless_the_baseline_is_saved(tmp_path: Path) -> None:
    both = _cost(tmp_path, *DETECTABLE, "--price-per-call", "0.01")
    saved = _cost(tmp_path, *DETECTABLE, "--price-per-call", "0.01", "--saved-baseline")

    assert (both["model_calls"], saved["model_calls"]) == (400, 200)


def test_a_one_version_plan_runs_one_version(tmp_path: Path) -> None:
    cost = _cost(tmp_path, "plan", "zero-failure", "--max-rate", "0.05", "--repeats", "2")

    assert cost["model_calls"] == 59 * 2
    assert cost["total_cost"] is None


def test_the_cost_is_exact_in_decimal(tmp_path: Path) -> None:
    """0.1 x 3 is 0.30000000000000004 in floats, which would lose a case to a 0.3 budget."""
    args = ["plan", "zero-failure", "--max-rate", "0.5", "--price-per-call", "0.1"]
    cost = _cost(tmp_path, *args, "--budget", "0.3")

    assert cost["affordable_cases"] == 3


def test_a_budget_that_covers_the_plan_says_so(capsys: pytest.CaptureFixture[str]) -> None:
    main([*DETECTABLE, "--price-per-call", "0.01", "--budget", "4"])

    out = capsys.readouterr().out
    assert "covers this plan" in out
    assert "covers 200 cases" not in out


def test_a_small_budget_says_what_the_affordable_cases_detect(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    args = [*DETECTABLE, "--price-per-call", "0.01", "--saved-baseline", "--budget", "0.6"]
    cost = _cost(tmp_path, *args)
    out = capsys.readouterr().out
    main(["plan", "detectable", "--cases", "60", "--discordant-rate", "0.2"])

    assert cost["affordable_cases"] == 60
    assert cost["affordable_measure"] == "detectable_difference"
    assert cost["affordable_value"] == pytest.approx(0.159, abs=5e-4)
    assert "15.9 points" in out
    assert "15.9 points" in capsys.readouterr().out


def test_a_call_limit_works_without_a_price(tmp_path: Path) -> None:
    cost = _cost(tmp_path, *DETECTABLE, "--saved-baseline", "--repeats", "5", "--max-calls", "304")

    assert cost["affordable_cases"] == 60


def test_the_smaller_of_two_limits_decides(tmp_path: Path) -> None:
    args = [*DETECTABLE, "--saved-baseline", "--price-per-call", "0.01", "--budget", "1"]
    cost = _cost(tmp_path, *args, "--max-calls", "70")

    assert cost["affordable_cases"] == 70


@pytest.mark.parametrize(
    ("args", "measure", "expected"),
    [
        # 1 - 0.05^(1/30): the exact one-sided bound for no failures in 30.
        (["plan", "zero-failure", "--max-rate", "0.05"], "failure_rate_bound", 0.09503),
        # Wilson at 24 of 30: z sqrt(0.16 / 30 + z^2 / 3600) / (1 + z^2 / 30), z = 1.95996.
        (["plan", "pass-rate", "--expected", "0.8", "--half-width", "0.05"],
         "interval_half_width", 0.13900),
        # (1.95996 + 0.84162) x sqrt(0.2 / 30)
        ([*PAIRED, "--margin", "0.05", "--saved-baseline"], "checkable_margin", 0.22875),
    ],
)  # fmt: skip
def test_what_thirty_affordable_cases_give(
    tmp_path: Path, args: list[str], measure: str, expected: float
) -> None:
    cost = _cost(tmp_path, *args, "--max-calls", "30")

    assert cost["affordable_cases"] == 30
    assert cost["affordable_measure"] == measure
    assert cost["affordable_value"] == pytest.approx(expected, abs=2e-4)


@pytest.mark.parametrize("difference", [-0.02, 0.0, 0.03])
def test_the_checkable_margin_inverts_the_non_inferiority_plan(difference: float) -> None:
    planned = paired_comparison_cases(0.2, difference, margin=0.06).cases
    margin = smallest_checkable_margin(planned, 0.2, difference)

    assert margin is not None
    assert margin <= 0.06
    fewer = smallest_checkable_margin(planned - 1, 0.2, difference)
    assert fewer is not None
    assert fewer > 0.06


def test_too_few_cases_for_any_margin() -> None:
    assert smallest_checkable_margin(2, 0.5) is None


def test_a_large_expected_gain_needs_no_margin() -> None:
    assert smallest_checkable_margin(5000, 0.3, 0.2) == 0


def test_a_budget_too_small_for_one_case(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([*DETECTABLE, "--max-calls", "1"]) == 0

    assert "doesn't cover one case" in capsys.readouterr().out


def test_affordable_cases_that_detect_nothing_say_so(capsys: pytest.CaptureFixture[str]) -> None:
    main([*DETECTABLE, "--saved-baseline", "--max-calls", "12"])

    assert "no difference is reliably detectable" in capsys.readouterr().out


def test_repeats_are_not_counted_as_cases(capsys: pytest.CaptureFixture[str]) -> None:
    main([*DETECTABLE, "--repeats", "5"])
    repeated = capsys.readouterr().out
    main([*DETECTABLE, "--repeats", "1"])

    assert "one run per case" in repeated
    assert "one run per case" not in capsys.readouterr().out


def test_a_judge_without_a_price_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    args = [*DETECTABLE, "--price-per-call", "0.01", "--judge-calls", "1"]

    assert "--judge-price-per-call" in _refused(capsys, *args)


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--budget", "5"], "--price-per-call"),
        (["--judge-price-per-call", "0.01"], "--judge-calls"),
        (["--judge-calls", "1", "--judge-price-per-call", "0.01"], "--price-per-call"),
        (["--price-per-call", "0", "--budget", "5"], "cost nothing"),
        (["--repeats", "0"], "at least 1"),
        (["--judge-calls", "-1"], "at least 0"),
        (["--max-calls", "0"], "at least 1"),
    ],
)
def test_options_that_make_no_total_are_refused(
    capsys: pytest.CaptureFixture[str], extra: list[str], message: str
) -> None:
    assert message in _refused(capsys, *DETECTABLE, *extra)


@pytest.mark.parametrize("value", ["-1", "nan", "inf", "1e999999", "abc"])
def test_impossible_prices_are_refused(value: str) -> None:
    try:
        code = main([*DETECTABLE, f"--price-per-call={value}"])
    except SystemExit as refusal:
        code = refusal.code

    assert code == 2


@pytest.mark.parametrize(
    ("args", "text", "keys"),
    [
        (
            ["zero-failure", "--max-rate", "0.05"],
            "59 cases with zero failures bound the failure rate at or below 5.0% with 95% "
            "confidence (exact one-sided).\n",
            {"cases", "max_rate", "confidence"},
        ),
        (
            ["pass-rate", "--expected", "0.8", "--half-width", "0.05"],
            "245 cases give a 95% Wilson interval of about +/-5.0 points around a 80% pass rate.\n",
            {"cases", "expected", "half_width", "confidence"},
        ),
        (
            ["paired", "--discordant-rate", "0.2", "--difference", "0.1"],
            "155 cases for a paired superiority check. Method: Connor (1987) paired "
            "superiority.\nAssumes discordant rate 20% (share of cases whose outcome differs "
            "between versions); expected difference +10.0 points; 80% power; 95% two-sided "
            "interval.\n",
            {"cases", "method", "assumptions"},
        ),
        (
            ["detectable", "--cases", "60", "--discordant-rate", "0.2"],
            "With 60 cases and a 20% discordant rate, improvements of about 15.9 points or "
            "more are detectable at 80% power.\n",
            {"cases", "discordant_rate", "power", "confidence", "detectable_difference"},
        ),
    ],
)
def test_no_cost_options_leave_the_plan_as_it_was(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    args: list[str],
    text: str,
    keys: set[str],
) -> None:
    target = tmp_path / "plan.json"
    main(["plan", *args, "--json", str(target)])

    assert capsys.readouterr().out == text
    assert set(json.loads(target.read_text(encoding="utf-8"))["result"]) == keys


@pytest.mark.parametrize(("calls", "decides"), [(95, False), (100, True)])
@pytest.mark.parametrize(
    "plan",
    [
        ["plan", "detectable", "--cases", "200", "--discordant-rate", "0.5"],
        [*PAIRED, "--margin", "0.05"],
    ],
)
def test_repeated_comparisons_need_twenty_affordable_cases(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    plan: list[str],
    calls: int,
    decides: bool,
) -> None:
    """`compare --repeated` gives no verdict on 19 cases, so the plan can't promise one."""
    cost = _cost(tmp_path, *plan, "--saved-baseline", "--repeats", "5", "--max-calls", str(calls))

    assert cost["affordable_cases"] == calls // 5
    assert (cost["affordable_value"] is not None) is decides
    assert ("needs at least 20 cases" in capsys.readouterr().out) is not decides


def test_a_repeated_plan_under_twenty_cases_warns(capsys: pytest.CaptureFixture[str]) -> None:
    main(["plan", "detectable", "--cases", "19", "--discordant-rate", "0.6", "--repeats", "3"])

    assert "needs at least 20 cases" in capsys.readouterr().out


def test_a_total_too_large_to_show_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    assert "too large" in _refused(capsys, *DETECTABLE, "--price-per-call", "1e308")


def test_the_output_is_ascii(capsys: pytest.CaptureFixture[str]) -> None:
    main([*DETECTABLE, "--repeats", "3", "--price-per-call", "0.0004", "--budget", "0.1"])

    assert capsys.readouterr().out.isascii()


def test_the_affordable_ci_guide_shows_the_real_output(capsys: pytest.CaptureFixture[str]) -> None:
    guide = Path(__file__).parents[1] / "docs" / "runbooks" / "affordable-ci.md"
    blocks = guide.read_text(encoding="utf-8").split("```")
    command = next(b for b in blocks if b.strip().startswith("evalid plan detectable"))
    shown = next(b for b in blocks if b.startswith("text")).removeprefix("text")
    main(command.split()[1:])

    assert capsys.readouterr().out.strip() == shown.strip()
