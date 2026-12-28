"""Drift across scheduled runs of a fixed suite (US-46, DR-0049)."""

import json
import math
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from evalid import cli
from evalid.domain.drift import DriftSeries, DriftSetup, RunPoint
from evalid.statistics.drift import (
    D2,
    StatisticalDriftAnalyzer,
    ewma_arl,
    ewma_path,
    hamed_rao,
    mann_kendall,
    rank_autocorrelations,
    sen_slope,
    shewhart_arl,
    trend_test,
    xmr_limits,
)
from oracles import (
    hamed_rao_z,
    kendall_s,
    pymannkendall_hamed_rao,
    rank_acf,
    theil_sen_slope,
)

ROOT = Path(__file__).resolve().parents[1]
START = datetime(2026, 11, 1, 6, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _no_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


# Control charts


def test_xmr_constants() -> None:
    assert pytest.approx(1.128) == D2
    assert pytest.approx(2.66, abs=0.001) == 3 / D2


def test_xmr_limits_come_from_the_moving_range() -> None:
    baseline = [0.80, 0.84, 0.79, 0.83, 0.81, 0.82, 0.78, 0.85]
    center, moving, sigma = xmr_limits(baseline)
    assert center == pytest.approx(sum(baseline) / 8)
    ranges = [abs(b - a) for a, b in zip(baseline, baseline[1:], strict=False)]
    assert moving == pytest.approx(sum(ranges) / 7)
    assert sigma == pytest.approx(moving / 1.128)


def test_the_shewhart_run_length() -> None:
    assert shewhart_arl() == pytest.approx(370.4, abs=0.05)


@pytest.mark.parametrize(
    ("smoothing", "width"),
    [(0.05, 2.615), (0.10, 2.814), (0.20, 2.962), (0.25, 2.998), (0.40, 3.054)],
)
def test_ewma_run_lengths_match_lucas_and_saccucci(smoothing: float, width: float) -> None:
    # Lucas and Saccucci (1990), as reprinted by Montgomery: each setting gives ARL0 = 500.
    assert ewma_arl(smoothing, width) == pytest.approx(500, rel=0.01)


def test_ewma_limits_widen_to_the_steady_state() -> None:
    path = ewma_path([0.0] * 60, 0.0, 1.0, 0.2, 3.0)
    first, last = path[0], path[-1]
    assert first[2] == pytest.approx(3 * 0.2)  # sqrt(l/(2-l) * (1-(1-l)^2)) = l at i = 1
    assert last[2] == pytest.approx(3 * (0.2 / 1.8) ** 0.5)
    z = ewma_path([1.0, 1.0], 0.0, 1.0, 0.2, 3.0)
    assert z[0][0] == pytest.approx(0.2)
    assert z[1][0] == pytest.approx(0.2 + 0.8 * 0.2)


# Trend test


def test_mann_kendall_s_matches_kendall_tau() -> None:
    rng = random.Random(1)
    values = [i * 0.01 + rng.gauss(0, 0.05) for i in range(40)]
    s, variance = mann_kendall(values)
    assert s == pytest.approx(kendall_s(values))
    assert variance == pytest.approx(40 * 39 * 85 / 18)


def test_tied_values_reduce_the_variance() -> None:
    _, variance = mann_kendall([1, 1, 2, 3, 3, 3, 4, 5])
    expected = (8 * 7 * 21 - (2 * 1 * 9 + 3 * 2 * 11)) / 18
    assert variance == pytest.approx(expected)


def test_sen_slope_matches_theil_sen() -> None:
    rng = random.Random(2)
    times = sorted(rng.uniform(0, 60) for _ in range(30))
    values = [0.002 * t + rng.gauss(0, 0.03) for t in times]
    assert sen_slope(times, values) == pytest.approx(theil_sen_slope(times, values))


def test_rank_autocorrelations_match_statsmodels() -> None:
    rng = random.Random(3)
    values = [rng.gauss(0, 1) for _ in range(25)] + [0.5, 0.5]
    assert rank_autocorrelations(values) == pytest.approx(rank_acf(values))


@pytest.mark.parametrize("seed", range(6))
def test_hamed_rao_matches_an_independent_transcription(seed: int) -> None:
    rng = random.Random(seed)
    level = 0.0
    values: list[float] = []
    for _ in range(36):  # an autocorrelated series, so lags are significant
        level = 0.7 * level + rng.gauss(0, 1)
        values.append(level + 0.03 * len(values))
    times = [START + timedelta(days=i) for i in range(36)]
    result = trend_test(times, values)
    z, p, factor = hamed_rao_z(values)
    factor_ours, _ = hamed_rao(values)
    assert factor_ours == pytest.approx(factor)
    if factor > 0:
        assert result.z == pytest.approx(z)
        assert result.p_value == pytest.approx(p)
    else:  # strong negative autocorrelation: no corrected variance, so no p-value
        assert result.p_value is None


def _reference_series(seed: int) -> list[float]:
    """Varied series: 10 to 60 runs, autocorrelation from -0.6 to 0.9, a trend or none, and
    values rounded to one decimal in some series so that ties occur."""
    rng = random.Random(seed)
    n = rng.randint(10, 60)
    phi, trend, places = rng.uniform(-0.6, 0.9), rng.uniform(-0.05, 0.05), rng.choice([1, 6])
    level, values = 0.0, list[float]()
    for i in range(n):
        level = phi * level + rng.gauss(0, 1)
        values.append(round(trend * i + level, places))
    return values


@pytest.mark.parametrize("seed", range(60))
def test_the_trend_test_matches_pymannkendall(seed: int) -> None:
    """Pinned to pyMannKendall 1.4.3 (Hussain and Mahmud 2019), an implementation separate
    from Evalid's and from the transcription above (DR-0049 amendment)."""
    values = _reference_series(seed)
    s, variance, corrected, p, slope = pymannkendall_hamed_rao(values)
    times = [START + timedelta(days=i) for i in range(len(values))]
    result = trend_test(times, values)
    assert result.statistic == s
    assert result.variance == pytest.approx(variance, rel=1e-12)
    assert result.variance * result.correction_factor == pytest.approx(corrected, rel=1e-9)
    if math.isnan(p):
        assert result.p_value is None
    else:
        assert result.p_value == pytest.approx(p, abs=1e-12)
    assert result.sen_slope_per_day == pytest.approx(slope, rel=1e-12)


def test_the_reference_series_include_ties_and_undefined_corrections() -> None:
    series = [_reference_series(seed) for seed in range(60)]
    assert any(len(set(v)) < len(v) for v in series)
    assert any(math.isnan(pymannkendall_hamed_rao(v)[3]) for v in series)


def test_sen_slope_is_per_day_from_the_actual_times() -> None:
    times = [START + timedelta(hours=12 * i) for i in range(20)]
    values = [0.01 * i for i in range(20)]  # 0.01 per run, two runs a day
    assert trend_test(times, values).sen_slope_per_day == pytest.approx(0.02)


# The analyzer


def _series(values: list[float], days: float = 1.0) -> DriftSeries:
    points = tuple(
        RunPoint(START + timedelta(days=days * i), value) for i, value in enumerate(values)
    )
    return DriftSeries("test", "pass rate", points)


def _noise(n: int, seed: int = 0) -> list[float]:
    rng = random.Random(seed)
    return [0.8 + rng.gauss(0, 0.01) for _ in range(n)]


def test_a_sudden_shift_is_named_by_the_xmr_chart() -> None:
    values = _noise(30) + [0.70]
    result = StatisticalDriftAnalyzer().analyze(_series(values), DriftSetup(baseline_runs=25))
    last = result.runs[-1]
    assert last.xmr_beyond == "below"
    assert not any(run.xmr_beyond for run in result.runs[25:-1])


def test_a_small_sustained_shift_is_caught_by_the_ewma_first() -> None:
    values = _noise(25, seed=4) + [v - 0.012 for v in _noise(20, seed=5)]
    result = StatisticalDriftAnalyzer().analyze(_series(values), DriftSetup(baseline_runs=25))
    after = result.runs[25:]
    ewma_first = next(i for i, run in enumerate(after) if run.ewma_beyond == "below")
    xmr_first = next((i for i, run in enumerate(after) if run.xmr_beyond), len(after))
    assert ewma_first < xmr_first


def test_no_change_raises_no_signal() -> None:
    result = StatisticalDriftAnalyzer().analyze(_series(_noise(40, 9)), DriftSetup(25))
    assert not any(run.xmr_beyond or run.ewma_beyond for run in result.runs[25:])


def test_baseline_runs_beyond_their_own_limits_are_warned_about() -> None:
    values = _noise(10, 2) + [0.5] + _noise(14, 3) + _noise(5, 6)
    result = StatisticalDriftAnalyzer().analyze(_series(values), DriftSetup(25))
    assert any("baseline was not stable" in warning for warning in result.warnings)


@pytest.mark.parametrize(
    ("values", "baseline", "message"),
    [
        ([0.8] * 20, 5, "at least 8"),
        ([0.8, 0.81] * 5, 10, "none comes after"),
        ([0.8] * 12 + [0.7], 10, "all have the same value"),
    ],
)
def test_refusals(values: list[float], baseline: int, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        StatisticalDriftAnalyzer().analyze(_series(values), DriftSetup(baseline))


# Command line


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any], str]:
    try:
        code = cli.main([*argv, "--json", "-"])
    except SystemExit as exit_:
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, json.loads(out) if out.strip() else {}, err


