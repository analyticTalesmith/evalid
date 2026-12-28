"""US-35 two-group mean comparison (DR-0029): NIST's printed AUTO83B example, effectsize's
printed sleep-data effect sizes, SciPy, and simulation."""

import json
import random
import time
from collections.abc import Sequence
from math import sqrt
from pathlib import Path

import pytest

from evalid.adapters.markdown_means_report import MarkdownMeanReportWriter
from evalid.adapters.measurements_csv import CsvMeasurementsReader
from evalid.adapters.promptfoo_json import PromptfooMetricReader
from evalid.cli import main
from evalid.domain.means import MeanSetup, Measurement, MeasurementData
from evalid.statistics.distributions import noncentral_t_cdf
from evalid.statistics.means import analyze_means, noncentrality_interval
from oracles import noncentral_t_cdf as scipy_nct_cdf
from oracles import noncentrality_interval as scipy_noncentrality_interval
from oracles import t_test

# Student (1908) table of Cushny & Peebles (1905), R's `sleep`: extra hours of sleep for the
# same ten patients under drug 1 and drug 2.
SLEEP_1 = [0.7, -1.6, -0.2, -1.2, -0.1, 3.4, 3.7, 0.8, 0.0, 2.0]
SLEEP_2 = [1.9, 0.8, 1.1, 0.1, -0.1, 4.4, 5.5, 1.6, 4.6, 3.4]

# NIST/SEMATECH e-Handbook 1.3.5.3, AUTO83B.DAT: miles per gallon, US and Japanese cars.
US_MPG = [
    18, 15, 18, 16, 17, 15, 14, 14, 14, 15, 15, 14, 15, 14, 22, 18, 21, 21, 10, 10, 11, 9,
    28, 25, 19, 16, 17, 19, 18, 14, 14, 14, 14, 12, 13, 13, 18, 22, 19, 18, 23, 26, 25, 20,
    21, 13, 14, 15, 14, 17, 11, 13, 12, 13, 15, 13, 13, 14, 22, 28, 13, 14, 13, 14, 15, 12,
    13, 13, 14, 13, 12, 13, 18, 16, 18, 18, 23, 11, 12, 13, 12, 18, 21, 19, 21, 15, 16, 15,
    11, 20, 21, 19, 15, 26, 25, 16, 16, 18, 16, 13, 14, 14, 14, 28, 19, 18, 15, 15, 16, 15,
    16, 14, 17, 16, 15, 18, 21, 20, 13, 23, 20, 23, 18, 19, 25, 26, 18, 16, 16, 15, 22, 22,
    24, 23, 29, 25, 20, 18, 19, 18, 27, 13, 17, 13, 13, 13, 30, 26, 18, 17, 16, 15, 18, 21,
    19, 19, 16, 16, 16, 16, 25, 26, 31, 34, 36, 20, 19, 20, 19, 21, 20, 25, 21, 19, 21, 21,
    19, 18, 19, 18, 18, 18, 30, 31, 23, 24, 22, 20, 22, 20, 21, 17, 18, 17, 18, 17, 16, 19,
    19, 36, 27, 23, 24, 34, 35, 28, 29, 27, 34, 32, 28, 26, 24, 19, 28, 24, 27, 27, 26, 24,
    30, 39, 35, 34, 30, 22, 27, 20, 18, 28, 27, 34, 31, 29, 27, 24, 23, 38, 36, 25, 38, 26,
    22, 36, 27, 27, 32, 28, 31,
]  # fmt: skip
JAPAN_MPG = [
    24, 27, 27, 25, 31, 35, 24, 19, 28, 23, 27, 20, 22, 18, 20, 31, 32, 31, 32, 24, 26, 29,
    24, 24, 33, 33, 32, 28, 19, 32, 34, 26, 30, 22, 22, 33, 39, 36, 28, 27, 21, 24, 30, 34,
    32, 38, 37, 30, 31, 37, 32, 47, 41, 45, 34, 33, 24, 32, 39, 35, 32, 37, 38, 34, 34, 32,
    33, 32, 25, 24, 37, 31, 36, 36, 34, 38, 32, 38, 32,
]  # fmt: skip

