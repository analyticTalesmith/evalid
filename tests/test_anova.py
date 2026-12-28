"""US-36 multi-group mean comparison (DR-0030): NIST's certified SiRstv ANOVA, R's printed
Welch t on the sleep data, effectsize's printed eta-squared bounds, statsmodels, SciPy and
simulation."""

import random
import time
from collections.abc import Sequence
from pathlib import Path

import pytest

from evalid.adapters.markdown_anova_report import MarkdownAnovaReportWriter
from evalid.cli import main
from evalid.domain.anova import AnovaSetup
from evalid.domain.means import Measurement, MeasurementData
from evalid.statistics.anova import analyze_anova, eta_squared_interval, welch_anova
from evalid.statistics.distributions import noncentral_f_cdf
from oracles import eta_squared_interval as scipy_eta_squared_interval
from oracles import noncentral_f_cdf as scipy_ncf_cdf
from oracles import noncentral_f_quantile as scipy_ncf_quantile
from oracles import welch_anova as statsmodels_welch_anova

# NIST StRD ANOVA, SiRstv.dat: silicon resistivity, five instruments, five runs each.
SIRSTV = [
    [196.3052, 196.1240, 196.1890, 196.2569, 196.3403],
    [196.3042, 196.3825, 196.1669, 196.3257, 196.0422],
    [196.1303, 196.2005, 196.2889, 196.0343, 196.1811],
    [196.2795, 196.1748, 196.1494, 196.1485, 195.9885],
    [196.2119, 196.1051, 196.1850, 196.0052, 196.2090],
]

# Student (1908), R's `sleep`, treated as two independent groups as R's t.test example does.
SLEEP_1 = [0.7, -1.6, -0.2, -1.2, -0.1, 3.4, 3.7, 0.8, 0.0, 2.0]
SLEEP_2 = [1.9, 0.8, 1.1, 0.1, -0.1, 4.4, 5.5, 1.6, 4.6, 3.4]

# Unequal spreads and sizes, for the Welch checks.
UNEVEN = [
    [4.1, 5.3, 4.8, 6.0, 5.1, 4.4],
    [6.2, 7.9, 5.1, 8.8, 6.6, 9.4, 7.0, 5.8, 8.1],
    [5.0, 5.4, 5.2, 4.9, 5.6],
    [3.9, 7.7, 6.1, 2.8, 8.5, 5.5, 4.2],
]


def _data(groups: Sequence[Sequence[float]], names: Sequence[str] | None = None) -> MeasurementData:
    labels = list(names) if names is not None else [f"g{i}" for i in range(len(groups))]
    rows = [
        Measurement(f"{label}-{j}", label, value)
        for label, values in zip(labels, groups, strict=True)
        for j, value in enumerate(values)
    ]
    return MeasurementData("data", "value", tuple(rows))


def _setup(count: int, confidence: float = 0.95) -> AnovaSetup:
    return AnovaSetup(tuple(f"g{i}" for i in range(count)), confidence)


def test_sums_of_squares_and_eta_squared_match_nist_sirstv() -> None:
    result = analyze_anova(_data(SIRSTV), _setup(5))
    assert result.ss_between == pytest.approx(5.11462616000000e-02, rel=1e-8)
    assert result.ss_within == pytest.approx(2.16636560000000e-01, rel=1e-9)
    assert result.classic_f == pytest.approx(1.18046237440255, rel=1e-8)
    assert result.df_between == 4 and result.classic_df_within == 20
    r_squared = result.ss_between / (result.ss_between + result.ss_within)
    assert r_squared == pytest.approx(1.90999039051129e-01, rel=1e-8)
    assert result.units == 25
    oracle = statsmodels_welch_anova(SIRSTV)
    assert result.statistic == pytest.approx(oracle["f"], rel=1e-10)
    f, df1, df2 = oracle["f"], oracle["df1"], oracle["df2"]
    assert result.eta_squared == pytest.approx(f * df1 / (f * df1 + df2), rel=1e-10)
    assert result.eta_level == pytest.approx(0.90)
    assert (result.eta_lower, result.eta_upper) == pytest.approx(
        scipy_eta_squared_interval(f, df1, df2, 0.90), abs=1e-8
    )
    assert result.df_within == pytest.approx(oracle["df2"], rel=1e-10)
    assert result.p_value == pytest.approx(oracle["p"], rel=1e-8)


def test_two_group_welch_f_is_rs_printed_welch_t_squared() -> None:
    f, df1, df2, p = welch_anova([SLEEP_1, SLEEP_2])
    assert f == pytest.approx(1.8608**2, rel=1e-4)
    assert df1 == 1
    assert df2 == pytest.approx(17.776, abs=5e-4)
    assert p == pytest.approx(0.07939, abs=5e-6)


