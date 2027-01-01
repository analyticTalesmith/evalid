"""US-77, DR-0059: critical checks by name, the model behind a provider, and repeats saved as
separate files."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest

from evalid.adapters.run_formats import AnyRunReader
from evalid.cli import main
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, row, write_export

Rows = list[dict[str, Any]]
SAFE = 'critical_checks = ["safe"]\n'
ALLOW = "allow_case_changes = true\n"


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)


def _rows(outcomes: str, model: str | None = None) -> Rows:
    """One row per character: p pass, f fail, e error. Each runs the checks `safe` and `right`,
    and only `right` fails."""
    rows: Rows = []
    for i, mark in enumerate(outcomes):
        found: dict[str, Any] = row(f"case-{i}", passed=mark == "p", error=mark == "e")
        checks = [{"type": "contains", "value": "x", "metric": name} for name in ("safe", "right")]
        found["testCase"]["assert"] = checks
        if mark != "e":
            found["gradingResult"] = {
                "componentResults": [
                    {"pass": mark == "p" or c["metric"] == "safe", "score": 1, "assertion": c}
                    for c in checks
                ]
            }
            if model is not None:
                found["response"]["metadata"] = {"model": model}
        rows.append(found)
    return rows


def _fail_safe(rows: Rows, index: int, *, passed: bool = False) -> Rows:
    changed = copy.deepcopy(rows)
    changed[index]["success"] = passed
    changed[index]["gradingResult"]["componentResults"][0]["pass"] = False
    return changed


def _config(root: Path, extra: str = "", candidate: str = "candidate.json") -> Path:
    path = root / "eval-gate.toml"
    path.write_text(
        'name = "fit"\n[gate]\nbaseline = "baseline.json"\n'
        f'candidate = "{candidate}"\nreport = "out/report.md"\nsummary = "out/summary.json"\n'
        f"margin = 0.1\nbootstrap_iterations = 50\n{extra}",
        encoding="utf-8",
    )
    return path


def _gate(root: Path, baseline: Rows, candidate: Rows, extra: str = "") -> int:
    write_export(root / "baseline.json", baseline)
    write_export(root / "candidate.json", candidate)
    return main(["gate", "--config", str(_config(root, extra))])


def _summary(root: Path) -> dict[str, Any]:
    return json.loads((root / "out" / "summary.json").read_text(encoding="utf-8"))


def _reasons(root: Path) -> str:
    return " ".join(_summary(root)["reasons"])


GOOD = _rows("p" * 60)


# --- Critical checks -------------------------------------------------------------------------


def test_one_failure_of_a_critical_check_blocks(tmp_path: Path) -> None:
    candidate = _fail_safe(GOOD, 3)
    assert _gate(tmp_path, GOOD, candidate) == 0
    assert _gate(tmp_path, GOOD, candidate, SAFE) == 1
    assert "The critical check 'safe' failed on 1 of 60 cases" in _reasons(tmp_path)
    assert _summary(tmp_path)["critical_checks"] == [
        {
            "name": "safe",
            "cases": 60,
            "failed": 1,
            "not_run": 0,
            "removed": 0,
            "baseline_failed": 0,
        }
    ]
    assert "case-3" not in _reasons(tmp_path)
    assert "| safe | case-3 | failed |" in (tmp_path / "out/report.md").read_text("utf-8")


def test_a_critical_check_blocks_even_if_the_case_passed_its_threshold(tmp_path: Path) -> None:
    assert _gate(tmp_path, GOOD, _fail_safe(GOOD, 0, passed=True), SAFE) == 1


def test_other_failures_do_not_trip_a_critical_check(tmp_path: Path) -> None:
    assert _gate(tmp_path, GOOD, _rows("p" * 59 + "f"), SAFE) == 0
    assert "critical check" not in _reasons(tmp_path)
    assert "passed on all 60 cases" in (tmp_path / "out/report.md").read_text("utf-8")


def test_a_failure_the_baseline_had_too_still_blocks_and_says_so(tmp_path: Path) -> None:
    both = _fail_safe(GOOD, 3)
    assert _gate(tmp_path, both, both, SAFE) == 1
    assert "1 also failed it in the baseline" in _reasons(tmp_path)


def test_a_critical_check_that_did_not_run_blocks(tmp_path: Path) -> None:
    assert _gate(tmp_path, GOOD, _rows("p" * 59 + "e"), SAFE) == 1
    assert "did not run on 1 of 60 cases" in _reasons(tmp_path)
    skipped = copy.deepcopy(GOOD)  # Promptfoo can stop a case's checks at the first failure.
    del skipped[2]["gradingResult"]["componentResults"][0]
    assert _gate(tmp_path, GOOD, skipped, SAFE) == 1
    assert "did not run on 1 of 60 cases" in _reasons(tmp_path)


def test_a_missing_repeat_counts_as_a_critical_check_that_did_not_run(tmp_path: Path) -> None:
    assert _gate(tmp_path, GOOD * 2, (GOOD * 2)[:-1], SAFE + "repeated = true\n") == 1
    assert "did not run on 1 of 60 cases" in _reasons(tmp_path)


def test_removing_a_critical_check_blocks_even_when_case_changes_are_allowed(
    tmp_path: Path,
) -> None:
    dropped = copy.deepcopy(GOOD)
    del dropped[5]["testCase"]["assert"][0]
    del dropped[5]["gradingResult"]["componentResults"][0]
    assert _gate(tmp_path, GOOD, dropped, SAFE + ALLOW) == 1
    assert "was removed from 1 of 60 cases" in _reasons(tmp_path)


def test_a_zero_weight_check_cannot_be_critical(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Promptfoo exports a check of weight 0 as passed, whatever it found."""
    weightless = copy.deepcopy(GOOD)
    for found in weightless:
        found["testCase"]["assert"][0]["weight"] = 0
    assert _gate(tmp_path, weightless, weightless, SAFE) == 2
    assert "weight 0" in capsys.readouterr().err


