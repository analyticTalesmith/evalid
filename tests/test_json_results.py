"""`--json` results: the versioned envelope, verdict words and strict JSON (DR-0044)."""

import json
import math
from pathlib import Path

import pytest

from evalid import cli
from evalid.adapters.json_results import to_jsonable

ROOT = Path(__file__).resolve().parents[1]
GETTING_STARTED = ROOT / "examples" / "getting-started"
MEANS = ROOT / "examples" / "means"
VERDICTS = {"improved", "equivalent", "not_worse", "worse", "inconclusive", None}
TOP_LEVEL = {
    "schema",
    "evalid_version",
    "command",
    "exit_code",
    "verdict",
    "warnings",
    "readings",
    "result",
}


@pytest.fixture(autouse=True)
def _no_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gate runs here must not append to a real CI step's outputs or summary."""
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, str, str]:
    try:
        code = cli.main(argv)
    except SystemExit as exit_:  # a refused command line exits as argparse does
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, out, err


def _compare(tmp_path: Path, *extra: str) -> list[str]:
    return [
        "compare",
        "--baseline",
        str(GETTING_STARTED / "results-v1.json"),
        "--candidate",
        str(GETTING_STARTED / "results-v2.json"),
        "--output",
        str(tmp_path / "compare.md"),
        *extra,
    ]


def test_compare_writes_the_envelope_to_a_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "compare.json"
    code, out, _ = _run(_compare(tmp_path, "--json", str(target)), capsys)
    assert code == 0
    assert "Verdict: improved" in out
    data = json.loads(target.read_text(encoding="utf-8"))
    assert set(data) == TOP_LEVEL
    assert data["schema"] == "evalid.result.v2"
    assert data["command"] == "compare"
    assert data["exit_code"] == 0
    assert data["verdict"] == "improved"
    difference = data["result"]["pass_rate_difference_interval"]
    assert difference["estimate"] == pytest.approx(14 / 60)
    assert data["result"]["paired_count"] == 60


def test_json_to_stdout_keeps_stdout_parseable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(_compare(tmp_path, "--json", "-"), capsys)
    assert code == 0
    data = json.loads(out)
    assert data["verdict"] == "improved"
    assert "Verdict: improved" in err


def test_a_margin_decision_reads_equivalent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    same = str(GETTING_STARTED / "results-v2.json")
    argv = ["compare", "--baseline", same, "--candidate", same, "--margin", "0.1"]
    argv += ["--output", str(tmp_path / "c.md"), "--json", "-"]
    code, out, _ = _run(argv, capsys)
    assert code == 0
    data = json.loads(out)
    assert data["result"]["decision"]["verdict"] == "equivalent"
    assert data["verdict"] == "equivalent"


