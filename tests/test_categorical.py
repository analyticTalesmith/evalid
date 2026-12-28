"""US-34 independent categorical comparison (DR-0028): SciPy, statsmodels, the value R's
fisher.test documentation gives, brute-force enumeration, the existing 2 x 2 Fisher test,
and simulation."""

import random
import time
from itertools import product
from math import exp, lgamma, log
from pathlib import Path

import pytest

from evalid.adapters.markdown_categorical_report import MarkdownCategoricalReportWriter
from evalid.adapters.outcomes_csv import CsvOutcomesReader
from evalid.cli import main
from evalid.domain.categorical import CategoricalSetup, Observation
from evalid.statistics import categorical
from evalid.statistics.categorical import (
    analyze_categorical,
    freeman_halton,
    monte_carlo_exact,
)
from evalid.statistics.independent import fisher_exact_two_sided
from oracles import contingency

# R fisher.test documentation, "Job satisfaction" (Agresti 2002, p. 57): rows are income,
# columns satisfaction; the documentation's example comment gives fisher.test(Job) as 0.7827.
JOB = [[1, 2, 1, 0], [3, 3, 6, 1], [10, 10, 14, 9], [6, 7, 12, 11]]
# R chisq.test documentation, Agresti (2007) p. 39: gender x party identification.
PARTY = [[762, 327, 468], [484, 239, 477]]


def _observations(
    table: list[list[int]], groups: list[str], outcomes: list[str]
) -> tuple[Observation, ...]:
    rows: list[Observation] = []
    for g, counts in zip(groups, table, strict=True):
        for o, count in zip(outcomes, counts, strict=True):
            rows.extend(Observation(f"{g}-{o}-{i}", g, o) for i in range(count))
    return tuple(rows)


def _transpose(table: list[list[int]]) -> list[list[int]]:
    return [list(column) for column in zip(*table, strict=True)]


def test_fisher_freeman_halton_matches_rs_documented_job_satisfaction() -> None:
    p = freeman_halton(JOB)
    assert p is not None
    assert p == pytest.approx(0.7827, abs=5e-5)


def test_freeman_halton_is_fisher_for_two_by_two() -> None:
    for a, b, c, d in [(3, 1, 1, 3), (2, 10, 15, 3), (12, 5, 7, 7), (0, 6, 5, 1)]:
        p = freeman_halton([[a, b], [c, d]])
        assert p is not None
        assert p == pytest.approx(fisher_exact_two_sided(a, a + b, c, c + d), abs=1e-12)


def test_monte_carlo_agrees_with_the_exact_test() -> None:
    p, se = monte_carlo_exact(JOB, 20_000, seed=7)
    assert abs(p - 0.7827) < 4 * se + 1e-9


def test_chi_square_matches_scipy_and_statsmodels() -> None:
    groups, outcomes = ["F", "M"], ["Democrat", "Independent", "Republican"]
    setup = CategoricalSetup(("F", "M"), 0.95)
    result = analyze_categorical("party", _observations(PARTY, groups, outcomes), setup)
    # V's interval is two-sided at 1 - 2 alpha: each end is a one-sided 95% bound (DR-0028
    # amendment, Steiger 2004).
    oracle = contingency(PARTY, 0.90)
    assert result.v_level == pytest.approx(0.90)
    assert result.method == "chi-square"
    assert result.statistic == pytest.approx(oracle["chi2"], rel=1e-12)
    assert result.df == oracle["df"] == 2
    assert result.p_value == pytest.approx(oracle["p"], rel=1e-9)
    assert result.cramers_v == pytest.approx(oracle["v"], rel=1e-12)
    assert result.v_lower == pytest.approx(oracle["v_lower"], abs=1e-6)
    assert result.v_upper == pytest.approx(oracle["v_upper"], abs=1e-6)
    for i, row in enumerate(result.cells):
        for j, cell in enumerate(row):
            assert cell.expected == pytest.approx(oracle["expected"][i][j], rel=1e-12)
            assert cell.adjusted_residual == pytest.approx(oracle["residuals"][i][j], rel=1e-9)


def test_cramers_v_lower_bound_is_zero_when_the_test_does_not_reject() -> None:
    table = [[20, 22, 18], [21, 19, 20]]
    result = analyze_categorical(
        "flat", _observations(table, ["a", "b"], ["x", "y", "z"]), CategoricalSetup(("a", "b"))
    )
    oracle = contingency(table, 0.90)
    assert result.v_lower == 0.0
    assert result.v_upper == pytest.approx(oracle["v_upper"], abs=1e-6)
    assert result.p_value > 0.5