def _csv(path: Path, rows: list[tuple[str, str]]) -> Path:
    lines = ["run_at,value", *(f"{at},{value}" for at, value in rows)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_drift_from_a_csv(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    values = _noise(24, 1) + [0.70, 0.79]
    rows = [((START + timedelta(days=i)).isoformat(), f"{v:.4f}") for i, v in enumerate(values)]
    rows.reverse()  # out of order on purpose: runs are sorted by time
    path = _csv(tmp_path / "series.csv", rows)
    report = tmp_path / "d.md"
    argv = ["drift", "--data", str(path), "--baseline-runs", "20", "--metric", "pass rate"]
    code, data, err = _run([*argv, "--output", str(report)], capsys)
    assert code == 0, err
    assert data["verdict"] is None
    flagged = [run for run in data["result"]["runs"] if run["xmr_beyond"]]
    assert [run["run_at"][:10] for run in flagged] == ["2026-11-25"]
    text = report.read_text(encoding="utf-8")
    assert "2026-11-25" in text
    assert "370" in text and "confirmed" in text  # "not a confirmed change"


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (("2026-11-30T06:00:00", "0.8"), "time zone"),
        (("2026-11-01T06:00:00Z", "0.8"), "more than once"),
        (("yesterday", "0.8"), "ISO 8601"),
        (("2026-11-30T06:00:00Z", "high"), "finite number"),
        (("2026-11-30T06:00:00Z", "nan"), "finite number"),
    ],
)
def test_bad_rows_are_refused_with_their_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], row: tuple[str, str], message: str
) -> None:
    rows = [((START + timedelta(days=i)).isoformat(), f"{v:.4f}") for i, v in enumerate(_noise(12))]
    path = _csv(tmp_path / "s.csv", [*rows, row])
    argv = ["drift", "--data", str(path), "--baseline-runs", "8"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "d.md")], capsys)
    assert code == 2
    assert message in data["error"]["message"]
    if message != "more than once":
        assert "line 14" in data["error"]["message"]


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--ewma-lambda", "0"], "--ewma-lambda"),
        (["--ewma-lambda", "1.5"], "--ewma-lambda"),
        (["--ewma-width", "0"], "--ewma-width"),
    ],
)
def test_chart_settings_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra: list[str], message: str
) -> None:
    rows = [((START + timedelta(days=i)).isoformat(), f"{v:.4f}") for i, v in enumerate(_noise(12))]
    path = _csv(tmp_path / "s.csv", rows)
    argv = ["drift", "--data", str(path), "--baseline-runs", "8", *extra]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "d.md")], capsys)
    assert code == 2
    assert message in data["error"]["message"]


