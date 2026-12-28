"""Conditions compared on the same cases: the results table and repeated measures
(DR-0034, DR-0035)."""

import random
from pathlib import Path

import pytest

import oracles
from evalid.adapters.markdown_repeated_measures_report import (
    MarkdownRepeatedMeasuresReportWriter,
)
from evalid.adapters.promptfoo_json import PromptfooResultsReader
from evalid.adapters.results_csv import CsvResultsReader
from evalid.cli import main
from evalid.domain.results_table import Observation, RepeatedSetup, ResultsTable
from evalid.statistics.repeated_measures import (
    analyze_repeated_measures,
    cochrans_q,
    friedman_test,
    huynh_feldt_epsilon,
    repeated_measures_anova,
)
from evalid.statistics.results_table import cell_matrix
from promptfoo_fixtures import write_export


def _table(
    rows: list[tuple[str, str, float]], outcome: str = "number", runs: list[str] | None = None
) -> ResultsTable:
    return ResultsTable(
        "table",
        ("model",),
        outcome,  # type: ignore[arg-type]
        "score",
        tuple(
            Observation(case, (level,), runs[i] if runs else None, value)
            for i, (case, level, value) in enumerate(rows)
        ),
    )


def _wide(matrix: list[list[float]], levels: tuple[str, ...] = ("a", "b", "c")) -> ResultsTable:
    return _table(
        [(f"case{i}", level, value) for i, row in enumerate(matrix) for level, value in
         zip(levels, row, strict=True)]
    )  # fmt: skip


def _random_matrix(n: int, k: int, seed: int) -> list[list[float]]:
    rng = random.Random(seed)
    return [
        [rng.gauss(0.6 + 0.05 * j, 0.1) + 0.2 * (i % 3) + rng.gauss(0, 0.05 * j) for j in range(k)]
        for i in range(n)
    ]


# --- cell matrix (DR-0034) -----------------------------------------------------------


def test_runs_are_averaged_within_a_case_and_condition() -> None:
    table = _table(
        [("c1", "a", 1.0), ("c1", "a", 0.0), ("c1", "b", 1.0), ("c2", "a", 1.0),
         ("c2", "b", 0.0)],
        outcome="pass-fail",
        runs=["1", "2", "1", "1", "1"],
    )  # fmt: skip

    cells = cell_matrix(table, ("model",))

    assert cells.conditions == (("a",), ("b",))
    assert cells.values == ((0.5, 1.0), (1.0, 0.0))
    assert cells.has_runs


def test_duplicates_without_a_run_label_are_refused() -> None:
    table = _table([("c1", "a", 1.0), ("c1", "a", 0.5), ("c1", "b", 1.0)])

    with pytest.raises(ValueError, match="run"):
        cell_matrix(table, ("model",))


def test_incomplete_cases_are_left_out_and_counted_by_condition() -> None:
    table = _table(
        [("c1", "a", 1.0), ("c1", "b", 2.0), ("c2", "a", 1.0), ("c2", "b", 3.0),
         ("c3", "a", 1.0)]
    )  # fmt: skip

    cells = cell_matrix(table, ("model",))

    assert cells.cases == ("c1", "c2")
    assert dict(cells.missing_by_condition) == {"b": 1}
    assert dict(cells.left_out) == {"cases missing a condition": 1}


def test_a_factor_with_one_level_is_refused() -> None:
    with pytest.raises(ValueError, match="one level"):
        cell_matrix(_table([("c1", "a", 1.0), ("c2", "a", 2.0)]), ("model",))


def test_fewer_than_two_complete_cases_are_refused() -> None:
    with pytest.raises(ValueError, match="complete cases"):
        cell_matrix(_table([("c1", "a", 1.0), ("c1", "b", 2.0), ("c2", "a", 1.0)]), ("model",))


# --- the CSV reader ------------------------------------------------------------------


