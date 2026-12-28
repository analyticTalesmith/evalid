"""Run-to-run repeatability of one configuration (US-45, DR-0048)."""

import json
import random
from math import ceil, isnan, sqrt
from pathlib import Path
from typing import Any

import pytest

from evalid import cli
from evalid.adapters.markdown_repeatability_report import reading
from evalid.domain.repeatability import CaseRuns, RepeatabilitySetup, RepeatedRuns
from evalid.statistics.paired import percentile
from evalid.statistics.pass_rate import wilson_interval
from evalid.statistics.reliability import icc_table
from evalid.statistics.repeatability import (
    StatisticalRepeatabilityAnalyzer,
    fleiss_kappa,
    one_way,
)
from oracles import chi2_quantile, one_way_mean_squares
from oracles import fleiss_kappa as statsmodels_fleiss_kappa

ROOT = Path(__file__).resolve().parents[1]
INSPECT = ROOT / "examples" / "inspect-ai" / "logs"

# The standard worked example of Fleiss's formula: 10 subjects, 14 raters, 5 categories.
FLEISS_EXAMPLE = [
    [0, 0, 0, 0, 14],
    [0, 2, 6, 4, 2],
    [0, 0, 3, 5, 6],
    [0, 3, 9, 2, 0],
    [2, 2, 8, 1, 1],
    [7, 7, 0, 0, 0],
    [3, 2, 6, 3, 0],
    [2, 5, 3, 2, 2],
    [6, 5, 2, 1, 0],
    [0, 2, 2, 3, 7],
]


@pytest.fixture(autouse=True)
def _no_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


# Fleiss' kappa


def test_fleiss_kappa_matches_the_published_example() -> None:
    assert fleiss_kappa(FLEISS_EXAMPLE) == pytest.approx(0.210, abs=5e-4)
    assert fleiss_kappa(FLEISS_EXAMPLE) == pytest.approx(statsmodels_fleiss_kappa(FLEISS_EXAMPLE))


def test_fleiss_kappa_matches_statsmodels_on_generated_tables() -> None:
    rng = random.Random(7)
    for _ in range(25):
        runs, categories = rng.randint(2, 6), rng.randint(2, 4)
        table: list[list[int]] = []
        for _ in range(rng.randint(5, 40)):
            row = [0] * categories
            for _ in range(runs):
                row[rng.randrange(categories)] += 1
            table.append(row)
        ours = fleiss_kappa(table)
        if ours is None:
            continue
        assert ours == pytest.approx(statsmodels_fleiss_kappa(table), abs=1e-12)


def test_fleiss_kappa_is_undefined_when_every_run_gives_one_outcome() -> None:
    assert fleiss_kappa([[3, 0], [3, 0], [3, 0]]) is None


# One-way ANOVA, ICC(1), within-case SD


def test_balanced_icc1_equals_the_two_way_table_icc11() -> None:
    rng = random.Random(3)
    matrix = [[base + rng.gauss(0, 1) for _ in range(4)] for base in range(20)]
    reference = icc_table(matrix, 0.95)["ICC(1,1)"]
    runs = _numeric_runs({f"c{i}": row for i, row in enumerate(matrix)})
    result = StatisticalRepeatabilityAnalyzer().analyze(runs, RepeatabilitySetup())
    assert result.numeric is not None
    assert result.numeric.icc == pytest.approx(reference.estimate)
    assert result.numeric.icc_lower == pytest.approx(reference.lower)
    assert result.numeric.icc_upper == pytest.approx(reference.upper)
    assert result.numeric.n0 == pytest.approx(4)


def test_unbalanced_mean_squares_match_an_independent_computation() -> None:
    rng = random.Random(11)
    groups = [[rng.gauss(mu, 2) for _ in range(rng.randint(1, 6))] for mu in range(15)]
    fit = one_way(groups)
    between, within, df, n0 = one_way_mean_squares(groups)
    assert fit.between_ms == pytest.approx(between)
    assert fit.within_ms == pytest.approx(within)
    assert fit.within_df == df
    assert fit.n0 == pytest.approx(n0)