# Review fixes


def _report(values: list[float], baseline: int, **setup: float) -> tuple[str, str]:
    from evalid.adapters.markdown_drift_report import MarkdownDriftReportWriter, reading

    result = StatisticalDriftAnalyzer().analyze(
        _series(values),
        DriftSetup(baseline, **setup),  # type: ignore[arg-type]
    )
    plain = reading(result)
    return " ".join((plain.headline, plain.means, plain.does_not_mean)), (
        MarkdownDriftReportWriter().render(result)
    )


def test_an_untestable_trend_is_not_called_not_detected() -> None:
    rng = random.Random(5)  # this autocorrelated series gives a negative factor
    level = 0.0
    values: list[float] = []
    for _ in range(36):
        level = 0.7 * level + rng.gauss(0, 1)
        values.append(level + 0.03 * len(values))
    result = StatisticalDriftAnalyzer().analyze(_series(values), DriftSetup(20))
    assert result.trend.p_value is None
    _, report = _report(values, 20)
    assert "not detected" not in report
    assert "could not be run" in report


def test_the_reading_names_the_first_signal_and_the_chart() -> None:
    values = _noise(30, 4) + [v - 0.03 for v in _noise(12, 8)]
    text, _ = _report(values, 30)
    first = (START + timedelta(days=30)).date().isoformat()
    assert "First signal" in text and first in text
    assert "if the limits were exact" in text