# R's mtcars (Henderson & Velleman 1981): mpg by transmission. effectsize prints group means
# 24.4 (manual) and 17.1 (automatic) for these.
MANUAL_MPG = [21.0, 21.0, 22.8, 32.4, 30.4, 33.9, 27.3, 26.0, 30.4, 15.8, 19.7, 15.0, 21.4]
AUTOMATIC_MPG = [
    21.4, 18.7, 18.1, 14.3, 24.4, 22.8, 19.2, 17.8, 16.4, 17.3, 15.2, 10.4, 10.4, 14.7, 21.5,
    15.5, 15.2, 13.3, 19.2,
]  # fmt: skip


def _paired(
    first: Sequence[float], second: Sequence[float], names: tuple[str, str]
) -> MeasurementData:
    rows = [Measurement(f"u{i}", names[0], v) for i, v in enumerate(first)]
    rows += [Measurement(f"u{i}", names[1], v) for i, v in enumerate(second)]
    return MeasurementData("data", "value", tuple(rows))


def _independent(
    first: Sequence[float], second: Sequence[float], names: tuple[str, str]
) -> MeasurementData:
    rows = [Measurement(f"a{i}", names[0], v) for i, v in enumerate(first)]
    rows += [Measurement(f"b{i}", names[1], v) for i, v in enumerate(second)]
    return MeasurementData("data", "value", tuple(rows))


def test_paired_t_and_hedges_g_match_effectsize_on_the_sleep_data() -> None:
    # effectsize prints drug 1 - drug 2, so drug 2 is the first group here.
    data = _paired(SLEEP_2, SLEEP_1, ("drug 2", "drug 1"))
    result = analyze_means(data, MeanSetup(("drug 2", "drug 1"), "paired"))
    assert result.method == "paired t-test"
    assert result.units == 10 and result.df == 9
    assert result.difference == pytest.approx(-1.58)
    assert (round(result.lower, 2), round(result.upper, 2)) == (-2.46, -0.70)
    assert round(result.p_value, 3) == 0.003
    assert round(result.cohens_d, 2) == -1.28
    assert (round(result.hedges_g, 2), round(result.g_lower, 2), round(result.g_upper, 2)) == (
        -1.17,
        -1.94,
        -0.38,
    )
    j = result.hedges_g / result.cohens_d
    assert (round(result.g_lower / j, 2), round(result.g_upper / j, 2)) == (-2.12, -0.41)
    oracle = t_test(SLEEP_2, SLEEP_1, paired=True)
    assert result.statistic == pytest.approx(oracle["t"], rel=1e-12)
    assert result.p_value == pytest.approx(oracle["p"], rel=1e-9)
    assert result.lower == pytest.approx(oracle["lower"], rel=1e-9)
    assert result.upper == pytest.approx(oracle["upper"], rel=1e-9)
    assert [g.mean for g in result.groups] == pytest.approx([2.33, 0.75])


def test_welch_matches_nists_auto83b_summary_and_scipy() -> None:
    assert sum(US_MPG) == 5016 and sum(JAPAN_MPG) == 2408
    data = _independent(US_MPG, JAPAN_MPG, ("US", "Japan"))
    result = analyze_means(data, MeanSetup(("US", "Japan"), "independent"))
    us, japan = result.groups
    assert (us.n, japan.n) == (249, 79)
    assert us.mean == pytest.approx(20.14458, abs=5e-6)
    assert japan.mean == pytest.approx(30.48101, abs=5e-6)
    assert us.sd == pytest.approx(6.41470, abs=5e-6)
    assert japan.sd == pytest.approx(6.10771, abs=5e-6)
    assert result.standardiser == pytest.approx(6.34260, abs=5e-6)
    pooled_t = result.cohens_d / sqrt(1 / 249 + 1 / 79)
    assert pooled_t == pytest.approx(12.62059, abs=5e-6)  # NIST prints US - Japan: -12.62059
    oracle = t_test(US_MPG, JAPAN_MPG, paired=False)
    assert result.method == "Welch's t-test"
    assert result.statistic == pytest.approx(oracle["t"], rel=1e-12)
    assert result.df == pytest.approx(oracle["df"], rel=1e-12)
    assert result.p_value == pytest.approx(oracle["p"], rel=1e-6)
    assert result.lower == pytest.approx(oracle["lower"], rel=1e-9)
    assert result.upper == pytest.approx(oracle["upper"], rel=1e-9)