def test_within_sd_interval_coefficient_and_runs_needed() -> None:
    rng = random.Random(5)
    data = {f"c{i}": [i + rng.gauss(0, 0.5) for _ in range(3)] for i in range(25)}
    setup = RepeatabilitySetup(target_se=0.1)
    result = StatisticalRepeatabilityAnalyzer().analyze(_numeric_runs(data), setup)
    numeric = result.numeric
    assert numeric is not None
    df = numeric.within_df
    assert df == 25 * 2
    ms = numeric.within_sd**2
    assert numeric.within_sd_lower == pytest.approx(sqrt(df * ms / chi2_quantile(0.975, df)))
    assert numeric.within_sd_upper == pytest.approx(sqrt(df * ms / chi2_quantile(0.025, df)))
    assert numeric.coefficient == pytest.approx(1.96 * sqrt(2) * numeric.within_sd)
    assert numeric.coefficient_upper == pytest.approx(1.96 * sqrt(2) * numeric.within_sd_upper)
    assert numeric.runs_needed == ceil((numeric.within_sd / 0.1) ** 2)
    assert numeric.runs_needed_upper == ceil((numeric.within_sd_upper / 0.1) ** 2)


def test_a_metric_that_never_varies_between_runs() -> None:
    data = {f"c{i}": [float(i)] * 3 for i in range(10)}
    result = StatisticalRepeatabilityAnalyzer().analyze(_numeric_runs(data), RepeatabilitySetup())
    assert result.numeric is not None
    assert result.numeric.within_sd == 0
    assert result.numeric.icc == 1
    assert any("did not vary" in note for note in result.notes)


# Nominal outcomes


def test_nominal_share_kappa_and_unstable_cases() -> None:
    labels = {"a": ("pass",) * 3, "b": ("pass", "fail", "pass"), "c": ("fail",) * 3}
    labels |= {f"s{i}": ("pass",) * 3 for i in range(7)}
    labels |= {"e": ("pass", "error", "pass")}
    result = StatisticalRepeatabilityAnalyzer().analyze(_nominal_runs(labels), RepeatabilitySetup())
    nominal = result.nominal
    assert nominal is not None
    assert nominal.runs_per_case == 3
    assert nominal.all_agree.successes == 9
    assert nominal.all_agree.trials == 11
    table = [[run.count(c) for c in ("error", "fail", "pass")] for run in labels.values()]
    assert nominal.kappa == pytest.approx(statsmodels_fleiss_kappa(table))
    kappa, lower, upper = nominal.kappa, nominal.kappa_lower, nominal.kappa_upper
    assert kappa is not None and lower is not None and upper is not None
    assert lower <= kappa <= upper
    assert [u.case_id for u in nominal.unstable] == ["b", "e"]
    assert dict((c.label, c.count) for c in nominal.unstable[0].counts) == {"pass": 2, "fail": 1}


def test_the_bootstrap_is_seeded() -> None:
    rng = random.Random(4)
    labels = {
        f"c{i}": tuple(rng.choice(("pass", "pass", "fail")) for _ in range(3)) for i in range(30)
    }
    first = StatisticalRepeatabilityAnalyzer().analyze(_nominal_runs(labels), RepeatabilitySetup())
    again = StatisticalRepeatabilityAnalyzer().analyze(_nominal_runs(labels), RepeatabilitySetup())
    other = StatisticalRepeatabilityAnalyzer().analyze(
        _nominal_runs(labels), RepeatabilitySetup(seed=1)
    )
    assert first.nominal == again.nominal
    assert first.nominal is not None and other.nominal is not None
    assert first.nominal.kappa_lower != other.nominal.kappa_lower


def test_extreme_base_rates_add_the_kappa_note() -> None:
    labels = {f"c{i}": ("pass",) * 3 for i in range(40)} | {"x": ("pass", "fail", "pass")}
    result = StatisticalRepeatabilityAnalyzer().analyze(_nominal_runs(labels), RepeatabilitySetup())
    assert any("extreme" in note for note in result.notes)