def test_welch_anova_matches_statsmodels_with_uneven_groups() -> None:
    oracle = statsmodels_welch_anova(UNEVEN)
    f, df1, df2, p = welch_anova(UNEVEN)
    assert (f, df1, df2, p) == pytest.approx(
        (oracle["f"], oracle["df1"], oracle["df2"], oracle["p"]), rel=1e-10
    )


@pytest.mark.parametrize(
    ("f", "df1", "df2", "ncp"),
    [(0.5, 2, 20, 1.0), (3.0, 2, 20, 5.0), (1.2, 4, 20, 0.0), (11.08, 2, 77, 22.0),
     (45.8, 1, 17, 40.0), (1.5, 8, 300, 6.0), (0.01, 3, 9, 2.0), (60.0, 5, 50, 150.0)],
)  # fmt: skip
def test_noncentral_f_cdf_matches_scipy(f: float, df1: float, df2: float, ncp: float) -> None:
    assert noncentral_f_cdf(f, df1, df2, ncp) == pytest.approx(
        scipy_ncf_cdf(f, df1, df2, ncp), abs=1e-11
    )


@pytest.mark.parametrize("ncp", [2e4, 1e5, 1e6])
@pytest.mark.parametrize(("df1", "df2"), [(1, 5), (2, 20), (4, 100), (8, 10000)])
def test_large_noncentrality_approximation_is_close(df1: float, df2: float, ncp: float) -> None:
    for quantile in (0.025, 0.5, 0.975):
        f = scipy_ncf_quantile(quantile, df1, df2, ncp)
        assert noncentral_f_cdf(f, df1, df2, ncp) == pytest.approx(quantile, abs=0.003)


def test_eta_squared_lower_bounds_match_effectsize() -> None:
    # effectsize prints one-sided 95% intervals: their lower bound is the two-sided 90% one.
    assert round(eta_squared_interval(45.8, 1, 17, 0.90)[0], 2) == 0.51
    assert round(eta_squared_interval(11.08, 2, 77, 0.90)[0], 2) == 0.09


@pytest.mark.parametrize(("f", "df1", "df2"), [(1.18, 4, 20), (5.0, 2, 27), (40.0, 3, 200)])
def test_eta_squared_interval_matches_scipy_inversion(f: float, df1: float, df2: float) -> None:
    assert eta_squared_interval(f, df1, df2, 0.95) == pytest.approx(
        scipy_eta_squared_interval(f, df1, df2, 0.95), abs=1e-8
    )


def test_eta_squared_interval_is_fast_for_large_f() -> None:
    started = time.perf_counter()
    low, high = eta_squared_interval(2001.0, 8, 18000, 0.95)
    assert time.perf_counter() - started < 5
    assert 0.46 < low < 0.471 < high < 0.48


def test_near_constant_groups_do_not_hang() -> None:
    rng = random.Random(4)
    groups = [[centre + rng.gauss(0, 1e-6) for _ in range(20)] for centre in (1.0, 2.0, 3.0)]
    started = time.perf_counter()
    result = analyze_anova(_data(groups), _setup(3))
    assert time.perf_counter() - started < 5
    assert result.eta_lower > 0.999


def test_eta_interval_agrees_with_the_test() -> None:
    rng = random.Random(5)
    for _ in range(300):
        groups = [[rng.gauss(0, 4) for _ in range(5)]] + [
            [rng.gauss(shift, 1) for _ in range(30)] for shift in (0.0, rng.uniform(0, 0.8))
        ]
        result = analyze_anova(_data(groups), _setup(3))
        assert (result.eta_lower > 0) == (result.p_value < 0.05)


def test_result_carries_group_support_and_left_out_rows() -> None:
    data = _data([*UNEVEN, [1.0, 2.0]], ["a", "b", "c", "d", "other"])
    result = analyze_anova(data, AnovaSetup(("a", "b", "c", "d")))
    assert [g.name for g in result.groups] == ["a", "b", "c", "d"]
    assert [g.n for g in result.groups] == [6, 9, 5, 7]
    first = result.groups[0]
    assert first.lower < first.mean < first.upper
    assert dict(result.left_out) == {"rows in other groups": 2}
    assert 0 <= result.eta_lower <= result.eta_squared <= result.eta_upper <= 1