@pytest.mark.parametrize(
    ("t", "df", "ncp"),
    [
        (0.0, 5, 0.0),
        (1.5, 3, 0.5),
        (-2.0, 9, -1.2),
        (2.0, 9, -1.0),
        (-0.4, 17.7, 2.5),
        (12.6, 326, 12.0),
        (45.0, 600, 40.0),
        (-60.0, 1000, -58.0),
        (3.0, 1.5, 6.0),
        (0.001, 40, 0.0),
    ],
)
def test_noncentral_t_cdf_matches_scipy(t: float, df: float, ncp: float) -> None:
    assert noncentral_t_cdf(t, df, ncp) == pytest.approx(scipy_nct_cdf(t, df, ncp), abs=1e-11)


@pytest.mark.parametrize(("t", "df"), [(-4.0621, 9), (12.62059, 326), (0.3, 20), (-30.0, 500)])
def test_noncentrality_interval_matches_scipy_inversion(t: float, df: float) -> None:
    mine = noncentrality_interval(t, df, 0.95)
    assert mine == pytest.approx(scipy_noncentrality_interval(t, df, 0.95), abs=1e-8)


def test_pooled_hedges_g_matches_effectsize_on_mtcars() -> None:
    # effectsize prints cohens_d(mpg ~ am) as automatic - manual: manual is the first group.
    result = analyze_means(
        _independent(MANUAL_MPG, AUTOMATIC_MPG, ("manual", "automatic")),
        MeanSetup(("manual", "automatic"), "independent"),
    )
    assert [round(g.mean, 1) for g in result.groups] == [24.4, 17.1]
    assert round(result.df) == 18
    assert (round(result.lower, 2), round(result.upper, 2)) == (-11.28, -3.21)
    assert round(result.cohens_d, 2) == -1.48
    assert (round(result.hedges_g, 2), round(result.g_lower, 2), round(result.g_upper, 2)) == (
        -1.44,
        -2.21,
        -0.65,
    )
    j = result.hedges_g / result.cohens_d
    assert (round(result.g_lower / j, 2), round(result.g_upper / j, 2)) == (-2.27, -0.67)


def test_large_noncentrality_is_fast_and_close() -> None:
    started = time.perf_counter()
    low, high = noncentrality_interval(3000.0, 400, 0.95)
    assert time.perf_counter() - started < 2
    oracle = scipy_noncentrality_interval(3000.0, 400, 0.95)
    assert (low, high) == pytest.approx(oracle, rel=0.02)


def test_promptfoo_export_without_the_metric_says_so(tmp_path: Path) -> None:
    baseline = _export(tmp_path / "b.json", [_row("c1", 0.4, 100, cost=None)])
    candidate = _export(tmp_path / "c.json", [_row("c1", 0.5, 100)])
    with pytest.raises(ValueError, match="No row in the baseline export .* has a usable cost"):
        PromptfooMetricReader().read(baseline, candidate, "cost")


def test_independent_effect_interval_matches_the_oracle() -> None:
    rng = random.Random(3)
    first = [rng.gauss(10, 2) for _ in range(15)]
    second = [rng.gauss(11.5, 3) for _ in range(22)]
    result = analyze_means(
        _independent(first, second, ("a", "b")), MeanSetup(("a", "b"), "independent")
    )
    scale = sqrt(1 / 15 + 1 / 22)
    low, high = scipy_noncentrality_interval(result.cohens_d / scale, 35, 0.95)
    j = result.hedges_g / result.cohens_d
    assert result.g_lower == pytest.approx(low * scale * j, abs=1e-8)
    assert result.g_upper == pytest.approx(high * scale * j, abs=1e-8)