def test_means_verdict_comes_from_the_report_reading(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["means", "--baseline", str(MEANS / "baseline.json")]
    argv += ["--candidate", str(MEANS / "candidate.json"), "--metric", "score"]
    argv += ["--output", str(tmp_path / "m.md"), "--json", "-"]
    code, out, _ = _run(argv, capsys)
    assert code == 0
    data = json.loads(out)
    assert data["command"] == "means"
    assert data["verdict"] in VERDICTS
    assert len(data["readings"]) == 1
    reading = data["readings"][0]
    assert set(reading) == {"reading", "headline", "means", "does_not_mean"}
    report = (tmp_path / "m.md").read_text(encoding="utf-8")
    assert reading["headline"] in report
    assert set(data["result"]) >= {"metric", "difference", "lower", "upper", "p_value", "groups"}


def test_a_refused_input_still_writes_the_envelope(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["compare", "--baseline", str(tmp_path / "missing.json")]
    argv += ["--candidate", str(tmp_path / "missing.json"), "--json", "-"]
    argv += ["--output", str(tmp_path / "c.md")]
    code, out, err = _run(argv, capsys)
    assert code == 2
    data = json.loads(out)
    assert data["exit_code"] == 2
    assert data["verdict"] is None
    assert data["error"]["kind"] == "refused_input"
    assert "result" not in data
    assert "evalid:" in err


def test_the_json_holds_no_prompt_or_output_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, out, _ = _run(_compare(tmp_path, "--json", "-"), capsys)
    assert "You billed me" not in out
    assert "Route this support ticket" not in out
    assert '"ticket-' in out


def test_non_finite_numbers_become_null() -> None:
    assert to_jsonable({"a": math.inf, "b": -math.inf, "c": math.nan, "d": 1.5}) == {
        "a": None,
        "b": None,
        "c": None,
        "d": 1.5,
    }
    json.dumps(to_jsonable((math.inf, Path("x"))), allow_nan=False)


def test_every_analysis_command_accepts_json() -> None:
    leaves = cli.command_parsers(cli.build_parser())
    without = {
        name for name, parser in leaves.items() if "--json" not in parser._option_string_actions
    }  # noqa: SLF001
    assert without == {
        "run",
        "label",
        "mcp",
        "badge",
        "comment",
        "baseline accept",
        "review prepare",
        "review runs",
    }


def test_json_never_replaces_an_input(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    baseline = tmp_path / "baseline.json"
    baseline.write_bytes((GETTING_STARTED / "results-v1.json").read_bytes())
    before = baseline.read_bytes()
    argv = ["compare", "--baseline", str(baseline)]
    argv += ["--candidate", str(GETTING_STARTED / "results-v2.json")]
    argv += ["--output", str(tmp_path / "c.md"), "--json", str(baseline)]
    code, _, err = _run(argv, capsys)
    assert code == 2
    assert "--json" in err
    assert baseline.read_bytes() == before


def test_json_and_report_paths_must_differ(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = _run(_compare(tmp_path, "--json", str(tmp_path / "compare.md")), capsys)
    assert code == 2
    assert "--json" in err


def test_gate_json_never_replaces_the_gates_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".git").mkdir()
    for name in ("results-v1.json", "results-v2.json"):
        (tmp_path / name).write_bytes((GETTING_STARTED / name).read_bytes())
    config = tmp_path / "eval-gate.toml"
    config.write_text(
        'name = "t"\n[gate]\nbaseline = "results-v1.json"\ncandidate = "results-v2.json"\n'
        'margin = 0.05\nreport = "out/report.md"\nsummary = "out/summary.json"\n',
        encoding="utf-8",
    )
    before = (tmp_path / "results-v1.json").read_bytes()
    target = str(tmp_path / "results-v1.json")
    code, _, err = _run(["gate", "--config", str(config), "--json", target], capsys)
    assert code == 2
    assert "gate's baseline" in err
    assert (tmp_path / "results-v1.json").read_bytes() == before
    code, out, _ = _run(["gate", "--config", str(config), "--json", "-"], capsys)
    assert code == 0
    data = json.loads(out)
    assert data["command"] == "gate"
    assert data["verdict"] == "improved"


def _example_commands() -> list[list[str]]:
    import shlex

    commands: list[list[str]] = []
    for readme in sorted((ROOT / "examples").glob("*/README.md")):
        for line in readme.read_text(encoding="utf-8").splitlines():
            if line.startswith("uv run evalid ") and "<" not in line:
                argv = shlex.split(line)[3:]
                # holdout commands change their manifest; test_holdout runs the example on a copy
                if argv[0] not in ("run", "label", "holdout"):
                    commands.append(argv)
    return commands


@pytest.mark.parametrize("argv", _example_commands(), ids=lambda argv: " ".join(argv[:2]))
def test_every_example_command_writes_strict_json(
    argv: list[str],
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(ROOT)
    leaves = cli.command_parsers(cli.build_parser())
    leaf = next(
        parser for name, parser in leaves.items() if argv[: len(name.split())] == name.split()
    )
    argv = list(argv)
    if "--output" in leaf._option_string_actions:  # noqa: SLF001
        if "--output" in argv:
            argv[argv.index("--output") + 1] = str(tmp_path / "report.md")
        else:
            argv += ["--output", str(tmp_path / "report.md")]
    code, out, _ = _run([*argv, "--json", "-"], capsys)
    data = json.loads(out)
    assert data["exit_code"] == code
    assert data["verdict"] in VERDICTS
    if code in (0, 1):
        assert "result" in data


def test_v2_result_fields_are_pinned(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Within evalid.result.v2 fields are only added (DR-0044): a removal or rename fails here."""
    _, out, _ = _run(_compare(tmp_path, "--json", "-"), capsys)
    compare = set(json.loads(out)["result"])
    assert compare >= {
        "baseline", "candidate", "paired_count", "excluded_error_pairs", "mcnemar",
        "pass_rate_difference_interval", "decision", "candidate_failure_bound",
        "score_interval", "score_unavailable_reason", "repeats", "drilldown",
    }  # fmt: skip
    argv = ["means", "--baseline", str(MEANS / "baseline.json")]
    argv += ["--candidate", str(MEANS / "candidate.json"), "--metric", "score"]
    _, out, _ = _run([*argv, "--output", str(tmp_path / "m.md"), "--json", "-"], capsys)
    means = set(json.loads(out)["result"])
    assert means >= {
        "metric", "groups", "units", "difference", "lower", "upper", "statistic", "df",
        "p_value", "hedges_g", "g_lower", "g_upper", "setup", "method", "warnings", "left_out",
    }  # fmt: skip


def test_json_to_a_cp1252_pipe_is_whole_ascii_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows pipes default to cp1252, which cannot hold η²; the JSON escapes it instead."""
    import io

    raw = io.BytesIO()
    pipe = io.TextIOWrapper(raw, encoding="cp1252", newline="")
    monkeypatch.setattr("sys.stdout", pipe)
    argv = ["anova", "--data", str(ROOT / "examples" / "anova" / "scores.csv")]
    for group in ("baseline", "friendly", "structured", "terse"):
        argv += ["--group", group]
    argv += ["--metric", "quality score", "--output", str(tmp_path / "a.md"), "--json", "-"]
    assert cli.main(argv) == 0
    pipe.flush()
    data = json.loads(raw.getvalue().decode("ascii"))
    assert "η²" in json.dumps(data["readings"], ensure_ascii=False)


def test_verdict_words_by_command_family(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Null means no directional comparison, whatever the data (DR-0044)."""
    anova = ["anova", "--data", str(ROOT / "examples" / "anova" / "scores.csv")]
    for group in ("baseline", "friendly", "structured", "terse"):
        anova += ["--group", group]
    categorical = ["categorical", "--data", str(ROOT / "examples" / "categorical" / "tickets.csv")]
    for group in ("baseline", "terse", "friendly"):
        categorical += ["--group", group]
    pilot = ["categorical", "--data", str(ROOT / "examples" / "categorical" / "pilot.csv")]
    pilot += ["--group", "baseline", "--group", "terse"]
    undirected = ["means", "--data", str(MEANS / "ratings.csv"), "--group", "new-users"]
    undirected += ["--group", "returning-users", "--design", "independent"]
    directed = ["means", "--baseline", str(MEANS / "baseline.json")]
    directed += ["--candidate", str(MEANS / "candidate.json"), "--metric", "score"]
    expected: list[tuple[list[str], str | None]] = [
        (anova, None),
        (categorical, None),
        (pilot, None),
        (undirected, None),
        (directed, "improved"),
    ]
    for argv, verdict in expected:
        code, out, _ = _run([*argv, "--output", str(tmp_path / "r.md"), "--json", "-"], capsys)
        assert code == 0, argv
        assert json.loads(out)["verdict"] == verdict, argv


def test_classification_compare_verdict_follows_its_margin_decision() -> None:
    from dataclasses import replace

    from evalid.adapters.json_results import verdict_for
    from evalid.composition import create_classification_comparison_service
    from evalid.domain.classification import ClassificationDesign

    example = ROOT / "examples" / "getting-started"
    design = ClassificationDesign(
        "multiclass", ("billing", "technical", "account", "shipping"), None, None, None
    )
    result = create_classification_comparison_service().compare(
        example / "results-v1.json", example / "results-v2.json", design
    )
    split = replace(result, decision=replace(result.decision, verdict="regressed"))
    assert verdict_for(split, []) == "worse"
    assert verdict_for(result, []) == "improved"


def test_a_missing_json_folder_is_created(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "new" / "deeper" / "c.json"
    code, _, _ = _run(_compare(tmp_path, "--json", str(target)), capsys)
    assert code == 0
    assert json.loads(target.read_text(encoding="utf-8"))["verdict"] == "improved"


def test_a_folder_as_json_target_is_refused_before_running(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(_compare(tmp_path, "--json", str(tmp_path)), capsys)
    assert code == 2
    assert "folder" in err
    assert "Verdict" not in out + err
    assert not (tmp_path / "compare.md").exists()


def test_a_usage_error_still_writes_the_envelope(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, err = _run(_compare(tmp_path, "--margin", "abc", "--json", "-"), capsys)
    assert code == 2
    assert "usage:" in err
    data = json.loads(out)
    assert data["error"]["kind"] == "usage_error"
    assert data["command"] == "compare"


def test_a_usage_error_replaces_only_an_earlier_envelope(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    earlier = tmp_path / "earlier.json"
    _run(_compare(tmp_path, "--json", str(earlier)), capsys)
    assert json.loads(earlier.read_text(encoding="utf-8"))["verdict"] == "improved"
    _run(_compare(tmp_path, "--margin", "abc", "--json", str(earlier)), capsys)
    assert json.loads(earlier.read_text(encoding="utf-8"))["error"]["kind"] == "usage_error"
    other = tmp_path / "notes.json"
    other.write_text('{"mine": true}', encoding="utf-8")
    _run(_compare(tmp_path, "--margin", "abc", "--json", str(other)), capsys)
    assert other.read_text(encoding="utf-8") == '{"mine": true}'


def test_json_may_not_be_a_symlink(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    victim = tmp_path / "victim.txt"
    victim.write_text("keep me", encoding="utf-8")
    link = tmp_path / "out.json"
    try:
        link.symlink_to(victim)
    except OSError:
        pytest.skip("Creating symlinks needs extra rights on this system.")
    code, _, _ = _run(_compare(tmp_path, "--json", str(link)), capsys)
    assert code == 2
    assert victim.read_text(encoding="utf-8") == "keep me"


def test_gate_json_never_replaces_the_ci_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".git").mkdir()
    for name in ("results-v1.json", "results-v2.json"):
        (tmp_path / name).write_bytes((GETTING_STARTED / name).read_bytes())
    config = tmp_path / "eval-gate.toml"
    config.write_text(
        'name = "t"\n[gate]\nbaseline = "results-v1.json"\ncandidate = "results-v2.json"\n'
        'margin = 0.05\nreport = "out/report.md"\nsummary = "out/summary.json"\n',
        encoding="utf-8",
    )
    summary = tmp_path / "step-summary.md"
    summary.write_text("earlier steps\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    code, _, err = _run(["gate", "--config", str(config), "--json", str(summary)], capsys)
    assert code == 2
    assert "GITHUB_STEP_SUMMARY" in err
    assert summary.read_text(encoding="utf-8") == "earlier steps\n"