def test_every_run_identical_gives_no_kappa() -> None:
    labels = {f"c{i}": ("pass",) * 2 for i in range(10)}
    result = StatisticalRepeatabilityAnalyzer().analyze(_nominal_runs(labels), RepeatabilitySetup())
    assert result.nominal is not None
    assert result.nominal.kappa is None
    assert result.nominal.all_agree.estimate == 1


def test_refusals() -> None:
    analyzer = StatisticalRepeatabilityAnalyzer()
    with pytest.raises(ValueError, match="needs repeated runs"):
        analyzer.analyze(_nominal_runs({"a": ("pass",), "b": ("fail",)}), RepeatabilitySetup())
    with pytest.raises(ValueError, match="needs repeated runs"):
        analyzer.analyze(_numeric_runs({"a": [1.0], "b": [2.0]}), RepeatabilitySetup())
    uneven = {"a": ("pass", "pass"), "b": ("pass", "fail", "pass"), "c": ("fail", "fail")}
    with pytest.raises(ValueError, match="2 runs: 2 cases; 3 runs: 1 case"):
        analyzer.analyze(_nominal_runs(uneven), RepeatabilitySetup())
    with pytest.raises(ValueError, match="at least 2 cases with 2 or more runs"):
        analyzer.analyze(_numeric_runs({"a": [1.0, 2.0], "b": [3.0]}), RepeatabilitySetup())


# Command line


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any], str]:
    try:
        code = cli.main([*argv, "--json", "-"])
    except SystemExit as exit_:
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, json.loads(out) if out.strip() else {}, err


def _jsonl(path: Path, rows: list[dict[str, object]]) -> Path:
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    return path


def test_repeatability_of_outcomes_from_a_jsonl_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows: list[dict[str, object]] = []
    for i in range(12):
        for run in range(3):
            outcome = "fail" if i == 4 and run == 1 else "error" if i == 7 and run == 2 else "pass"
            rows.append({"case_id": f"case-{i:02}", "outcome": outcome, "prompt": "SECRET"})
    path = _jsonl(tmp_path / "runs.jsonl", rows)
    report = tmp_path / "r.md"
    code, data, err = _run(["repeatability", "--run", str(path), "--output", str(report)], capsys)
    assert code == 0, err
    assert data["verdict"] is None
    assert data["readings"][0]["reading"] == "described"
    nominal = data["result"]["nominal"]
    assert nominal["runs_per_case"] == 3
    assert [case["case_id"] for case in nominal["unstable"]] == ["case-04", "case-07"]
    text = report.read_text(encoding="utf-8")
    assert "case-04" in text and "3 runs" in text
    assert "SECRET" not in text + json.dumps(data)


def test_repeatability_of_a_score_with_errors_left_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rng = random.Random(2)
    rows: list[dict[str, object]] = []
    for i in range(20):
        for run in range(3):
            if i == 3 and run == 0:
                rows.append({"case_id": f"c{i}", "outcome": "error"})
            else:
                rows.append({"case_id": f"c{i}", "outcome": "pass", "score": i + rng.random()})
    path = _jsonl(tmp_path / "runs.jsonl", rows)
    argv = ["repeatability", "--run", str(path), "--metric", "score", "--target-se", "0.1"]
    code, data, err = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 0, err
    numeric = data["result"]["numeric"]
    assert numeric["values"] == 59
    assert numeric["runs_needed"] >= 1
    assert ["error rows", 1] in data["result"]["left_out"]


def test_repeatability_reads_inspect_epochs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["repeatability", "--run", str(INSPECT / "epochs-v1.json"), "--scorer", "match"]
    code, data, err = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 0, err
    nominal = data["result"]["nominal"]
    assert nominal["runs_per_case"] == 2
    assert nominal["all_agree"]["estimate"] == 1  # the mock model answers each case the same
    assert nominal["kappa"] == pytest.approx(1)