def _row(case: str, score: float | None, latency: float, *, error: bool = False,
         cached: bool = False, cost: float | None = 0.01) -> dict[str, object]:  # fmt: skip
    row: dict[str, object] = {
        "testCase": {"metadata": {"case_id": case}},
        "success": not error and (score or 0) >= 0.5,
        "score": score,
        "latencyMs": latency,
        "promptIdx": 0,
        "provider": {"id": "local:model"},
        "response": {"cached": cached},
    }
    if cost is not None:
        row["cost"] = cost
    if error:
        row["failureReason"] = 2
        row["error"] = "timeout"
    return row


def _export(path: Path, rows: list[dict[str, object]]) -> Path:
    path.write_text(json.dumps({"results": {"version": 3, "results": rows}}), encoding="utf-8")
    return path


def test_promptfoo_exports_are_paired_by_case_with_exclusions_counted(tmp_path: Path) -> None:
    baseline = _export(
        tmp_path / "base.json",
        [
            _row("c1", 0.4, 900),
            _row("c2", 0.5, 800),
            _row("c3", 0.6, 1000),
            _row("c4", 0.7, 700, error=True),
            _row("c5", 0.2, 650),
            _row("c6", 0.9, 1200),
            _row("c6", 0.7, 1100),
            _row("only-base", 0.5, 500),
        ],
    )
    candidate = _export(
        tmp_path / "cand.json",
        [
            _row("c1", 0.6, 950),
            _row("c2", 0.9, 0, cached=True),
            _row("c3", 0.7, 1050),
            _row("c4", 0.9, 750),
            _row("c5", None, 600),
            _row("c6", 1.0, 1300),
            _row("only-cand", 0.5, 500),
        ],
    )
    data = PromptfooMetricReader().read(baseline, candidate, "score")
    assert data.metric == "score"
    result = analyze_means(
        data, MeanSetup(("baseline", "candidate"), "paired", average_repeats=True)
    )
    # Pairs: c1, c2, c3, c6 (c4 errored in the baseline, c5 has no candidate score).
    first, second = [0.4, 0.5, 0.6, 0.8], [0.6, 0.9, 0.7, 1.0]
    assert result.units == 4 and result.repeats_averaged == 1
    oracle = t_test(first, second, paired=True)
    assert result.statistic == pytest.approx(oracle["t"], rel=1e-9)
    left_out = dict(result.left_out)
    assert left_out["error rows"] == 1
    assert left_out["rows without a score"] == 1
    assert left_out["values left without a pair"] == 4  # c4, c5, only-base, only-cand
    latency = PromptfooMetricReader().read(baseline, candidate, "latency")
    assert dict(latency.left_out)["cached responses"] == 1
    assert latency.metric == "latency (ms)"


def test_promptfoo_repeats_must_share_prompt_and_provider(tmp_path: Path) -> None:
    other = _row("c1", 0.3, 100)
    other["provider"] = {"id": "local:other"}
    baseline = _export(tmp_path / "b.json", [_row("c1", 0.4, 100), other])
    candidate = _export(tmp_path / "c.json", [_row("c1", 0.5, 100)])
    with pytest.raises(ValueError, match="not repeats of one test"):
        PromptfooMetricReader().read(baseline, candidate, "score")


def test_repeats_are_refused_unless_averaging_is_declared() -> None:
    rows = (
        Measurement("u1", "a", 1.0),
        Measurement("u1", "a", 2.0),
        Measurement("u1", "b", 3.0),
        Measurement("u2", "a", 1.0),
        Measurement("u2", "b", 2.5),
        Measurement("u3", "a", 0.5),
        Measurement("u3", "b", 2.2),
    )
    data = MeasurementData("x", "value", rows)
    with pytest.raises(ValueError, match="'u1' is measured more than once in group 'a'"):
        analyze_means(data, MeanSetup(("a", "b"), "paired"))
    averaged = analyze_means(data, MeanSetup(("a", "b"), "paired", average_repeats=True))
    assert averaged.groups[0].mean == pytest.approx((1.5 + 1.0 + 0.5) / 3)