@pytest.mark.parametrize(
    ("groups", "names", "message"),
    [
        ([[1, 2], [2, 3]], ("g0", "g1"), "means"),
        ([[1, 2], [2, 3], [3, 4]], ("g0", "g1", "g1"), "twice"),
        ([[1, 2], [2, 3], [3, 4]], ("g0", "g1", "missing"), "no units"),
        ([[1, 2], [2, 3], [3]], ("g0", "g1", "g2"), "at least 2 units"),
        ([[1, 2], [2, 3], [3, 3 + 1e-14]], ("g0", "g1", "g2"), "no variation"),
    ],
)
def test_unsupported_designs_are_refused(
    groups: list[list[float]], names: tuple[str, ...], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        analyze_anova(_data(groups), AnovaSetup(names))


@pytest.mark.parametrize(
    ("repeat", "message"),
    [("b", "repeated-measures design"), ("a", "average each unit's rows")],
)
def test_repeated_units_are_refused_with_the_right_remedy(repeat: str, message: str) -> None:
    rows = (
        Measurement("u1", "a", 1.0), Measurement("u2", "a", 2.0), Measurement("u1", repeat, 1.5),
        Measurement("u3", "b", 2.5), Measurement("u4", "c", 3.0), Measurement("u5", "c", 3.5),
    )  # fmt: skip
    with pytest.raises(ValueError, match=message):
        analyze_anova(MeasurementData("d", "value", rows), AnovaSetup(("a", "b", "c")))


def test_clusters_with_several_units_are_refused() -> None:
    rows = tuple(
        Measurement(f"u{i}", "abc"[i % 3], float(i), cluster="same" if i < 2 else f"k{i}")
        for i in range(9)
    )
    with pytest.raises(ValueError, match="Cluster 'same'"):
        analyze_anova(MeasurementData("d", "value", rows), AnovaSetup(("a", "b", "c")))


def test_warnings_name_each_metrics_risk() -> None:
    skewed = analyze_anova(
        _data([[1, 1.1, 1.2, 1.1, 9.0], [2, 2.1, 2.2, 2.4, 2.3], [3, 3.2, 3.1, 3.3, 3.0]]),
        _setup(3),
    )
    text = " ".join(skewed.warnings)
    assert "skewed" in text and "Only 5 units" in text
    ratings = analyze_anova(
        _data([[1, 2, 3, 4, 5] * 3, [2, 3, 4, 5, 5] * 3, [1, 1, 2, 3, 4] * 3]), _setup(3)
    )
    assert any("rating scale" in w for w in ratings.warnings)
    passfail = analyze_anova(
        _data([[0, 1, 1, 0] * 3, [1, 1, 1, 0] * 3, [0, 0, 1, 0] * 3]), _setup(3)
    )
    assert any("categorical" in w for w in passfail.warnings)


def test_size_under_the_null_is_nominal_with_unequal_variances() -> None:
    rng = random.Random(36)
    rejections = 0
    runs = 800
    for _ in range(runs):
        groups = [
            [rng.gauss(0, sd) for _ in range(n)] for n, sd in ((6, 1.0), (12, 2.0), (20, 4.0))
        ]
        rejections += analyze_anova(_data(groups), _setup(3)).p_value < 0.05
    assert 0.03 <= rejections / runs <= 0.07


def test_report_does_not_say_which_groups_differ(tmp_path: Path) -> None:
    names = ["short", "long | v2", "<terse>", "plain"]
    result = analyze_anova(_data(UNEVEN, names), AnovaSetup(tuple(names)))
    report = MarkdownAnovaReportWriter().render(result)
    assert "Welch's ANOVA" in report
    assert "do not differ" not in report and "the same" not in report.lower()
    assert "does not say which" in report and "Holm" in report
    assert "before seeing these results" in report and "all 6 pairs" in report
    assert "long \\| v2" in report and "<terse>" not in report
    assert "η²" in report and "equal variances" in report
    null = analyze_anova(_data([[1, 2, 3, 4], [1.5, 2, 3.5, 4], [1, 2.5, 3, 4.5]]), _setup(3))
    text = MarkdownAnovaReportWriter().render(null)
    assert "No difference among the group means was detected" in text
    assert "could be as large as" in text


def _csv(path: Path, groups: dict[str, list[float]]) -> Path:
    lines = ["unit_id,group,value"]
    for name, values in groups.items():
        lines += [f"{name}{i},{name},{v}" for i, v in enumerate(values)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_cli_compares_three_groups(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = _csv(tmp_path / "m.csv", dict(zip("abc", UNEVEN, strict=False)))
    output = tmp_path / "anova.md"
    code = main(
        ["anova", "--data", str(source), "--group", "a", "--group", "b", "--group", "c",
         "--metric", "latency (ms)", "--output", str(output)]
    )  # fmt: skip
    assert code == 0
    printed = capsys.readouterr().out
    assert "Welch's ANOVA" in printed and "20 units" in printed and "eta squared" in printed
    assert "latency (ms)" in output.read_text(encoding="utf-8")


def test_cli_needs_three_groups(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = _csv(tmp_path / "m.csv", {"a": [1, 2], "b": [2, 3]})
    code = main(["anova", "--data", str(source), "--group", "a", "--group", "b"])
    assert code == 2
    assert "evalid means" in capsys.readouterr().err


def test_report_labels_eta_interval_as_two_one_sided_bounds(tmp_path: Path) -> None:
    from evalid.adapters.markdown_anova_report import MarkdownAnovaReportWriter

    report = MarkdownAnovaReportWriter().render(analyze_anova(_data(SIRSTV), _setup(5)))
    assert "90% interval" in report
    assert "each end is a one-sided 95% bound" in report