def test_one_run_per_case_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    argv = ["repeatability", "--run", str(INSPECT / "v1.json"), "--scorer", "match"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 2
    assert "needs repeated runs" in data["error"]["message"]


def test_repeatability_from_a_csv(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    csv = tmp_path / "runs.csv"
    rows = ["case_id,value"] + [f"c{i},{label}" for i in range(10) for label in ("x", "x", "y")]
    csv.write_text("\ufeff" + "\r\n".join(rows) + "\r\n", encoding="utf-8", newline="")
    argv = ["repeatability", "--data", str(csv), "--scale", "nominal"]
    code, data, err = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 0, err
    assert data["result"]["nominal"]["all_agree"]["successes"] == 0
    argv = ["repeatability", "--data", str(csv), "--scale", "numeric"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 2
    assert "line 2" in data["error"]["message"]


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--data", "{csv}"], "--scale"),
        (["--run", "{run}", "--scale", "numeric"], "--scale"),
        (["--run", "{run}", "--data", "{csv}"], "not both"),
        (["--data", "{csv}", "--scale", "numeric", "--scorer", "m"], "--scorer"),
        (["--run", "{run}", "--target-se", "0.1"], "--target-se"),
        (["--run", "{run}", "--target-se", "-1", "--metric", "score"], "--target-se"),
    ],
)
def test_option_combinations_are_checked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str], message: str
) -> None:
    csv = tmp_path / "r.csv"
    csv.write_text("case_id,value\na,1\na,2\nb,3\nb,4\n", encoding="utf-8")
    run = _jsonl(tmp_path / "r.jsonl", [{"case_id": "a", "outcome": "pass", "score": 1}] * 2)
    filled = [part.format(csv=csv, run=run) for part in argv]
    code, data, _ = _run(["repeatability", *filled, "--output", str(tmp_path / "out.md")], capsys)
    assert code == 2
    assert message in data["error"]["message"]


# Review fixes: exact zeros, overflow, wording and diagnostics


def test_identical_values_everywhere_have_no_variance() -> None:
    result = StatisticalRepeatabilityAnalyzer().analyze(
        _numeric_runs({"a": [0.1] * 3, "b": [0.1] * 3, "c": [0.1] * 3}), RepeatabilitySetup()
    )
    numeric = result.numeric
    assert numeric is not None
    assert numeric.within_sd == 0 and numeric.between_ms == 0
    assert numeric.icc is None
    assert any("did not vary" in note for note in result.notes)


def test_small_real_variation_is_not_mistaken_for_noise() -> None:
    fit = one_way([[1e7, 1e7], [2e9, 2e9], [0.0, 0.00001]])
    assert fit.within_ms > 0


def test_values_too_large_to_square_are_refused() -> None:
    with pytest.raises(ValueError, match="too large"):
        StatisticalRepeatabilityAnalyzer().analyze(
            _numeric_runs({"a": [1e200, 2e200], "b": [3e200, 4e200]}), RepeatabilitySetup()
        )


def test_a_two_valued_metric_is_pointed_to_the_outcome_scale() -> None:
    rng = random.Random(5)
    data = {f"c{i}": [float(rng.random() < 0.7) for _ in range(5)] for i in range(40)}
    result = StatisticalRepeatabilityAnalyzer().analyze(_numeric_runs(data), RepeatabilitySetup())
    assert any("only two values" in warning for warning in result.warnings)


def test_the_observed_share_of_pairs_inside_the_coefficient_is_reported() -> None:
    data = {"a": [1.0, 2.0, 3.0], "b": [5.0, 5.0, 9.0]}
    numeric = (
        StatisticalRepeatabilityAnalyzer()
        .analyze(_numeric_runs(data), RepeatabilitySetup())
        .numeric
    )
    assert numeric is not None
    pairs = [abs(x - y) for v in data.values() for i, x in enumerate(v) for y in v[i + 1 :]]
    inside = sum(1 for d in pairs if d < numeric.coefficient)
    assert (numeric.pairs_inside, numeric.pairs) == (inside, len(pairs))