def test_csv_paired_design_leaves_out_unmatched_units(tmp_path: Path) -> None:
    source = tmp_path / "ratings.csv"
    source.write_text(
        "﻿unit_id,group,value\r\nu1,old,3\r\nu1,new,4\r\nu2,old,2\r\nu2,new,4\r\n"
        "u3,old,3\r\nu3,new,5\r\nu4,old,1\r\nu5,new,2\r\nu6,other,9\r\n",
        encoding="utf-8",
    )
    data = CsvMeasurementsReader().read(source, "rating")
    result = analyze_means(data, MeanSetup(("old", "new"), "paired"))
    assert result.units == 3 and result.difference == pytest.approx(5 / 3)
    left_out = dict(result.left_out)
    assert left_out["values left without a pair"] == 2
    assert left_out["rows in other groups"] == 1


def test_independent_design_refuses_repeated_units() -> None:
    rows = (
        Measurement("u1", "a", 1.0),
        Measurement("u2", "a", 2.0),
        Measurement("u1", "b", 3.0),
        Measurement("u3", "b", 4.0),
    )
    with pytest.raises(ValueError, match="'u1' appears more than once"):
        analyze_means(MeasurementData("x", "v", rows), MeanSetup(("a", "b"), "independent"))


def test_clusters_with_several_units_are_refused() -> None:
    rows = (
        Measurement("u1", "a", 1.0, "s1"),
        Measurement("u2", "a", 2.0, "s1"),
        Measurement("u3", "b", 3.0, "s2"),
        Measurement("u4", "b", 4.0, "s3"),
    )
    with pytest.raises(ValueError, match="Cluster 's1' holds 2.*use the cluster as the unit"):
        analyze_means(MeasurementData("x", "v", rows), MeanSetup(("a", "b"), "independent"))


