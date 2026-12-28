"""US-75, DR-0057: limits on latency, cost and score in the gate."""

import json
from math import exp, log
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from evalid.cli import main
from oracles import paired_test
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, row, write_export

Values = list[float]
Rows = list[dict[str, Any]]
STRICT = 'block_on = "not_shown_safe"\n'
rng = np.random.default_rng(75)
BASE: Values = [round(float(v), 3) for v in rng.lognormal(5, 0.6, 100)]
NOISE: Values = [float(v) for v in rng.lognormal(0, 0.15, 100)]


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)


def _rows(field: str, values: Values) -> Rows:
    rows = [row(f"case-{i}", passed=True, score=1.0) for i in range(len(values))]
    for item, value in zip(rows, values, strict=True):
        item[field] = value
    return rows


def _priced(costs: Values) -> Rows:
    """Rows whose provider gave a price, which is how a real cost of zero looks."""
    rows = _rows("cost", costs)
    for item, cost in zip(rows, costs, strict=True):
        item["response"]["cost"] = cost
    return rows


def _times(factor: float) -> Values:
    return [v * factor * n for v, n in zip(BASE, NOISE, strict=True)]


def _config(root: Path, limits: str, extra: str = "", baseline: str = "baseline.json") -> Path:
    path = root / "eval-gate.toml"
    path.write_text(
        f'name = "limits"\n[gate]\nbaseline = "{baseline}"\ncandidate = "candidate.json"\n'
        'report = "out/report.md"\nsummary = "out/summary.json"\nmargin = 0.05\n'
        f"bootstrap_iterations = 50\n{extra}[gate.limits]\n{limits}\n",
        "utf-8",
    )
    return path


def _gate(root: Path, baseline: Rows, candidate: Rows, limits: str, extra: str = "") -> int:
    write_export(root / "baseline.json", baseline)
    write_export(root / "candidate.json", candidate)
    return main(["gate", "--config", str(_config(root, limits, extra))])


def _summary(root: Path) -> dict[str, Any]:
    return json.loads((root / "out/summary.json").read_text("utf-8"))


def _limit(root: Path) -> dict[str, Any]:
    (found,) = _summary(root)["limits"]
    return found


@pytest.mark.parametrize(
    ("field", "limit"), [("latencyMs", "latency_increase = 0.2"), ("cost", "cost_increase = 0.2")]
)
def test_an_increase_beyond_the_limit_blocks(tmp_path: Path, field: str, limit: str) -> None:
    before = _rows(field, BASE)
    assert _gate(tmp_path, before, _rows(field, _times(1.0)), limit) == 0
    assert (_summary(tmp_path)["status"], _limit(tmp_path)["status"]) == ("passed", "within")

    assert _gate(tmp_path, before, _rows(field, _times(90)), limit) == 1
    reason = " ".join(_summary(tmp_path)["reasons"])
    assert "exceeds its limit" in reason and "limit +20.0%" in reason
    assert "## Limits" in (tmp_path / "out/report.md").read_text("utf-8")


def test_an_unclear_increase_warns_and_blocks_in_strict_mode(tmp_path: Path) -> None:
    before, after = _rows("latencyMs", BASE), _rows("latencyMs", _times(1.2))
    assert _gate(tmp_path, before, after, "latency_increase = 0.2") == 0
    summary = _summary(tmp_path)
    assert (summary["status"], _limit(tmp_path)["status"]) == ("warning", "inconclusive")
    assert "can't show that latency is within its limit" in " ".join(summary["reasons"])
    assert _gate(tmp_path, before, after, "latency_increase = 0.2", STRICT) == 1


def test_a_score_decrease_beyond_the_limit_blocks(tmp_path: Path) -> None:
    before = _rows("score", [0.8 + 0.01 * (i % 7) for i in range(100)])
    after = _rows("score", [0.6 + 0.01 * (i % 5) for i in range(100)])
    assert _gate(tmp_path, before, after, "score_decrease = 0.05") == 1
    assert _limit(tmp_path)["change"] == pytest.approx(-0.21, abs=0.01)
    assert _gate(tmp_path, after, before, "score_decrease = 0.05") == 0