def test_csv_reader_reads_declared_factors_and_ignores_constant_columns(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    path.write_text(
        "case_id,model,suite,outcome\nq1,opus,v1,pass\nq1,llama,v1,FAIL\nq2,opus,v1,1\n",
        encoding="utf-8",
    )

    table = CsvResultsReader().read(path, ("model",), "pass-fail", "pass rate")

    assert table.factors == ("model",)
    assert [o.value for o in table.observations] == [1.0, 0.0, 1.0]
    assert table.observations[1].levels == ("llama",)


def test_csv_reader_refuses_an_undeclared_column_that_varies(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    path.write_text(
        "case_id,model,prompt,outcome\nq1,opus,p1,0.5\nq1,opus,p2,0.7\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="'prompt'"):
        CsvResultsReader().read(path, ("model",), "number", "score")


def test_csv_reader_refuses_a_declared_factor_it_does_not_have(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    path.write_text("case_id,model,outcome\nq1,opus,0.5\n", encoding="utf-8")

    with pytest.raises(ValueError, match="'asset'"):
        CsvResultsReader().read(path, ("asset",), "number", "score")


def test_csv_reader_refuses_an_unreadable_outcome(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    path.write_text("case_id,model,outcome\nq1,opus,maybe\n", encoding="utf-8")

    with pytest.raises(ValueError, match="line 2"):
        CsvResultsReader().read(path, ("model",), "pass-fail", "pass rate")


# --- the Promptfoo reader ------------------------------------------------------------


def _row(case: str, provider: str, success: bool, prompt_index: int = 0) -> dict[str, object]:
    return {
        "testCase": {"metadata": {"case_id": case}},
        "provider": {"id": provider},
        "prompt": {"label": "PRIVATE PROMPT TEXT 31", "raw": "PRIVATE PROMPT TEXT 31"},
        "promptIdx": prompt_index,
        "promptId": f"prompt-{prompt_index}",
        "success": success,
        "score": 1.0 if success else 0.0,
        "latencyMs": 100,
        "response": {"output": "x"},
    }


def test_promptfoo_reader_takes_providers_and_prompts_from_rows(tmp_path: Path) -> None:
    path = write_export(
        tmp_path / "eval.json",
        [_row("q1", "anthropic:opus", True), _row("q1", "ollama:llama", False),
         _row("q2", "anthropic:opus", True, 1), _row("q2", "ollama:llama", True, 1)],
    )  # fmt: skip

    table = PromptfooResultsReader().read(
        ((None, path),), None, ("provider", "prompt"), "pass-fail", None
    )

    assert table.factors == ("provider", "prompt")
    assert table.observations[1].levels == ("ollama:llama", "prompt 1")
    assert table.observations[2].levels == ("anthropic:opus", "prompt 2")
    assert all("PRIVATE" not in level for o in table.observations for level in o.levels)


def test_promptfoo_reader_refuses_an_undeclared_provider_that_varies(tmp_path: Path) -> None:
    path = write_export(
        tmp_path / "eval.json", [_row("q1", "anthropic:opus", True), _row("q1", "x:y", True)]
    )

    with pytest.raises(ValueError, match="provider"):
        PromptfooResultsReader().read(((None, path),), None, ("prompt",), "pass-fail", None)


def test_promptfoo_reader_names_each_file_as_a_level(tmp_path: Path) -> None:
    first = write_export(tmp_path / "a.json", [_row("q1", "p", True), _row("q2", "p", False)])
    second = write_export(tmp_path / "b.json", [_row("q1", "p", False), _row("q2", "p", False)])

    table = PromptfooResultsReader().read(
        (("opus-5-5", first), ("opus-5-6", second)), "model", ("model",), "number", "score"
    )

    assert [o.levels for o in table.observations] == [("opus-5-5",)] * 2 + [("opus-5-6",)] * 2
    assert [o.value for o in table.observations] == [1.0, 0.0, 0.0, 0.0]


def test_a_provider_that_only_renames_the_file_levels_is_not_a_hidden_factor(
    tmp_path: Path,
) -> None:
    first = write_export(tmp_path / "a.json", [_row("q1", "x:opus", True)])
    second = write_export(tmp_path / "b.json", [_row("q1", "y:llama", False)])

    table = PromptfooResultsReader().read(
        (("opus", first), ("llama", second)), "model", ("model",), "pass-fail", None
    )

    assert [o.levels for o in table.observations] == [("opus",), ("llama",)]


def test_csv_reader_accepts_a_column_constant_within_each_condition(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    path.write_text(
        "case_id,model,vendor,outcome\nq1,opus,anthropic,1\nq1,llama,meta,0\nq2,opus,anthropic,1\n",
        encoding="utf-8",
    )

    table = CsvResultsReader().read(path, ("model",), "pass-fail", "pass rate")

    assert len(table.observations) == 3


def test_promptfoo_repeats_of_a_case_become_runs(tmp_path: Path) -> None:
    path = write_export(
        tmp_path / "eval.json",
        [_row("q1", "a", True), _row("q1", "a", False), _row("q1", "b", True)],
    )

    table = PromptfooResultsReader().read(((None, path),), None, ("provider",), "pass-fail", None)

    assert [o.run for o in table.observations] == ["1", "2", "1"]


# --- statistics (DR-0035) ------------------------------------------------------------


def test_cochrans_q_matches_statsmodels() -> None:
    # RVAideMemoire's cochran.qtest example data: 10 blocks, 3 treatments.
    matrix = [[0, 1, 1], [0, 0, 1], [0, 1, 1], [1, 1, 1], [0, 0, 1], [1, 0, 1], [0, 1, 1],
              [0, 0, 1], [0, 1, 1], [0, 0, 1]]  # fmt: skip

    result = cochrans_q(matrix)

    assert result is not None
    statistic, df, p = result
    assert statistic == pytest.approx(196 / 18)  # hand-calculated from the formula
    assert (statistic, p) == pytest.approx(oracles.cochrans_q(matrix))
    assert df == 2


def test_cochrans_q_is_undefined_when_no_case_differs_across_conditions() -> None:
    assert cochrans_q([[1, 1, 1], [0, 0, 0]]) is None


@pytest.mark.parametrize(("n", "k", "seed"), [(12, 3, 1), (30, 4, 2), (8, 5, 3)])
def test_repeated_measures_anova_matches_statsmodels_and_numpy(n: int, k: int, seed: int) -> None:
    matrix = _random_matrix(n, k, seed)

    result = repeated_measures_anova(matrix)

    f, df1, df2, p = oracles.anova_rm(matrix)
    assert (result.statistic, result.df_numerator, result.df_denominator) == pytest.approx(
        (f, df1, df2)
    )
    assert result.p_value == pytest.approx(p, rel=1e-6)
    assert result.gg_epsilon == pytest.approx(oracles.greenhouse_geisser(matrix))
    gg_p = oracles.f_survival(f, df1 * result.gg_epsilon, df2 * result.gg_epsilon)
    assert result.p_gg == pytest.approx(gg_p, rel=1e-6)


def test_two_conditions_reduce_to_the_paired_t_test() -> None:
    matrix = _random_matrix(15, 2, 4)

    result = repeated_measures_anova(matrix)

    t, _, p = oracles.paired_test([r[0] for r in matrix], [r[1] for r in matrix], 0.95)[:3]
    assert result.statistic == pytest.approx(t**2)
    assert result.p_value == pytest.approx(p)
    assert result.gg_epsilon == pytest.approx(1.0)


def test_huynh_feldt_matches_the_pair_rstatix_prints_for_selfesteem() -> None:
    # rstatix anova_test on datarium selfesteem (n = 10, k = 3): GGe 0.69, HFe 0.774.
    assert huynh_feldt_epsilon(0.69, n=10, k=3) == pytest.approx(0.774, abs=5e-4)


def test_generalized_eta_squared_for_one_within_factor() -> None:
    matrix = _random_matrix(10, 3, 5)
    grand = sum(map(sum, matrix)) / 30
    means = [sum(row[j] for row in matrix) / 10 for j in range(3)]
    ss_condition = 10 * sum((m - grand) ** 2 for m in means)
    ss_total = sum((v - grand) ** 2 for row in matrix for v in row)

    result = repeated_measures_anova(matrix)

    assert result.generalized_eta_squared == pytest.approx(ss_condition / ss_total)


def test_friedman_matches_scipy_with_ties() -> None:
    matrix = [[1.0, 2.0, 2.0], [3.0, 1.0, 2.0], [1.0, 1.0, 3.0], [2.0, 3.0, 1.0], [1.0, 3.0, 2.0]]

    result = friedman_test(matrix)

    assert result is not None
    statistic, df, p, kendall_w = result

    assert (statistic, p) == pytest.approx(oracles.friedman(matrix))
    assert df == 2
    assert kendall_w == pytest.approx(oracles.kendall_w_from_rank_sums(matrix))


def test_pass_fail_analysis_uses_cochran_and_holm_adjusted_mcnemar() -> None:
    rng = random.Random(6)
    rates = {"opus": 0.85, "sonnet": 0.75, "llama": 0.55}
    rows = [
        (f"q{i}", level, float(rng.random() < rate))
        for i in range(60)
        for level, rate in rates.items()
    ]

    result = analyze_repeated_measures(
        _table(rows, outcome="pass-fail"), RepeatedSetup(("model",), "opus")
    )

    assert result.method == "cochran"
    matrix = [[int(v) for v in row] for row in result.cells.values]
    assert result.cochran is not None
    assert (result.cochran.statistic, result.cochran.p_value) == pytest.approx(
        oracles.cochrans_q(matrix)
    )
    assert [c.second for c in result.pairwise] == ["sonnet", "llama"]
    raw = [c.p_value for c in result.pairwise if c.p_value is not None]
    assert len(raw) == len(result.pairwise)
    assert [c.adjusted_p for c in result.pairwise] == pytest.approx(oracles.holm_adjusted(raw))


def test_number_analysis_reports_anova_friedman_and_all_pairs_without_a_reference() -> None:
    matrix = _random_matrix(20, 3, 7)

    result = analyze_repeated_measures(_wide(matrix), RepeatedSetup(("model",), None))

    assert result.method == "anova"
    assert result.anova is not None and result.friedman is not None
    assert [(c.first, c.second) for c in result.pairwise] == [("a", "b"), ("a", "c"), ("b", "c")]
    first = result.pairwise[0]
    p = oracles.paired_test([r[1] for r in matrix], [r[0] for r in matrix], 0.95)[2]
    assert first.p_value == pytest.approx(p)


def test_pass_fail_with_runs_is_analysed_as_shares() -> None:
    rng = random.Random(10)
    rows = [(f"q{i}", lvl, float(rng.random() < 0.4 + 0.3 * j)) for i in range(8)
            for j, lvl in enumerate("ab") for _ in range(3)]  # fmt: skip
    runs = [str(r) for _ in range(8) for _ in "ab" for r in range(3)]

    result = analyze_repeated_measures(
        _table(rows, outcome="pass-fail", runs=runs), RepeatedSetup(("model",), None)
    )

    assert result.method == "anova"
    assert any("share of runs passed" in note for note in result.notes)


def test_an_unknown_reference_level_is_refused() -> None:
    with pytest.raises(ValueError, match="'gpt'"):
        analyze_repeated_measures(_wide(_random_matrix(5, 3, 8)), RepeatedSetup(("model",), "gpt"))


# --- command line --------------------------------------------------------------------


def test_cli_compares_models_from_a_csv(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    matrix = _random_matrix(12, 3, 9)
    lines = ["case_id,model,outcome"] + [
        f"q{i},{level},{value}" for i, row in enumerate(matrix)
        for level, value in zip(("opus", "sonnet", "llama"), row, strict=True)
    ]  # fmt: skip
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output = tmp_path / "rm.md"

    code = main(
        ["repeated-measures", "--data", str(path), "--factor", "model", "--outcome", "number",
         "--metric", "quality score", "--reference", "opus", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    report = output.read_text(encoding="utf-8")
    assert "Greenhouse-Geisser" in report
    assert "Friedman" in report
    assert "Holm" in report


def test_cli_compares_promptfoo_providers(tmp_path: Path) -> None:
    rows = [_row(f"q{i}", provider, (i * 7 + j) % 4 != 0) for i in range(20)
            for j, provider in enumerate(("a:opus", "b:gpt", "c:llama"))]  # fmt: skip
    path = write_export(tmp_path / "eval.json", rows)
    output = tmp_path / "rm.md"

    code = main(
        ["repeated-measures", "--promptfoo", str(path), "--factor", "provider",
         "--outcome", "pass-fail", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    report = output.read_text(encoding="utf-8")
    assert "Cochran's Q" in report
    assert "PRIVATE PROMPT TEXT" not in report


# --- review findings (DR-0034, DR-0035) --------------------------------------------


def _export_pair(tmp_path: Path) -> tuple[Path, Path]:
    first = write_export(tmp_path / "a.json", [_row("q1", "p", True), _row("q2", "p", False)])
    second = write_export(tmp_path / "b.json", [_row("q1", "p", False), _row("q2", "p", True)])
    return first, second


def test_files_are_never_averaged_as_runs_when_their_factor_is_not_compared(
    tmp_path: Path,
) -> None:
    first, second = _export_pair(tmp_path)

    with pytest.raises(ValueError, match="'model'"):
        PromptfooResultsReader().read(
            (("old", first), ("new", second)), "model", ("provider",), "pass-fail", None
        )


def test_two_files_with_one_level_name_are_refused(tmp_path: Path) -> None:
    first, second = _export_pair(tmp_path)

    with pytest.raises(ValueError, match="more than one export"):
        PromptfooResultsReader().read(
            (("old", first), ("old", second)), "model", ("model",), "pass-fail", None
        )


def test_a_file_factor_needs_every_file_named(tmp_path: Path) -> None:
    first, _ = _export_pair(tmp_path)

    with pytest.raises(ValueError, match="LEVEL=PATH"):
        PromptfooResultsReader().read(((None, first),), "model", ("model",), "pass-fail", None)


def test_rows_without_a_prompt_index_cannot_pass_as_runs(tmp_path: Path) -> None:
    row = _row("q1", "a", True)
    del row["promptIdx"]
    path = write_export(tmp_path / "eval.json", [row, _row("q1", "b", True)])

    with pytest.raises(ValueError, match="promptIdx"):
        PromptfooResultsReader().read(((None, path),), None, ("provider",), "pass-fail", None)


@pytest.mark.parametrize("reader", ["csv", "promptfoo"])
def test_both_readers_refuse_variation_within_a_case_and_condition(
    tmp_path: Path, reader: str
) -> None:
    if reader == "csv":
        path = tmp_path / "r.csv"
        path.write_text("case_id,model,provider,outcome\nq1,m,a,1\nq1,m,b,0\n", encoding="utf-8")
        with pytest.raises(ValueError, match="'provider'.*'q1'"):
            CsvResultsReader().read(path, ("model",), "pass-fail", "pass rate")
    else:
        path = write_export(tmp_path / "e.json", [_row("q1", "a", True), _row("q1", "b", False)])
        with pytest.raises(ValueError, match="'provider'.*'q1'"):
            PromptfooResultsReader().read(((None, path),), None, ("prompt",), "pass-fail", None)


def test_a_column_describing_each_case_is_not_a_hidden_factor(tmp_path: Path) -> None:
    path = tmp_path / "r.csv"
    path.write_text(
        "case_id,model,category,outcome\nq1,a,billing,1\nq1,b,billing,0\n"
        "q2,a,tech,1\nq2,b,tech,1\n",
        encoding="utf-8",
    )

    table = CsvResultsReader().read(path, ("model",), "pass-fail", "pass rate")

    assert len(table.observations) == 4


def test_a_repeated_header_column_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "r.csv"
    path.write_text("case_id,model,outcome,outcome\nq1,a,1,0\n", encoding="utf-8")

    with pytest.raises(ValueError, match="more than once"):
        CsvResultsReader().read(path, ("model",), "pass-fail", "pass rate")


def test_runs_only_in_a_left_out_case_do_not_change_the_method() -> None:
    rows = [("c1", "a", 1.0), ("c1", "b", 0.0), ("c2", "a", 0.0), ("c2", "b", 1.0),
            ("c3", "a", 1.0), ("c3", "b", 1.0), ("c4", "a", 1.0), ("c4", "a", 0.0)]  # fmt: skip
    runs = ["1", "1", "1", "1", "1", "1", "1", "2"]

    result = analyze_repeated_measures(
        _table(rows, "pass-fail", runs), RepeatedSetup(("model",), None)
    )

    assert result.method == "cochran"
    assert result.cells.run_range == (1, 1)


def test_shares_with_no_variation_report_no_test_instead_of_failing(tmp_path: Path) -> None:
    rows = [(f"q{i}", lvl, 1.0) for i in range(4) for lvl in "ab" for _ in range(2)]
    runs = [str(r) for _ in range(4) for _ in "ab" for r in range(2)]

    result = analyze_repeated_measures(
        _table(rows, "pass-fail", runs), RepeatedSetup(("model",), None)
    )

    assert result.anova is None
    assert any("no test is made" in note for note in result.notes)
    report = MarkdownRepeatedMeasuresReportWriter().render(result)
    assert "No test was made" in report
    assert "undefined" in report


def test_a_constant_difference_is_an_undefined_test_not_certainty() -> None:
    matrix = [[0.1 * i + 0.3, 0.1 * i + 1.3, 0.1 * i + 0.2 + (i % 3) * 0.05] for i in range(10)]

    result = analyze_repeated_measures(_wide(matrix), RepeatedSetup(("model",), "a"))

    constant = result.pairwise[0]
    assert constant.second == "b" and constant.p_value is None and constant.adjusted_p is None
    assert constant.lower == constant.upper == pytest.approx(1.0)
    assert result.pairwise[1].adjusted_p is not None


def test_huynh_feldt_falls_back_to_greenhouse_geisser_when_undefined() -> None:
    assert huynh_feldt_epsilon(0.8, n=2, k=3) == 0.8


def test_huynh_feldt_p_and_partial_eta_squared() -> None:
    matrix = _random_matrix(9, 4, 14)

    result = repeated_measures_anova(matrix)

    f, df1, df2, _ = oracles.anova_rm(matrix)
    expected_hf = huynh_feldt_epsilon(oracles.greenhouse_geisser(matrix), n=9, k=4)
    assert result.p_hf == pytest.approx(
        oracles.f_survival(f, df1 * expected_hf, df2 * expected_hf), rel=1e-6
    )
    assert result.partial_eta_squared == pytest.approx(oracles.partial_eta_squared_rm(matrix))


def test_unequal_run_counts_are_reported() -> None:
    rows = [("c1", "a", 1.0), ("c1", "a", 0.0), ("c1", "b", 1.0), ("c2", "a", 1.0),
            ("c2", "b", 0.0), ("c3", "a", 0.0), ("c3", "b", 1.0)]  # fmt: skip
    runs = ["1", "2", "1", "1", "1", "1", "1"]

    result = analyze_repeated_measures(
        _table(rows, "pass-fail", runs), RepeatedSetup(("model",), None)
    )

    assert result.cells.run_range == (1, 2)
    assert any("from 1 to 2 runs" in note for note in result.notes)
    assert "1 to 2, averaged" in MarkdownRepeatedMeasuresReportWriter().render(result)


def test_the_report_says_not_detected_and_never_same(tmp_path: Path) -> None:
    rows = [(f"q{i}", lvl, float((i + j) % 2)) for i in range(12) for j, lvl in enumerate("abc")]
    table = _table(rows + [("q99", "a", 1.0)], outcome="pass-fail")

    report = MarkdownRepeatedMeasuresReportWriter().render(
        analyze_repeated_measures(table, RepeatedSetup(("model",), None))
    )

    assert "no difference detected" in report
    assert "cases missing a condition: 1" in report
    assert "is not evidence that the levels are the same" in report
    lowered = report.lower().replace("is not evidence that the levels are the same", "")
    for claim in ("are the same", "is the same", "no difference between", "levels are equal"):
        assert claim not in lowered
    assert "equivalent" not in lowered


def test_the_cli_refuses_a_file_factor_with_a_csv(tmp_path: Path) -> None:
    path = tmp_path / "r.csv"
    path.write_text("case_id,model,outcome\nq1,a,1\nq1,b,0\nq2,a,1\nq2,b,1\n", "utf-8")

    code = main(["repeated-measures", "--data", str(path), "--factor", "model",
                 "--file-factor", "model", "--outcome", "pass-fail"])  # fmt: skip

    assert code == 2


def test_the_cli_reads_a_path_that_contains_an_equals_sign(tmp_path: Path) -> None:
    rows = [_row(f"q{i}", p, (i + j) % 3 != 0) for i in range(6) for j, p in enumerate("ab")]
    path = write_export(tmp_path / "run=1.json", rows)

    code = main(["repeated-measures", "--promptfoo", str(path), "--factor", "provider",
                 "--outcome", "pass-fail", "--output", str(tmp_path / "r.md")])  # fmt: skip

    assert code == 0


# --- prompts across --file-factor files (DR-0034 amendment, 2026-12-22) ----------------


def _with_prompt(row: dict[str, object], prompt_id: str, index: int) -> dict[str, object]:
    return {**row, "promptId": prompt_id, "promptIdx": index}


def test_a_prompt_keeps_its_number_across_files_listed_in_another_order(
    tmp_path: Path,
) -> None:
    first = write_export(
        tmp_path / "a.json",
        [_with_prompt(_row("q1", "p", True), "id-guide", 0),
         _with_prompt(_row("q1", "p", False), "id-plain", 1)],
    )  # fmt: skip
    second = write_export(
        tmp_path / "b.json",
        [_with_prompt(_row("q1", "p", False), "id-plain", 0),
         _with_prompt(_row("q1", "p", True), "id-guide", 1)],
    )  # fmt: skip

    table = PromptfooResultsReader().read(
        (("old", first), ("new", second)), "model", ("model", "prompt"), "pass-fail", None
    )

    values = {(o.levels[0], o.levels[1]): o.value for o in table.observations}
    assert values == {
        ("old", "prompt 1"): 1.0,
        ("old", "prompt 2"): 0.0,
        ("new", "prompt 1"): 1.0,
        ("new", "prompt 2"): 0.0,
    }


def test_prompts_without_ids_cannot_be_matched_across_files(tmp_path: Path) -> None:
    rows = [_row("q1", "p", True), _row("q1", "p", False, 1)]
    for row in rows:
        del row["promptId"]
    first = write_export(tmp_path / "a.json", rows)
    second = write_export(tmp_path / "b.json", rows)

    with pytest.raises(ValueError, match="promptId"):
        PromptfooResultsReader().read(
            (("old", first), ("new", second)), "model", ("model", "prompt"), "pass-fail", None
        )


def test_one_export_without_prompt_ids_does_not_refuse_another(tmp_path: Path) -> None:
    old = [_row("q1", "a", True), _row("q2", "a", False)]
    for row in old:
        del row["promptId"]
    first = write_export(tmp_path / "a.json", old)
    second = write_export(
        tmp_path / "b.json",
        [_row("q1", "a", True), _row("q1", "b", False),
         _row("q2", "a", True), _row("q2", "b", True)],
    )  # fmt: skip

    table = PromptfooResultsReader().read(
        (("old", first), ("new", second)), "model", ("model", "provider"), "pass-fail", None
    )
    assert {o.levels for o in table.observations} >= {("new", "a"), ("new", "b")}