def test_blank_cluster_cells_are_refused(tmp_path: Path) -> None:
    source = tmp_path / "v.csv"
    source.write_text("unit_id,group,value,cluster\nu1,a,1,s1\nu2,b,2,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="cluster is blank"):
        CsvMeasurementsReader().read(source, "value")


def test_non_numeric_values_are_refused(tmp_path: Path) -> None:
    source = tmp_path / "v.csv"
    source.write_text("unit_id,group,value\nu1,a,fast\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 2: value 'fast' is not a finite number"):
        CsvMeasurementsReader().read(source, "value")


@pytest.mark.parametrize(
    ("first", "second", "design", "message"),
    [
        ([1.0], [2.0], "paired", "at least 3 pairs"),
        ([1.0, 2.0], [2.0, 3.5], "paired", "at least 3 pairs"),
        ([0.1, 0.2, 0.3, 0.7], [0.2, 0.3, 0.4, 0.8], "paired", "Every difference is 0.1:"),
        ([0.1, 0.1, 0.1], [0.3, 0.3, 0.30000000000000004], "independent", "no variation"),
        ([1.0], [2.0, 3.0], "independent", "at least 2 units in each group"),
        ([1.0, 2.0, 3.0], [2.0, 3.0, 4.0], "paired", "Every difference is 1:"),
        ([5.0, 5.0], [7.0, 7.0], "independent", "no variation"),
    ],
)
def test_undefined_tests_are_refused(
    first: list[float], second: list[float], design: str, message: str
) -> None:
    build = _paired if design == "paired" else _independent
    setup = MeanSetup(("a", "b"), "paired" if design == "paired" else "independent")
    with pytest.raises(ValueError, match=message):
        analyze_means(build(first, second, ("a", "b")), setup)


def test_absent_group_is_refused() -> None:
    with pytest.raises(ValueError, match="Group 'c' has no units"):
        analyze_means(
            _independent([1, 2], [3, 4], ("a", "b")), MeanSetup(("a", "c"), "independent")
        )


def test_warnings_name_each_metrics_risk() -> None:
    rng = random.Random(5)
    skewed = analyze_means(
        _paired(
            [rng.lognormvariate(6, 1) for _ in range(30)],
            [rng.lognormvariate(6.2, 1) for _ in range(30)],
            ("a", "b"),
        ),
        MeanSetup(("a", "b"), "paired"),
    )
    assert any("differences are skewed" in w or "compare the medians" in w for w in skewed.warnings)
    binary = analyze_means(
        _independent([0, 1, 1, 0, 1] * 3, [1, 1, 1, 0, 1] * 3, ("a", "b")),
        MeanSetup(("a", "b"), "independent"),
    )
    assert any("pass/fail" in w for w in binary.warnings)
    assert not any("rating scale" in w for w in binary.warnings)
    ratings = analyze_means(
        _independent([3, 4, 2, 5, 3, 4] * 2, [4, 5, 3, 5, 4, 4] * 2, ("a", "b")),
        MeanSetup(("a", "b"), "independent"),
    )
    assert any("rating scale of 4 levels" in w for w in ratings.warnings)
    few = analyze_means(
        _paired([1.0, 2.2, 3.1], [2.0, 2.5, 4.4], ("a", "b")), MeanSetup(("a", "b"), "paired")
    )
    assert any("Only 3 pairs" in w for w in few.warnings)
    spread = analyze_means(
        _independent(
            [rng.gauss(0, 1) for _ in range(30)], [rng.gauss(0, 5) for _ in range(30)], ("a", "b")
        ),
        MeanSetup(("a", "b"), "independent"),
    )
    assert any("pooled SD" in w for w in spread.warnings)


@pytest.mark.parametrize("design", ["paired", "independent"])
def test_size_under_the_null_is_nominal(design: str) -> None:
    rng = random.Random(11)
    rejections = 0
    for _ in range(800):
        first = [rng.gauss(0, 1) for _ in range(12)]
        second = [
            rng.gauss(0, 2 if design == "independent" else 1)
            for _ in range(18 if design == "independent" else 12)
        ]
        build = _paired if design == "paired" else _independent
        setup = MeanSetup(("a", "b"), "paired" if design == "paired" else "independent")
        rejections += analyze_means(build(first, second, ("a", "b")), setup).p_value < 0.05
    assert 0.03 <= rejections / 800 <= 0.07


def test_report_states_design_assumptions_and_detection(tmp_path: Path) -> None:
    data = _paired(SLEEP_2, SLEEP_1, ("drug <2>", "drug | 1"))
    result = analyze_means(data, MeanSetup(("drug <2>", "drug | 1"), "paired"))
    report = MarkdownMeanReportWriter().render(result)
    assert "A difference in mean value was detected" in report
    assert "drug \\| 1" in report and "drug <2>" not in report.replace("drug &lt;2&gt;", "")
    assert "paired t-test" in report and "differences" in report
    assert "the same" not in report.lower()
    null = analyze_means(
        _independent([1, 2, 3, 4], [1.5, 2, 3.5, 4], ("a", "b")),
        MeanSetup(("a", "b"), "independent"),
    )
    text = MarkdownMeanReportWriter().render(null)
    assert "No difference in mean value was detected" in text
    assert "could be as large as" in text


def test_cli_compares_promptfoo_exports(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rows_a = [_row(f"c{i}", 0.4 + 0.05 * (i % 5), 900 + 10 * i) for i in range(12)]
    rows_b = [_row(f"c{i}", 0.5 + 0.06 * (i % 4), 1000 + 15 * i) for i in range(12)]
    baseline = _export(tmp_path / "a.json", rows_a)
    candidate = _export(tmp_path / "b.json", rows_b)
    output = tmp_path / "means.md"
    code = main(
        ["means", "--baseline", str(baseline), "--candidate", str(candidate), "--metric",
         "latency", "--output", str(output)]
    )  # fmt: skip
    assert code == 0
    printed = capsys.readouterr().out
    assert "paired t-test" in printed and "12 pairs" in printed
    assert "Hedges' g" in printed
    assert "latency (ms)" in output.read_text(encoding="utf-8")


def test_cli_requires_a_declared_design_for_csv(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "v.csv"
    source.write_text("unit_id,group,value\nu1,a,1\nu2,b,2\n", encoding="utf-8")
    code = main(["means", "--data", str(source), "--group", "a", "--group", "b"])
    assert code == 2
    assert "--design" in capsys.readouterr().err


def test_cli_refuses_mixed_inputs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["means", "--data", "x.csv", "--baseline", "a.json", "--candidate", "b.json"])
    assert code == 2
    assert "either" in capsys.readouterr().err