def test_intervals_match_scipy(tmp_path: Path) -> None:
    after = _times(1.3)
    limits = "latency_increase = 0.2\ncost_increase = 0.2\nscore_decrease = 0.1"
    rows = [_rows("latencyMs", v) for v in (BASE, after)]
    for items, values in zip(rows, (BASE, after), strict=True):
        for item, value in zip(items, values, strict=True):
            item["cost"], item["score"] = value, value / 1000
    _gate(tmp_path, rows[0], rows[1], limits)
    latency, cost, score = _summary(tmp_path)["limits"]

    typical = paired_test([log(v) for v in after], [log(v) for v in BASE], 0.95)[3:]
    ends = [exp(end) - 1 for end in typical]
    assert (latency["lower"], latency["upper"]) == pytest.approx(ends, rel=1e-9)
    # Fieller's limits are the ratios at which the paired t test has p = 0.05.
    assert cost["change"] == pytest.approx(sum(after) / sum(BASE) - 1)
    for end in (cost["lower"], cost["upper"]):
        scaled = [(1 + end) * v for v in BASE]
        assert paired_test(after, scaled, 0.95)[2] == pytest.approx(0.05, rel=1e-6)
    before, scores = [v / 1000 for v in BASE], [v / 1000 for v in after]
    assert score["upper"] == pytest.approx(paired_test(scores, before, 0.95)[4], rel=1e-9)
    # The lower end allows for one more case, falling from the top score to zero.
    with_drop = paired_test([*scores, 0.0], [*before, max(before)], 0.95)
    assert score["lower"] == pytest.approx(with_drop[3], rel=1e-9)


def test_exactly_the_limit_is_within_it(tmp_path: Path) -> None:
    after = _rows("cost", [v * 1.2 for v in BASE])
    assert _gate(tmp_path, _rows("cost", BASE), after, "cost_increase = 0.2") == 0
    assert _limit(tmp_path)["status"] == "within"


def test_a_cost_ratio_with_no_bounded_interval_is_inconclusive(tmp_path: Path) -> None:
    """One case has nearly all of the baseline's cost, so its mean isn't clearly above zero."""
    before = _rows("cost", [100.0, 0.01, 0.02, 0.01])
    after = _rows("cost", [90.0, 0.03, 0.01, 0.05])
    assert _gate(tmp_path, before, after, "cost_increase = 0.2") == 0
    found = _limit(tmp_path)
    assert (found["status"], found["lower"], found["upper"]) == ("inconclusive", None, None)


def test_cached_and_error_rows_are_not_measured(tmp_path: Path) -> None:
    after = _rows("latencyMs", _times(1.0))
    for item in after[:10]:
        item["response"]["cached"] = True
        item["latencyMs"] = 1
    after[10] = row("case-10", passed=False, error=True) | {"latencyMs": 60_000}
    assert _gate(tmp_path, _rows("latencyMs", BASE), after, "latency_increase = 0.2") == 0
    found = _limit(tmp_path)
    assert (found["cases"], found["unmeasured_cases"]) == (89, 11)
    assert "latency was measured on 89 of 100 cases" in " ".join(_summary(tmp_path)["reasons"])


def test_repeats_count_once_per_case(tmp_path: Path) -> None:
    before = _rows("latencyMs", BASE)
    after = [r for f in (0.5, 1.0, 2.0) for r in _rows("latencyMs", [v * f for v in BASE])]
    extra = "repeated = true\n"
    assert _gate(tmp_path, before * 3, after, "latency_increase = 0.2", extra) == 0
    found = _limit(tmp_path)
    # The typical value of a case is the geometric mean of its runs, here unchanged.
    assert found["cases"] == 100 and found["change"] == pytest.approx(0)