def test_a_step_with_an_inflated_factor_gets_a_note_and_the_uncorrected_p() -> None:
    # The example: a step of about two sigma, which the detrended series reads as correlation.
    lines = (ROOT / "examples" / "drift" / "nightly.csv").read_text(encoding="utf-8").split()
    values = [float(line.split(",")[1]) for line in lines[1:]]
    result = StatisticalDriftAnalyzer().analyze(_series(values), DriftSetup(30))
    assert result.trend.correction_factor > 1.5
    assert result.trend.uncorrected_p_value is not None
    assert result.trend.uncorrected_p_value < result.trend.p_value  # type: ignore[operator]
    assert any("step" in note and "power" in note for note in result.notes)


def test_the_reading_says_when_no_trend_was_found() -> None:
    text, _ = _report(_noise(40, 9), 25)
    assert "No run after the baseline" in text
    assert "trend" in text.lower()


def test_few_baseline_runs_and_few_runs_are_warned_about() -> None:
    result = StatisticalDriftAnalyzer().analyze(_series(_noise(9, 2)), DriftSetup(8))
    assert any("Only 8 baseline runs" in w for w in result.warnings)
    assert any("Only 9 runs" in w for w in result.warnings)


def test_the_arl_assumptions_and_steady_state_label_are_stated() -> None:
    _, report = _report(_noise(30, 1), 25)
    assert "steady-state" in report
    assert "normal, independent" in report


def test_huge_run_lengths_are_capped_in_the_report() -> None:
    _, report = _report(_noise(30, 1), 25, ewma_lambda=0.05, ewma_width=5.0)
    assert "more than 1,000,000 runs" in report


def test_non_finite_limits_are_refused() -> None:
    values = [1e308 if i % 2 else -1e308 for i in range(12)]
    with pytest.raises(ValueError, match="too large"):
        StatisticalDriftAnalyzer().analyze(_series(values), DriftSetup(8))


def test_csv_quirks(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rows = [f"{(START + timedelta(days=i)).isoformat()},{v:.4f}" for i, v in enumerate(_noise(12))]
    path = tmp_path / "s.csv"
    path.write_text(
        "\ufeffvalue,run_at\r\n"
        + "\r\n".join(",".join(reversed(r.split(","))) for r in rows)
        + "\r\n",
        encoding="utf-8",
        newline="",
    )
    argv = ["drift", "--data", str(path), "--baseline-runs", "8"]
    code, _, err = _run([*argv, "--output", str(tmp_path / "d.md")], capsys)
    assert code == 0, err
    same = "2026-11-01T06:00:00Z,0.8\n2026-11-01T07:00:00+01:00,0.81\n"
    path.write_text("run_at,value\n" + same, encoding="utf-8")
    code, data, _ = _run([*argv, "--output", str(tmp_path / "d.md")], capsys)
    assert code == 2 and "more than once" in data["error"]["message"]
    path.write_text("run_at,value\n2026-11-01T06:00:00Z,1_0\n", encoding="utf-8")
    code, data, _ = _run([*argv, "--output", str(tmp_path / "d.md")], capsys)
    assert code == 2 and "finite number" in data["error"]["message"]


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--confidence", "1.5"], "--confidence"),
        (["--confidence", "nan"], "--confidence"),
        (["--ewma-lambda", "0.001"], "--ewma-lambda"),
        (["--ewma-width", "7"], "--ewma-width"),
        (["--ewma-width", "inf"], "--ewma-width"),
        (["--baseline-runs", "-3"], "at least 8"),
    ],
)
def test_more_settings_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra: list[str], message: str
) -> None:
    test_chart_settings_are_checked(tmp_path, capsys, extra, message)


def test_the_cli_summary_names_signals(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    values = _noise(24, 1) + [0.70]
    rows = [((START + timedelta(days=i)).isoformat(), f"{v:.4f}") for i, v in enumerate(values)]
    path = _csv(tmp_path / "s.csv", rows)
    code = cli.main(
        ["drift", "--data", str(path), "--baseline-runs", "20", "--output", str(tmp_path / "d.md")]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "2026-11-25" in out and "XmR" in out and "Trend:" in out