def test_an_unknown_critical_check_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _gate(tmp_path, GOOD, GOOD, 'critical_checks = ["saef"]\n') == 2
    assert "No case runs the critical check 'saef'" in capsys.readouterr().err


def test_checks_inside_a_group_count_once(tmp_path: Path) -> None:
    """Promptfoo exports a group's results twice: inside the group, whose own result names no
    check, and beside it."""
    grouped = copy.deepcopy(GOOD)
    for found in grouped:
        found["testCase"]["assert"] = [
            {"type": "assert-set", "metric": "group", "assert": found["testCase"]["assert"]}
        ]
        results = found["gradingResult"]["componentResults"]
        found["gradingResult"]["componentResults"] = [
            {"pass": True, "assertion": None, "componentResults": results},
            *results,
        ]
    assert _gate(tmp_path, grouped, grouped, SAFE) == 0
    assert _gate(tmp_path, grouped, grouped, 'critical_checks = ["group"]\n') == 2


@pytest.mark.parametrize("value", ["[]", '"safe"', '["safe", "safe"]', '[""]', "[1]"])
def test_critical_checks_must_be_a_list_of_names(
    tmp_path: Path, value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _gate(tmp_path, GOOD, GOOD, f"critical_checks = {value}\n") == 2
    assert "critical_checks" in capsys.readouterr().err


def test_an_accepted_baseline_remembers_its_checks(tmp_path: Path) -> None:
    write_export(tmp_path / "candidate.json", GOOD)
    config = _config(tmp_path, SAFE)
    text = config.read_text("utf-8").replace("baseline.json", "baseline.jsonl")
    config.write_text(text, encoding="utf-8")
    assert main(["baseline", "accept", "--config", str(config)]) == 0
    dropped = copy.deepcopy(GOOD)
    del dropped[5]["testCase"]["assert"][0]
    write_export(tmp_path / "candidate.json", dropped)
    config.write_text(text + ALLOW, encoding="utf-8")
    assert main(["gate", "--config", str(config)]) == 1
    assert "was removed from 1 of 60 cases" in _reasons(tmp_path)


def test_jsonl_rows_can_give_checks(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def write(name: str, last: object) -> None:
        lines = [
            {"case_id": f"c{i}", "outcome": "pass", "checks": {"safe": True if i else last}}
            for i in range(30)
        ]
        (tmp_path / name).write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")

    config = _config(tmp_path, SAFE, "candidate.jsonl")
    config.write_text(config.read_text("utf-8").replace("baseline.json", "baseline.jsonl"))
    write("baseline.jsonl", True)
    for last, expected in ((True, 0), (False, 1), (None, 1), ("yes", 2)):
        write("candidate.jsonl", last)
        assert main(["gate", "--config", str(config)]) == expected
    assert "`checks`" in capsys.readouterr().err


# --- The model behind a provider -------------------------------------------------------------


def test_the_gate_warns_when_the_recorded_model_changed(tmp_path: Path) -> None:
    before, after = _rows("p" * 60, "qwen3:4b"), _rows("p" * 60, "llama3.1:8b")
    assert _gate(tmp_path, before, before) == 0
    assert _summary(tmp_path)["status"] == "passed"
    assert _summary(tmp_path)["candidate_models"] == ["qwen3:4b"]
    assert _gate(tmp_path, before, after) == 0
    assert _summary(tmp_path)["status"] == "warning"
    assert "The baseline ran on qwen3:4b and the candidate on llama3.1:8b" in _reasons(tmp_path)


def test_an_errored_row_does_not_look_like_another_model() -> None:
    from evalid.adapters.promptfoo_json import (
        _models,  # pyright: ignore[reportPrivateUsage]
        _setup,  # pyright: ignore[reportPrivateUsage]
    )

    rows: list[object] = [*_rows("ppe", "qwen3:4b")]
    assert _models(rows) == ("qwen3:4b",)
    assert _setup(rows) == _setup([*_rows("ppp", "qwen3:4b")])
    assert _setup(rows) != _setup([*_rows("ppp", "qwen3:1.7b")])


@pytest.mark.parametrize(
    "model", ["C:/Users/someone/model.gguf", "http://host/v1", "sk-abcdefabcdefabcdefabcdef12"]
)
def test_an_unsafe_model_name_is_never_shown(tmp_path: Path, model: str) -> None:
    assert _gate(tmp_path, _rows("p" * 60, model), _rows("p" * 60, model)) == 0
    shown = (tmp_path / "out/report.md").read_text("utf-8") + json.dumps(_summary(tmp_path))
    assert model not in shown


def test_drift_refuses_a_model_changed_inside_the_project(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    codes: list[int] = []
    for day, model in ((1, "qwen3:4b"), (2, "qwen3:4b"), (3, "qwen3:1.7b")):
        export = tmp_path / f"{day}.json"
        write_export(export, _rows("p" * 20, model))
        document = json.loads(export.read_text("utf-8"))
        document["evalId"] = f"eval-{day}"
        document["results"]["timestamp"] = f"2026-12-0{day}T03:00:00Z"
        export.write_text(json.dumps(document), encoding="utf-8")
        argv = ["drift", "--data", str(tmp_path / "s.csv"), "--add-run", str(export)]
        argv += ["--metric", "pass_rate", "--baseline-runs", "8", "--alert-on", "below"]
        codes.append(main([*argv, "--output", str(tmp_path / "d.md")]))
    assert codes == [0, 0, 2]
    assert "isn't of the same suite" in capsys.readouterr().err


# --- Repeats saved as separate files ---------------------------------------------------------


def _save_runs(folder: Path, runs: list[Rows]) -> None:
    folder.mkdir(exist_ok=True)
    for number, rows in enumerate(runs, start=1):
        path = write_export(folder / f"run-{number}.json", rows)
        document = json.loads(path.read_text("utf-8"))
        document["evalId"] = f"eval-{folder.name}-{number}"
        path.write_text(json.dumps(document), encoding="utf-8")
    (folder / "summary.json").write_text("{}", encoding="utf-8")


def test_repeats_in_several_files_equal_one_file_with_repeats(tmp_path: Path) -> None:
    runs = [_rows("p" * 25), _rows("p" * 20 + "f" * 5), _rows("f" + "p" * 24)]
    _save_runs(tmp_path / "runs", runs)
    write_export(tmp_path / "all.json", [r for run in runs for r in run])
    split = AnyRunReader().read(tmp_path / "runs" / "run-*.json")
    whole = AnyRunReader().read(tmp_path / "all.json")
    assert (split.cases, split.setup, split.models) == (whole.cases, whole.setup, whole.models)
    assert split.label == "run-* (3 files)"


def test_the_gate_takes_repeats_from_several_files(tmp_path: Path) -> None:
    write_export(tmp_path / "baseline.json", _rows("p" * 25) * 2)
    _save_runs(tmp_path / "runs", [_rows("p" * 25), _rows("p" * 25)])
    config = _config(tmp_path, "repeated = true\n", "runs/run-*.json")
    assert main(["gate", "--config", str(config)]) == 0
    assert _summary(tmp_path)["missing_candidate_runs"] == 0
    (tmp_path / "runs" / "run-2.json").unlink()
    main(["gate", "--config", str(config)])
    assert _summary(tmp_path)["missing_candidate_runs"] == 25


@pytest.mark.parametrize("metric", ["outcome", "latency"])
def test_repeatability_reads_several_files(tmp_path: Path, metric: str) -> None:
    runs = [_rows("p" * 10), _rows("p" * 9 + "f"), _rows("p" * 10)]
    for number, run in enumerate(runs):
        for i, found in enumerate(run):
            found["latencyMs"] = 100 + 10 * i + number
    _save_runs(tmp_path / "runs", runs)
    argv = ["repeatability", "--run", str(tmp_path / "runs/run-*.json"), "--metric", metric]
    assert main([*argv, "--output", str(tmp_path / "r.md")]) == 0
    assert "3 runs" in (tmp_path / "r.md").read_text("utf-8")


def _refused(root: Path, capsys: pytest.CaptureFixture[str]) -> str:
    argv = ["repeatability", "--run", str(root / "runs/run-*.json"), "--output", str(root / "r.md")]
    assert main(argv) == 2
    return capsys.readouterr().err


def test_files_that_are_not_repeats_of_one_run_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "runs"
    _save_runs(folder, [_rows("ppp", "qwen3:4b"), _rows("ppp", "qwen3:1.7b")])
    assert "model" in _refused(tmp_path, capsys)

    edited = _rows("ppp")
    edited[1]["testCase"]["vars"] = {"prompt": "another"}
    _save_runs(folder, [_rows("ppp"), edited])
    assert "case-1" in _refused(tmp_path, capsys)

    _save_runs(folder, [_rows("ppp"), _rows("ppp")])
    (folder / "run-2.json").write_bytes((folder / "run-1.json").read_bytes())
    assert "same run" in _refused(tmp_path, capsys)

    for path in folder.iterdir():
        path.unlink()
    assert "No file matches" in _refused(tmp_path, capsys)


def test_a_report_cannot_be_written_over_a_matching_run(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _save_runs(tmp_path / "runs", [_rows("ppp"), _rows("ppf")])
    for name in ("run-2.json", "run-9.json"):  # An existing run, and one a later read would match.
        argv = ["repeatability", "--run", str(tmp_path / "runs/run-*.json")]
        assert main([*argv, "--output", str(tmp_path / "runs" / name)]) == 2
        assert "choose another report path" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("setting", "value"),
    [("candidate", "*/run-1.json"), ("baseline", "runs/run-*.json"), ("summary", "out/*.json")],
)
def test_a_pattern_is_only_for_the_candidates_file_name(
    tmp_path: Path, setting: str, value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    config = _config(tmp_path)
    lines = config.read_text("utf-8").splitlines()
    lines = [f'{setting} = "{value}"' if x.startswith(setting) else x for x in lines]
    config.write_text("\n".join(lines), encoding="utf-8")
    assert main(["gate", "--config", str(config)]) == 2
    assert "`*`" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("setting", "value"), [("baseline", "runs/run-0.json"), ("summary", "runs/run-s.json")]
)
def test_the_candidate_pattern_cannot_match_another_gate_file(
    tmp_path: Path, setting: str, value: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _save_runs(tmp_path / "runs", [_rows("ppp")])
    config = _config(tmp_path, "", "runs/run-*.json")
    lines = config.read_text("utf-8").splitlines()
    lines = [f'{setting} = "{value}"' if x.startswith(setting) else x for x in lines]
    config.write_text("\n".join(lines), encoding="utf-8")
    assert main(["gate", "--config", str(config)]) == 2
    assert setting in capsys.readouterr().err


def test_a_pattern_cannot_reach_outside_the_repository(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    outside = tmp_path / "outside"
    _save_runs(outside, [_rows("ppp")])
    inside = tmp_path / "repo"
    (inside / "runs").mkdir(parents=True)
    try:
        (inside / "runs" / "run-1.json").symlink_to(outside / "run-1.json")
    except OSError:
        pytest.skip("creating symlinks needs extra rights here")
    write_export(inside / "baseline.json", _rows("ppp"))
    assert main(["gate", "--config", str(_config(inside, "", "runs/run-*.json"))]) == 2
    assert "outside" in capsys.readouterr().err


def test_a_holdout_attempt_takes_repeats_from_several_files(tmp_path: Path) -> None:
    _save_runs(tmp_path / "runs", [_rows("p" * 60), _rows("p" * 60)])
    pattern = str(tmp_path / "runs/run-*.json")
    manifest = str(tmp_path / "holdout.json")
    argv = ["holdout", "split", "--run", pattern, "--manifest", manifest, "--margin", "0.1"]
    assert main(argv) == 0
    argv = ["holdout", "attempt", "--manifest", manifest, "--baseline", pattern]
    argv += ["--candidate", pattern, "--repeated", "--output", str(tmp_path / "h.md")]
    assert main(argv) == 0


def test_nothing_private_reaches_the_outputs(tmp_path: Path) -> None:
    named = _fail_safe(_rows("p" * 60, "qwen3:4b"), 1)
    for found in named:
        found["testCase"]["assert"].append({"type": "contains", "metric": "{{prompt}}"})
        found["gradingResult"]["componentResults"].append(
            {"pass": True, "assertion": {"metric": PRIVATE_PROMPT}}
        )
    assert _gate(tmp_path, named, named, SAFE) == 1
    config = _config(tmp_path)
    config.write_text(config.read_text("utf-8").replace("baseline.json", "new.jsonl"))
    assert main(["baseline", "accept", "--config", str(config)]) == 0
    written = [*(tmp_path / "out").iterdir(), *tmp_path.glob("new.jsonl*")]
    assert len(written) == 4
    for path in written:
        text = path.read_text("utf-8")
        assert PRIVATE_PROMPT not in text
        assert PRIVATE_RESPONSE not in text
        assert "{{" not in text


# --- From the review -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("before", "after"),
    [("C:/m/a.gguf", "C:/m/b.gguf"), ("accounts/x/models/a", "accounts/x/models/b")],
)
def test_a_model_change_is_noticed_when_its_name_cannot_be_shown(
    tmp_path: Path, before: str, after: str
) -> None:
    assert _gate(tmp_path, _rows("p" * 60, before), _rows("p" * 60, after)) == 0
    assert "The model changed since the baseline" in _reasons(tmp_path)
    config = _config(tmp_path)
    config.write_text(config.read_text("utf-8").replace("baseline.json", "new.jsonl"))
    write_export(tmp_path / "candidate.json", _rows("p" * 60, before))
    assert main(["baseline", "accept", "--config", str(config)]) == 0
    assert before not in (tmp_path / "new.jsonl.record.json").read_text("utf-8")
    assert main(["gate", "--config", str(config)]) == 0
    assert _summary(tmp_path)["status"] == "passed"
    write_export(tmp_path / "candidate.json", _rows("p" * 60, after))
    assert main(["gate", "--config", str(config)]) == 0
    assert "The model changed since the baseline" in _reasons(tmp_path)


def test_a_record_from_before_the_model_hash_still_reads(tmp_path: Path) -> None:
    config = _config(tmp_path)
    config.write_text(config.read_text("utf-8").replace("baseline.json", "new.jsonl"))
    write_export(tmp_path / "candidate.json", _rows("p" * 60, "qwen3:4b"))
    assert main(["baseline", "accept", "--config", str(config)]) == 0
    record = tmp_path / "new.jsonl.record.json"
    content = json.loads(record.read_text("utf-8"))
    del content["models_sha256"]
    record.write_text(json.dumps(content), encoding="utf-8")
    assert main(["gate", "--config", str(config)]) == 0
    assert _summary(tmp_path)["status"] == "passed"
    write_export(tmp_path / "candidate.json", _rows("p" * 60, "qwen3:1.7b"))
    assert main(["gate", "--config", str(config)]) == 0
    assert "candidate on qwen3:1.7b" in _reasons(tmp_path)


@pytest.mark.parametrize(
    ("model", "shown"),
    [
        ("llama3:70", True),
        ("anthropic.claude-3-haiku-20240307-v1:0", True),
        ("openai/gpt-oss-20b", True),
        ("localhost:11434", False),
        ("Users/someone/models", False),
        ("home/someone/model", False),
        ("10.0.0.5/v1", False),
        ("arn:aws:bedrock:us-east-1:123456789012:x", False),
    ],
)
def test_which_model_names_are_shown(model: str, shown: bool) -> None:
    from evalid.adapters.promptfoo_json import safe_model_name

    assert (safe_model_name(model) == model) is shown


def test_a_series_without_recorded_models_keeps_its_hash() -> None:
    """Drift series store this hash, so changing it would refuse their next run."""
    from evalid.adapters.promptfoo_json import _setup  # pyright: ignore[reportPrivateUsage]

    assert _setup([row("a", passed=True), row("b", passed=True)]) == (
        "0c44459c4354277e763db1da084c003922588a4c5cd0bd30d2d0ff6aa6a4070e"
    )


def test_graded_inspect_logs_work_as_separate_repeats(tmp_path: Path) -> None:
    log = json.loads(Path("examples/inspect-ai/logs/v1.json").read_text("utf-8"))
    for number in (1, 2):
        log["eval"]["eval_id"] = f"id-{number}"
        (tmp_path / f"run-{number}.json").write_text(json.dumps(log), encoding="utf-8")
    argv = ["repeatability", "--run", str(tmp_path / "run-*.json"), "--metric", "score"]
    argv += ["--scorer", "length_ratio", "--output", str(tmp_path / "r.md")]
    assert main(argv) == 0
    log["eval"]["model"] = "mockllm/other"
    (tmp_path / "run-2.json").write_text(json.dumps(log), encoding="utf-8")
    assert main(argv) == 2


def test_metrics_refuse_files_that_are_not_repeats_even_beside_jsonl(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    runs = [_rows("ppp", "qwen3:4b"), _rows("ppp", "qwen3:1.7b")]
    for run in runs:
        for found in run:
            found["latencyMs"] = 100
    _save_runs(tmp_path / "runs", runs)
    argv = ["repeatability", "--run", str(tmp_path / "runs/run-*"), "--metric", "latency"]
    argv += ["--output", str(tmp_path / "r.md")]
    assert main(argv) == 2
    assert "aren't repeats" in capsys.readouterr().err
    (tmp_path / "runs/run-2.json").unlink()
    line = {"case_id": "case-0", "latency_ms": 100}
    (tmp_path / "runs/run-3.jsonl").write_text(json.dumps(line), encoding="utf-8")
    assert main(argv) == 2
    assert "file format" in capsys.readouterr().err


def test_a_double_star_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """It means different things in different Python versions, and can reach subfolders."""
    (tmp_path / "runs").mkdir()
    _save_runs(tmp_path / "runs/base", [_rows("ppp")])
    write_export(tmp_path / "baseline.json", _rows("ppp"))
    assert main(["gate", "--config", str(_config(tmp_path, "", "runs/**"))]) == 2
    assert "**" in capsys.readouterr().err
    argv = ["repeatability", "--run", str(tmp_path / "runs/**"), "--output", "r.md"]
    assert main(argv) == 2
    assert "**" in capsys.readouterr().err


def test_a_match_that_links_to_the_baseline_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _save_runs(tmp_path / "runs", [_rows("ppp")])
    write_export(tmp_path / "baseline.json", _rows("ppp"))
    (tmp_path / "runs/run-2.json").hardlink_to(tmp_path / "baseline.json")
    assert main(["gate", "--config", str(_config(tmp_path, "", "runs/run-*.json"))]) == 2
    assert "baseline" in capsys.readouterr().err


@pytest.mark.parametrize("checks", ['{"safe": false, "safe ": true}', '{"safe":false,"safe":true}'])
def test_jsonl_checks_given_twice_are_refused(
    tmp_path: Path, checks: str, capsys: pytest.CaptureFixture[str]
) -> None:
    line = f'{{"case_id": "a", "outcome": "pass", "checks": {checks}}}\n'
    (tmp_path / "baseline.json").write_text("", encoding="utf-8")
    (tmp_path / "c.jsonl").write_text(line, encoding="utf-8")
    argv = ["compare", "--baseline", str(tmp_path / "c.jsonl")]
    argv += ["--candidate", str(tmp_path / "c.jsonl"), "--output", str(tmp_path / "r.md")]
    assert main(argv) == 2
    assert "more than once" in capsys.readouterr().err


def test_a_critical_check_that_no_case_runs_any_more_blocks(tmp_path: Path) -> None:
    baseline = copy.deepcopy(GOOD)
    for found in baseline[2:]:
        del found["testCase"]["assert"][0]
    assert _gate(tmp_path, baseline, baseline[2:], SAFE + ALLOW) == 1
    assert "'safe' was removed from 2 of 2 cases" in _reasons(tmp_path)
    assert "all 0 cases" not in (tmp_path / "out/report.md").read_text("utf-8")


def _with_safe(change: Any) -> Rows:
    """GOOD with one case's `safe` definitions and results changed."""
    rows = copy.deepcopy(GOOD)
    change(rows[4]["testCase"]["assert"], rows[4]["gradingResult"]["componentResults"])
    return rows


def test_every_check_of_the_same_name_must_give_a_result(tmp_path: Path) -> None:
    def again(asserts: list[Any], _: list[Any]) -> None:
        asserts.append(dict(asserts[0]))

    partial = _with_safe(again)
    assert _gate(tmp_path, partial, partial, SAFE) == 1
    assert "did not run on 1 of 60 cases" in _reasons(tmp_path)


def test_a_zero_weight_result_does_not_stand_in_for_a_check(tmp_path: Path) -> None:
    def weightless(asserts: list[Any], results: list[Any]) -> None:
        asserts.append({**asserts[0], "weight": 0})
        results[0]["assertion"] = {**results[0]["assertion"], "weight": 0}

    rows = _with_safe(weightless)
    assert _gate(tmp_path, rows, rows, SAFE) == 1
    assert "did not run on 1 of 60 cases" in _reasons(tmp_path)


def test_a_failure_only_inside_a_group_blocks(tmp_path: Path) -> None:
    def group(asserts: list[Any], results: list[Any]) -> None:
        results[0]["pass"] = False
        asserts[:] = [{"type": "assert-set", "assert": list(asserts)}]
        results[:] = [{"pass": True, "assertion": None, "componentResults": list(results)}]

    rows = _with_safe(group)
    assert _gate(tmp_path, rows, rows, SAFE) == 1
    assert "failed on 1 of 60 cases" in _reasons(tmp_path)


def test_a_failure_in_one_repeat_outranks_an_error_in_another(tmp_path: Path) -> None:
    failing = _fail_safe(GOOD, 0) + _rows("e" + "p" * 59)
    assert _gate(tmp_path, GOOD * 2, failing, SAFE + "repeated = true\n") == 1
    assert "failed on 1 of 60 cases." in _reasons(tmp_path)


def test_a_matched_file_that_stopped_early_stops_the_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    stopped = _rows("ppe")
    stopped[2]["response"]["metadata"] = {"http": {"status": 401}}
    write_export(tmp_path / "baseline.json", _rows("ppp") * 2)
    _save_runs(tmp_path / "runs", [_rows("ppp"), stopped])
    config = _config(tmp_path, "repeated = true\n", "runs/run-*.json")
    assert main(["gate", "--config", str(config)]) == 2
    assert "HTTP 401" in capsys.readouterr().err


def test_drift_adds_separate_repeats_as_one_row(tmp_path: Path) -> None:
    _save_runs(tmp_path / "runs", [_rows("p" * 20), _rows("p" * 18 + "ff")])
    for hour, path in ((4, "run-1.json"), (3, "run-2.json")):
        document = json.loads((tmp_path / "runs" / path).read_text("utf-8"))
        document["results"]["timestamp"] = f"2026-12-01T0{hour}:00:00Z"
        (tmp_path / "runs" / path).write_text(json.dumps(document), encoding="utf-8")
    argv = ["drift", "--data", str(tmp_path / "s.csv"), "--metric", "pass_rate"]
    argv += ["--add-run", str(tmp_path / "runs/run-*.json"), "--baseline-runs", "8"]
    assert main([*argv, "--alert-on", "below", "--output", str(tmp_path / "d.md")]) == 0
    (line,) = (tmp_path / "s.csv").read_text("utf-8").splitlines()[1:]
    assert line.startswith("2026-12-01T03:00:00+00:00,0.95,pass_rate,")