@pytest.mark.parametrize("side", ["baseline", "candidate"])
def test_a_limit_that_cannot_be_measured_is_refused(
    tmp_path: Path, side: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with_values, without = _rows("latencyMs", BASE), _rows("score", [1.0] * 100)
    rows = (without, with_values) if side == "baseline" else (with_values, without)
    assert _gate(tmp_path, *rows, "latency_increase = 0.2") == 2
    message = capsys.readouterr().err
    assert side in message and "`latency_increase`" in message


def test_a_free_baseline_has_no_cost_increase(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    free = _priced([0.0] * 100)
    assert _gate(tmp_path, free, _rows("cost", BASE), "cost_increase = 0.2") == 2
    assert "cost nothing" in capsys.readouterr().err


@pytest.mark.parametrize(
    "limits",
    [
        "latency_increase = 20",  # 20 meant as a percentage
        "cost_increase = 5",
        "latency_increase = -0.1",
        "cost_increase = nan",
        "score_decrease = true",
        'latency_increase = "20%"',
        "latency = 0.2",
    ],
)
def test_bad_limits_are_refused(
    tmp_path: Path, limits: str, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = _rows("latencyMs", BASE)
    assert _gate(tmp_path, rows, rows, limits) == 2
    message = capsys.readouterr().err
    assert limits.split(" =")[0] in message and "Unknown keys in [gate] " not in message


def test_an_accepted_baseline_keeps_latency_and_cost_but_not_cached_ones(tmp_path: Path) -> None:
    rows = _rows("latencyMs", BASE)
    for item, value in zip(rows, BASE, strict=True):
        item["cost"] = value / 1000
    rows[0]["response"]["cached"] = True
    write_export(tmp_path / "candidate.json", rows)
    limits = "latency_increase = 0.2\ncost_increase = 0.2"
    config = _config(tmp_path, limits, baseline="baseline.jsonl")
    assert main(["baseline", "accept", "--config", str(config)]) == 0
    stored = [json.loads(x) for x in (tmp_path / "baseline.jsonl").read_text("utf-8").splitlines()]
    assert "latency_ms" not in stored[0] and "cost" not in stored[0]
    assert (stored[1]["latency_ms"], stored[1]["cost"]) == (BASE[1], BASE[1] / 1000)

    slow = [item | {"latencyMs": item["latencyMs"] * 90} for item in rows]
    write_export(tmp_path / "candidate.json", slow)
    assert main(["gate", "--config", str(config)]) == 1
    assert main(["baseline", "accept", "--config", str(config)]) == 2  # needs a reason


def test_a_clear_cost_increase_blocks_even_without_a_bounded_interval(tmp_path: Path) -> None:
    """Almost every baseline case was free, so the ratio has no upper bound, but each case
    now costs far more than the limit allows."""
    before = _priced([0.01, 0.012, 0.009] + [0.0] * 97)
    after = _priced([0.01 + 0.0001 * (i % 9) for i in range(100)])
    assert _gate(tmp_path, before, after, "cost_increase = 0.2") == 1
    found = _limit(tmp_path)
    assert (found["status"], found["upper"]) == ("exceeded", None)


def test_a_model_without_a_price_is_not_free(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Promptfoo exports a cost of 0 when it has no price for the model."""
    unpriced = _rows("cost", [0.0] * 100)
    assert _gate(tmp_path, _priced(BASE), unpriced, "cost_increase = 0.2") == 2
    assert "the candidate has no usable cost" in capsys.readouterr().err


def test_a_negative_cost_is_refused(tmp_path: Path) -> None:
    after = _rows("cost", [*BASE[:-1], -500.0])
    assert _gate(tmp_path, _rows("cost", BASE), after, "cost_increase = 0.2") == 2


@pytest.mark.parametrize(
    ("cases", "dropped", "status"),
    [(3, 0, "inconclusive"), (40, 0, "inconclusive"), (100, 0, "within"), (100, 2, "inconclusive")],
)
def test_unchanged_scores_do_not_rule_out_rare_drops(
    tmp_path: Path, cases: int, dropped: int, status: str
) -> None:
    after = _rows("score", [0.0] * dropped + [1.0] * (cases - dropped))
    _gate(tmp_path, _rows("score", [1.0] * cases), after, "score_decrease = 0.05")
    assert _limit(tmp_path)["status"] == status


@pytest.mark.parametrize("scale", [1, 10])
def test_small_score_changes_do_not_hide_rare_drops(tmp_path: Path, scale: float) -> None:
    """Continuous scores always vary a little, and that says nothing about rare drops."""
    before = _rows("score", [0.9 * scale] * 100)
    jitter = [0.0, 0.0] + [(0.9 + 0.001 * (i % 5 - 2)) * scale for i in range(98)]
    limit = f"score_decrease = {0.05 * scale}"
    _gate(tmp_path, before, _rows("score", jitter), limit)
    assert _limit(tmp_path)["status"] == "inconclusive"
    _gate(tmp_path, before, _rows("score", jitter[2:] + [0.9 * scale] * 2), limit)
    assert _limit(tmp_path)["status"] == "within"


@pytest.mark.parametrize(
    ("factor", "status"), [(1.0, "within"), (0.9, "within"), (0.0, "within"), (5.0, "exceeded")]
)
def test_the_same_cost_change_in_every_case_is_decided(
    tmp_path: Path, factor: float, status: str
) -> None:
    """One case has nearly all the cost, but nothing about the change is uncertain."""
    costs = [100.0] + [0.01] * 59
    after = _priced([v * factor for v in costs])
    _gate(tmp_path, _priced(costs), after, "cost_increase = 0.2")
    assert _limit(tmp_path)["status"] == status


def test_errors_are_unmeasured_for_latency_only(tmp_path: Path) -> None:
    after = _priced(BASE)
    after[7] = row("case-7", passed=False, error=True)
    _gate(tmp_path, _priced(BASE), after, "cost_increase = 0.2\nscore_decrease = 0.5")
    assert [x["unmeasured_cases"] for x in _summary(tmp_path)["limits"]] == [0, 0]


def test_slow_cases_that_time_out_are_counted_as_unmeasured(tmp_path: Path) -> None:
    after = _rows("latencyMs", _times(1.0))
    after[7] = row("case-7", passed=False, error=True)
    _gate(tmp_path, _rows("latencyMs", BASE), after, "latency_increase = 0.2")
    assert (_limit(tmp_path)["cases"], _limit(tmp_path)["unmeasured_cases"]) == (99, 1)
    assert _summary(tmp_path)["status"] == "warning"


def test_added_and_edited_cases_are_not_compared(tmp_path: Path) -> None:
    after = _rows("latencyMs", _times(1.0))
    after[0]["latencyMs"] = 1e9
    after[0]["testCase"]["threshold"] = 0.1
    added = _rows("latencyMs", [1e9] * 103)[100:]
    limits, allow = "latency_increase = 0.2", "allow_case_changes = true\n"
    assert _gate(tmp_path, _rows("latencyMs", BASE), after + added, limits, allow) == 0
    found = _limit(tmp_path)
    assert (found["status"], found["cases"], found["unmeasured_cases"]) == ("within", 99, 0)


def test_repeated_costs_are_averaged_not_summed(tmp_path: Path) -> None:
    extra = "repeated = true\ncandidate_repeats = 2\n"
    before, after = _rows("cost", BASE) * 3, _rows("cost", BASE) * 2
    assert _gate(tmp_path, before, after, "cost_increase = 0.2", extra) == 0
    assert _limit(tmp_path)["change"] == pytest.approx(0)


def test_the_configs_confidence_is_used(tmp_path: Path) -> None:
    after = _times(1.0)
    rows = _rows("latencyMs", BASE), _rows("latencyMs", after)
    _gate(tmp_path, *rows, "latency_increase = 0.2", "confidence = 0.8\n")
    expected = paired_test([log(v) for v in after], [log(v) for v in BASE], 0.8)[3:]
    found = _limit(tmp_path)
    assert (found["lower"], found["upper"]) == pytest.approx([exp(v) - 1 for v in expected])


def test_two_measured_cases_settle_nothing(tmp_path: Path) -> None:
    after = _rows("latencyMs", _times(90))
    for item in after[2:]:
        item["latencyMs"] = 0  # too coarse a clock to time the call
    assert _gate(tmp_path, _rows("latencyMs", BASE), after, "latency_increase = 0.2") == 0
    found = _limit(tmp_path)
    assert (found["status"], found["cases"], found["lower"]) == ("inconclusive", 2, None)


def test_runs_that_measured_different_cases_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before, after = _rows("latencyMs", BASE), _rows("latencyMs", BASE)
    for item in before[:50] + after[50:]:
        del item["latencyMs"]
    assert _gate(tmp_path, before, after, "latency_increase = 0.2") == 2
    assert "in both runs" in capsys.readouterr().err


def test_the_job_summary_shows_limits_without_cases_or_prompts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "step.md"))
    slow = _rows("latencyMs", _times(90))
    assert _gate(tmp_path, _rows("latencyMs", BASE), slow, "latency_increase = 0.2") == 1
    step = (tmp_path / "step.md").read_text("utf-8")
    assert "| Latency |" in step and "exceeded" in step and "case-" not in step
    for name in ("step.md", "out/report.md", "out/summary.json"):
        text = (tmp_path / name).read_text("utf-8")
        assert PRIVATE_PROMPT not in text and PRIVATE_RESPONSE not in text


@pytest.mark.parametrize("latency", [10**400, 1e300])
def test_absurd_latencies_do_not_crash(tmp_path: Path, latency: float) -> None:
    after = _rows("latencyMs", [latency] * 3)
    code = _gate(tmp_path, _rows("latencyMs", BASE[:3]), after, "latency_increase = 0.2")
    assert code in (1, 2)