def test_one_case_dominating_the_run_to_run_spread_is_warned_about() -> None:
    rng = random.Random(6)
    data = {f"c{i}": [100 + rng.gauss(0, 1) for _ in range(5)] for i in range(30)}
    data["c0"] = [9500.0, 9510.0, 9520.0, 9530.0, 60.0]  # warm-up on the first case
    result = StatisticalRepeatabilityAnalyzer().analyze(_numeric_runs(data), RepeatabilitySetup())
    numeric = result.numeric
    assert numeric is not None and numeric.largest_case == "c0"
    assert numeric.largest_share > 0.99
    assert any("c0" in warning and "warm-up" in warning for warning in result.warnings)


def test_the_bootstrap_matches_an_independent_resample_loop() -> None:
    rng = random.Random(7)
    labels = {f"c{i}": tuple(rng.choice("ppf") for _ in range(4)) for i in range(25)}
    setup = RepeatabilitySetup(bootstrap_iterations=400, seed=3)
    nominal = StatisticalRepeatabilityAnalyzer().analyze(_nominal_runs(labels), setup).nominal
    assert nominal is not None
    categories = sorted({label for case in labels.values() for label in case})
    table = [[case.count(c) for c in categories] for case in labels.values()]
    draws = random.Random(3)
    samples: list[float] = []
    for _ in range(400):
        chosen = [table[draws.randrange(len(table))] for _ in table]
        value = statsmodels_fleiss_kappa(chosen)
        if not isnan(value):  # statsmodels gives NaN where kappa is undefined
            samples.append(value)
    samples.sort()
    assert nominal.kappa_lower == pytest.approx(percentile(samples, 0.025))
    assert nominal.kappa_upper == pytest.approx(percentile(samples, 0.975))


def test_too_many_undefined_resamples_give_no_interval() -> None:
    labels = {f"c{i}": ("pass",) * 3 for i in range(19)} | {"odd": ("pass", "pass", "fail")}
    result = StatisticalRepeatabilityAnalyzer().analyze(_nominal_runs(labels), RepeatabilitySetup())
    nominal = result.nominal
    assert nominal is not None and nominal.kappa is not None
    assert nominal.kappa_lower is None
    assert any("No interval for kappa" in note for note in result.notes)


def test_the_agreement_interval_is_wilsons() -> None:
    labels = {f"c{i}": ("p", "p") if i % 3 else ("p", "f") for i in range(30)}
    nominal = (
        StatisticalRepeatabilityAnalyzer()
        .analyze(_nominal_runs(labels), RepeatabilitySetup())
        .nominal
    )
    assert nominal is not None
    assert nominal.all_agree == wilson_interval(20, 30, 0.95)


def _reading(runs: RepeatedRuns) -> str:
    result = StatisticalRepeatabilityAnalyzer().analyze(runs, RepeatabilitySetup())
    text = reading(result)
    return " ".join((text.headline, text.means))


def test_the_reading_when_every_case_agrees() -> None:
    text = _reading(_nominal_runs({"a": ("pass",) * 3, "b": ("fail",) * 3, "c": ("pass",) * 3}))
    assert "by chance" not in text
    assert "every case" in text.lower()


def test_the_reading_for_labels_does_not_speak_of_passing() -> None:
    runs = _nominal_runs({f"c{i}": ("x", "y") if i % 2 else ("x", "x") for i in range(10)})
    labelled = RepeatedRuns("t", "value", "nominal", runs.cases, ())
    text = _reading(labelled)
    assert "pass" not in text and "compare --repeated" not in text


def test_a_label_named_error_is_not_an_errored_run() -> None:
    runs = _nominal_runs({f"c{i}": ("error", "ok") if i % 2 else ("ok", "ok") for i in range(10)})
    labelled = RepeatedRuns("t", "value", "nominal", runs.cases, ())
    result = StatisticalRepeatabilityAnalyzer().analyze(labelled, RepeatabilitySetup())
    assert not any("errored" in note for note in result.notes)


def test_the_numeric_reading_states_its_assumption_and_handles_no_variation() -> None:
    text = _reading(_numeric_runs({"a": [1.0, 2.0, 1.5], "b": [4.0, 4.5, 3.0]}))
    assert "roughly normal" in text
    text = _reading(_numeric_runs({"a": [1.0, 1.0], "b": [2.0, 2.0]}))
    assert "less than 0" not in text and "never differed" in text