def test_sparse_tables_use_the_exact_test() -> None:
    groups, outcomes = ["< 15k", "15-25k", "25-40k", "> 40k"], ["VD", "LD", "MS", "VS"]
    result = analyze_categorical(
        "job", _observations(JOB, groups, outcomes), CategoricalSetup(tuple(groups))
    )
    assert result.method == "Fisher-Freeman-Halton exact"
    assert result.p_value == pytest.approx(0.7827, abs=5e-5)
    expected = contingency(JOB, 0.95)["expected"]
    assert result.sparse_cells == sum(1 for row in expected for e in row if e < 5)
    assert result.cells_total == 16
    assert result.df == 9  # still reported for the chi-square statistic shown


def test_group_order_follows_the_declared_comparison_and_others_are_left_out() -> None:
    observations = _observations([[5, 10], [12, 3], [4, 4]], ["b", "a", "c"], ["pass", "fail"])
    result = analyze_categorical(
        "x", (*observations, Observation("z-1", "z", "pass")), CategoricalSetup(("a", "b"))
    )
    assert [g.name for g in result.groups] == ["a", "b"]
    assert result.left_out == 9
    assert [g.total for g in result.groups] == [15, 15]
    assert result.outcomes == ("fail", "pass")
    share = result.groups[0].shares[1]
    assert (share.outcome, share.count) == ("pass", 12)
    assert share.lower < 0.8 < share.upper


