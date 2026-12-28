"""The paired t interval for repeated runs, through the analyzer and the CLI (DR-0054)."""

import random
from pathlib import Path

import pytest

from evalid.domain.evaluation import CaseResult, EvaluationRun
from evalid.statistics.analyzer import StatisticalComparisonAnalyzer


def _run(label: str, rates: list[int], runs: int) -> EvaluationRun:
    cases = tuple(
        CaseResult(f"case-{i:03d}", "pass" if k < passed else "fail", None)
        for i, passed in enumerate(rates)
        for k in range(runs)
    )
    return EvaluationRun(label, None, cases)


def test_the_t_interval_keeps_its_lower_tail_where_the_bootstrap_did_not() -> None:
    """20 cases run four times, 80% of them nearly always passing, candidate equal to the
    baseline, at 98.75% (m = 4). A false improvement claim needs the lower limit above zero;
    its nominal rate is 0.625%. The percentile bootstrap gave about 1.3% to 1.6% here (1,000
    resamples through the analyzer; a separate simulation); the t interval about 0.4%
    (DR-0053 amendment, DR-0054). The bound of 1.1% fails the bootstrap."""
    draw = random.Random(17)
    analyzer = StatisticalComparisonAnalyzer()
    trials, false_claims = 3000, 0
    for _ in range(trials):
        truth = [0.97 if draw.random() < 0.8 else draw.betavariate(1, 3) for _ in range(20)]

        def passes(truth: list[float] = truth) -> list[int]:
            return [sum(draw.random() < p for _ in range(4)) for p in truth]

        result = analyzer.compare(
            _run("a", passes(), 4), _run("b", passes(), 4), 0.9875, 2000, 0, None, True
        )
        false_claims += result.decision.verdict == "improved"
    assert false_claims / trials <= 0.011


def test_equal_changes_in_thirds_are_insufficient_evidence() -> None:
    """Pass rates in thirds differ in the last bit (1/3 to 2/3 against 2/3 to 1), so the
    equal-change check allows for rounding rather than comparing the limits exactly."""
    baseline = _run("a", [1, 2] * 10, 3)
    candidate = _run("b", [2, 3] * 10, 3)
    result = StatisticalComparisonAnalyzer().compare(baseline, candidate, 0.95, 200, 0, None, True)
    assert result.decision.verdict == "inconclusive"
    assert "same amount" in result.decision.explanation


def test_the_interval_stays_within_possible_differences() -> None:
    """A pass-rate difference lies in [-1, 1]; the t interval is clipped to it, as the
    Newcombe interval is."""
    baseline = _run("a", [0] * 19 + [4], 4)
    candidate = _run("b", [4] * 19 + [0], 4)
    result = StatisticalComparisonAnalyzer().compare(
        baseline, candidate, 0.995833, 200, 0, None, True
    )
    interval = result.pass_rate_difference_interval
    assert -1.0 <= interval.lower <= interval.upper <= 1.0
    assert interval.upper == pytest.approx(1.0)


def test_compare_with_repeated_runs_reports_the_t_interval(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`compare --repeated` uses the paired t interval, like `gate` and holdout readings."""
    import json

    from evalid import cli

    for name, passed in (("a.jsonl", 2), ("b.jsonl", 3)):
        rows = [
            {
                "case_id": f"case-{i:02d}",
                "outcome": "pass" if k < (passed if i % 4 else 1) else "fail",
            }
            for i in range(24)
            for k in range(4)
        ]
        (tmp_path / name).write_text(
            "\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8"
        )
    baseline, candidate = str(tmp_path / "a.jsonl"), str(tmp_path / "b.jsonl")
    code = cli.main(
        ["compare", "--baseline", baseline, "--candidate", candidate, "--repeated",
         "--output", str(tmp_path / "c.md"), "--json", "-"]
    )  # fmt: skip
    assert code == 0
    result = json.loads(capsys.readouterr().out)["result"]
    assert "paired t interval" in result["pass_rate_difference_interval"]["method"]
    report = (tmp_path / "c.md").read_text(encoding="utf-8")
    assert "paired t interval" in report
    assert "resampled together" not in report