def test_numeric_csv_repeatability(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    csv = tmp_path / "runs.csv"
    rows = ["case_id,value"] + [f"c{i},{i + j * 0.1}" for i in range(6) for j in range(3)]
    csv.write_text("\n".join(rows) + "\n", encoding="utf-8")
    argv = ["repeatability", "--data", str(csv), "--scale", "numeric", "--target-se", "0.05"]
    code, data, err = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 0, err
    assert data["result"]["numeric"]["within_sd"] == pytest.approx(0.1)


def test_a_run_without_the_metric_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = _jsonl(tmp_path / "r.jsonl", [{"case_id": c, "outcome": "pass"} for c in "aabb"])
    argv = ["repeatability", "--run", str(run), "--metric", "score"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 2
    assert "no usable score" in data["error"]["message"]


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--run", "{run}", "--confidence", "1.5"], "--confidence"),
        (["--run", "{run}", "--confidence", "nan"], "--confidence"),
        (["--data", "{csv}", "--scale", "numeric", "--confidence", "0"], "--confidence"),
        (["--data", "{csv}", "--scale", "nominal", "--target-se", "1"], "--target-se"),
        (["--run", "{run}", "--metric", "bogus"], "--metric"),
        (["--run", "{run}", "--bootstrap-iterations", "0"], "--bootstrap-iterations"),
    ],
)
def test_more_option_checks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], argv: list[str], message: str
) -> None:
    test_option_combinations_are_checked(tmp_path, capsys, argv, message)


def test_values_too_large_are_refused_from_a_csv(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv = tmp_path / "huge.csv"
    csv.write_text("case_id,value\na,1e200\na,2e200\nb,3e200\nb,4e200\n", encoding="utf-8")
    argv = ["repeatability", "--data", str(csv), "--scale", "numeric"]
    code, data, _ = _run([*argv, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 2
    assert "too large" in data["error"]["message"]


# Helpers


def _numeric_runs(data: dict[str, list[float]]) -> RepeatedRuns:
    cases = tuple(CaseRuns(case, values=tuple(values)) for case, values in data.items())
    return RepeatedRuns("test", "score", "numeric", cases, ())


def _nominal_runs(data: dict[str, tuple[str, ...]]) -> RepeatedRuns:
    cases = tuple(CaseRuns(case, labels=labels) for case, labels in data.items())
    return RepeatedRuns("test", "outcome", "nominal", cases, ())


@pytest.mark.parametrize("option", [["--bootstrap-iterations", "500"], ["--seed", "7"]])
@pytest.mark.parametrize("source", ["data", "run"])
def test_bootstrap_options_are_refused_for_numeric_values(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], option: list[str], source: str
) -> None:
    if source == "data":
        csv = tmp_path / "runs.csv"
        rows = ["case_id,value"] + [f"c{i},{i + j * 0.1}" for i in range(6) for j in range(3)]
        csv.write_text("\n".join(rows) + "\n", encoding="utf-8")
        argv = ["repeatability", "--data", str(csv), "--scale", "numeric"]
    else:
        records: list[dict[str, object]] = [
            {"case_id": c, "outcome": "pass", "score": 0.5} for c in "aabb"
        ]
        argv = ["repeatability", "--run", str(_jsonl(tmp_path / "r.jsonl", records))]
        argv += ["--metric", "score"]
    code, data, _ = _run([*argv, *option, "--output", str(tmp_path / "r.md")], capsys)
    assert code == 2
    assert option[0] in data["error"]["message"]


def test_bootstrap_options_still_apply_to_outcomes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [{"case_id": c, "outcome": o} for c, o in zip("aabbcc", "ppffpf", strict=True)]
    runs: list[dict[str, object]] = [
        {**r, "outcome": "pass" if r["outcome"] == "p" else "fail"} for r in rows
    ]
    argv = ["repeatability", "--run", str(_jsonl(tmp_path / "r.jsonl", runs))]
    argv += ["--bootstrap-iterations", "200", "--seed", "3", "--output", str(tmp_path / "r.md")]
    code, _, err = _run(argv, capsys)
    assert code == 0, err