@pytest.mark.parametrize(
    ("rows", "groups", "message"),
    [
        ([("u1", "a", "x"), ("u1", "b", "y")], ("a", "b"), "u1.*more than once"),
        ([("u1", "a", "x"), ("u2", "c", "y")], ("a", "b"), "'b' has no units"),
        ([("u1", "a", "x"), ("u2", "b", "x")], ("a", "b"), "at least 2 outcome"),
        ([("u1", "a", "x")], ("a",), "at least two groups"),
        ([("u1", "a", "x")], ("a", "a"), "more than once"),
    ],
)
def test_refusals(rows: list[tuple[str, str, str]], groups: tuple[str, ...], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        analyze_categorical("x", tuple(Observation(*r) for r in rows), CategoricalSetup(groups))


def test_clustered_units_are_declined() -> None:
    rows = (
        Observation("u1", "a", "x", "c1"),
        Observation("u2", "a", "y", "c1"),
        Observation("u3", "b", "x", "c2"),
    )
    with pytest.raises(ValueError, match="Cluster 'c1' holds 2 units"):
        analyze_categorical("x", rows, CategoricalSetup(("a", "b")))


def test_size_of_the_test_under_no_difference() -> None:
    rng = random.Random(3)
    rejections = 0
    for trial in range(300):
        rows = tuple(
            Observation(f"{g}{i}", g, rng.choices(["x", "y", "z"], [0.5, 0.3, 0.2])[0])
            for g in ("a", "b", "c")
            for i in range(40)
        )
        result = analyze_categorical(f"t{trial}", rows, CategoricalSetup(("a", "b", "c")))
        rejections += result.p_value < 0.05
    assert 0.02 <= rejections / 300 <= 0.09


def test_small_groups_warn() -> None:
    rows = _observations([[2, 1], [1, 3]], ["a", "b"], ["x", "y"])
    result = analyze_categorical("x", rows, CategoricalSetup(("a", "b")))
    assert any("fewer than 5 units" in w for w in result.warnings)


def test_cli_and_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = tmp_path / "outcomes.csv"
    lines = ["unit_id,group,outcome"]
    for g, counts in zip(["F", "M"], PARTY, strict=True):
        for o, count in zip(["Dem", "Ind", "Rep"], counts, strict=True):
            lines += [f"{g}{o}{i},{g},{o}" for i in range(count)]
    lines.append("x1,<b>|x,Dem")
    data.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output = tmp_path / "out" / "cat.md"
    args = ["categorical", "--data", str(data), "--group", "F", "--group", "M"]
    assert main([*args, "--output", str(output)]) == 0
    out = capsys.readouterr().out
    assert "Pearson chi-square" in out and "df 2" in out and "Cramer's V" in out
    report = output.read_text(encoding="utf-8")
    assert "| F |" in report and "Adjusted residual" in report
    assert "the same" not in report.lower()
    assert "1 unit in other groups" in report
    assert main([*args[:-2], "--group", "nope", "--output", str(tmp_path / "x.md")]) == 2


def test_report_escapes_names() -> None:
    rows = _observations([[30, 10], [10, 30]], ["a|b", "<c>"], ["ok|1", "no"])
    result = analyze_categorical("x", rows, CategoricalSetup(("a|b", "<c>")))
    report = MarkdownCategoricalReportWriter().render(result)
    assert "a\\|b" in report and "&lt;c&gt;" in report and "ok\\|1" in report


def _brute_force(table: list[list[int]]) -> float:
    """Every table with the same margins, by direct enumeration."""
    rows = [sum(r) for r in table]
    columns = [sum(c) for c in zip(*table, strict=True)]
    n = sum(rows)

    def log_p(cells: list[list[int]]) -> float:
        return (
            sum(lgamma(r + 1) for r in rows)
            + sum(lgamma(c + 1) for c in columns)
            - lgamma(n + 1)
            - sum(lgamma(x + 1) for row in cells for x in row)
        )

    def fill(i: int, remaining: list[int]) -> list[list[list[int]]]:
        if i == len(rows) - 1:
            return [[remaining]]
        found: list[list[list[int]]] = []
        for row in product(*(range(min(c, rows[i]) + 1) for c in remaining)):
            if sum(row) == rows[i]:
                rest = [c - x for c, x in zip(remaining, row, strict=True)]
                found += [[list(row), *tail] for tail in fill(i + 1, rest)]
        return found

    observed = log_p(table)
    return sum(exp(log_p(t)) for t in fill(0, columns) if log_p(t) <= observed + log(1 + 1e-7))


def test_exact_test_matches_brute_force_enumeration() -> None:
    rng = random.Random(9)
    checked = 0
    while checked < 40:
        r, c = rng.randint(2, 3), rng.randint(2, 4)
        table = [[rng.randint(0, 3) for _ in range(c)] for _ in range(r)]
        rows_ok = sum(1 for row in table if sum(row)) >= 2
        columns_ok = sum(1 for col in zip(*table, strict=True) if sum(col)) >= 2
        if not (rows_ok and columns_ok):
            continue
        assert freeman_halton(table) == pytest.approx(_brute_force(table), abs=1e-12)
        checked += 1


def test_exact_test_refuses_a_degenerate_table() -> None:
    with pytest.raises(ValueError, match="two non-empty rows and columns"):
        freeman_halton([[0, 0], [0, 0]])


def test_wide_sparse_tables_fall_back_to_monte_carlo_promptly() -> None:
    # A 5 x 5 table with 100 units: exact enumeration is far too large. Before the budget
    # covered the bounds pass, this ran for minutes and gigabytes without falling back.
    table = [[4] * 5 for _ in range(5)]
    groups = [f"g{i}" for i in range(5)]
    observations = _observations(table, groups, ["a", "b", "c", "d", "e"])
    started = time.perf_counter()
    result = analyze_categorical("wide", observations, CategoricalSetup(tuple(groups)))
    assert time.perf_counter() - started < 60
    assert result.method == "Fisher-Freeman-Halton Monte Carlo"
    assert result.monte_carlo_se is not None and result.p_value > 0.9


def test_small_statistic_marks_the_v_upper_bound_as_a_floor() -> None:
    table = [[4, 4], [4, 4]]
    result = analyze_categorical(
        "even", _observations(table, ["a", "b"], ["x", "y"]), CategoricalSetup(("a", "b"))
    )
    assert result.v_upper_is_floor
    report = MarkdownCategoricalReportWriter().render(result)
    assert "this method's floor" in report and "χ² approximation" in report
    assert "could still be as large" not in report


def test_repeats_outside_the_comparison_are_ignored_but_touching_ones_refused() -> None:
    rows = (
        Observation("u1", "a", "x"),
        Observation("u2", "b", "y"),
        Observation("u3", "a", "y"),
        Observation("u4", "b", "x"),
        Observation("z1", "z", "x"),
        Observation("z1", "z", "y"),
    )
    assert analyze_categorical("x", rows, CategoricalSetup(("a", "b"))).left_out == 2
    with pytest.raises(ValueError, match="'u1' appears more than once"):
        analyze_categorical("x", (*rows, Observation("u1", "z", "x")), CategoricalSetup(("a", "b")))


def test_blank_cluster_cells_are_refused(tmp_path: Path) -> None:
    data = tmp_path / "o.csv"
    data.write_text("unit_id,group,outcome,cluster\nu1,a,x,c1\nu2,b,y,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="cluster is blank"):
        CsvOutcomesReader().read(data)


def test_transposed_table_gives_the_same_test() -> None:
    a = freeman_halton(JOB)
    b = freeman_halton(_transpose(JOB))
    assert a is not None and b is not None
    assert a == pytest.approx(b, abs=1e-12)


def test_budget_exhaustion_returns_none_and_falls_back_to_monte_carlo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert freeman_halton(JOB, budget=10) is None
    monkeypatch.setattr(categorical, "EXACT_BUDGET", 10)
    monkeypatch.setattr(categorical, "MONTE_CARLO_REPLICATES", 4000)
    groups, outcomes = ["< 15k", "15-25k", "25-40k", "> 40k"], ["VD", "LD", "MS", "VS"]
    result = analyze_categorical(
        "job", _observations(JOB, groups, outcomes), CategoricalSetup(tuple(groups))
    )
    assert result.method == "Fisher-Freeman-Halton Monte Carlo"
    assert result.monte_carlo_se is not None
    assert abs(result.p_value - 0.7827) < 4 * result.monte_carlo_se
    assert any("Monte Carlo" in w for w in result.warnings)
    report = MarkdownCategoricalReportWriter().render(result)
    assert "Monte Carlo SE" in report


def test_v_interval_agrees_with_the_chi_square_test() -> None:
    """With V's interval at 1 - 2 alpha, its lower end is above zero exactly when the
    one-tailed chi-square test rejects, including p between 0.025 and 0.05, where a two-sided
    95% interval would still reach zero."""
    checked_between = 0
    for shift in range(0, 40):
        table = [[60 + shift, 60, 60], [60, 60 + shift // 2, 60 - shift // 2]]
        result = analyze_categorical(
            "sweep",
            _observations(table, ["a", "b"], ["x", "y", "z"]),
            CategoricalSetup(("a", "b")),
        )
        assert result.method == "chi-square"
        assert (result.v_lower > 0) == (result.p_value < 0.05), (shift, result.p_value)
        if 0.025 < result.p_value < 0.05:
            checked_between += 1
    assert checked_between > 0


def test_confidence_level_must_leave_room_for_two_one_sided_bounds() -> None:
    table = [[20, 22], [21, 19]]
    with pytest.raises(ValueError, match="between 0.5 and 1"):
        analyze_categorical(
            "low", _observations(table, ["a", "b"], ["x", "y"]), CategoricalSetup(("a", "b"), 0.4)
        )


def test_report_labels_v_interval_as_two_one_sided_bounds() -> None:
    result = analyze_categorical(
        "party",
        _observations(PARTY, ["F", "M"], ["Democrat", "Independent", "Republican"]),
        CategoricalSetup(("F", "M")),
    )
    report = MarkdownCategoricalReportWriter().render(result)
    assert "90% interval" in report
    assert "each end is a one-sided 95% bound" in report
    assert "Steiger" in report


def test_cli_names_the_v_interval_level_and_its_floor(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    examples = Path(__file__).parents[1] / "examples" / "categorical"
    for name, groups, expected in (
        ("tickets.csv", ["baseline", "terse", "friendly"], "(each end a one-sided bound)"),
        ("pilot.csv", ["baseline", "terse"], "the method's floor, not a confidence bound"),
    ):
        args = ["categorical", "--data", str(examples / name), "--output", str(tmp_path / "r.md")]
        for group in groups:
            args += ["--group", group]
        assert main(args) == 0
        out = capsys.readouterr().out
        assert "90% interval" in out and expected in out


def test_upper_end_is_the_floor_when_chi_square_is_below_its_alpha_quantile() -> None:
    # X^2 CDF 0.039: between alpha/2 and alpha, so at 1 - 2 alpha no noncentrality solves the
    # upper equation and the upper end is the floor, not a confidence bound.
    table = [[200, 200, 200], [200, 196, 204]]
    result = analyze_categorical(
        "near", _observations(table, ["a", "b"], ["x", "y", "z"]), CategoricalSetup(("a", "b"))
    )
    assert result.v_upper_is_floor
    assert result.v_upper == pytest.approx((result.df / (result.units * 1)) ** 0.5, rel=1e-9)
    report = MarkdownCategoricalReportWriter().render(result)
    assert "not a confidence bound" in report
    assert "each end is a one-sided 95% bound" not in report
    assert "its lower end is a one-sided 95% bound" in report


def test_note_names_the_chi_square_test_when_the_exact_test_decides() -> None:
    table = [[0, 2], [5, 1]]
    result = analyze_categorical(
        "sparse", _observations(table, ["a", "b"], ["x", "y"]), CategoricalSetup(("a", "b"))
    )
    assert result.method == "Fisher-Freeman-Halton exact"
    report = MarkdownCategoricalReportWriter().render(result)
    assert "not the exact test, which gives this report's verdict" in report
