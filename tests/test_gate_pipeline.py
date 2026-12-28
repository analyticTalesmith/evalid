"""US-74, DR-0056: the gate as the suite changes, cached responses, and accepted baselines."""

import copy
import json
import os
from pathlib import Path
from typing import Any

import pytest

from evalid import cli
from evalid.adapters.inspect_log import shown_models
from evalid.adapters.jsonl_cases import jsonl_run
from evalid.cli import main
from promptfoo_fixtures import PRIVATE_PROMPT, PRIVATE_RESPONSE, row, write_export

Rows = list[dict[str, Any]]
SETTINGS = (
    '[gate]\nbaseline = "{baseline}"\ncandidate = "candidate.json"\nreport = "out/report.md"\n'
    'summary = "out/summary.json"\nmargin = 0.05\nbootstrap_iterations = 50\n'
)
ALLOW = "allow_case_changes = true\n"
NO_ASSERTIONS: dict[str, object] = {"assert": []}
CRITICAL = 'critical_tags = ["allergy"]\n'


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)


def _rows(outcomes: str, first: int = 0, tags: list[str] | None = None) -> Rows:
    return [
        row(f"case-{first + i}", passed=mark == "p", error=mark == "e", tags=tags)
        for i, mark in enumerate(outcomes)
    ]


def _edit(rows: Rows, index: int, **changes: object) -> Rows:
    edited = copy.deepcopy(rows)
    edited[index]["testCase"].update(changes)
    return edited


def _config(root: Path, extra: str = "", baseline: str = "baseline.json") -> Path:
    path = root / "eval-gate.toml"
    path.write_text('name = "pipeline"\n' + SETTINGS.format(baseline=baseline) + extra, "utf-8")
    return path


def _gate(root: Path, baseline: Rows, candidate: Rows, extra: str = "") -> int:
    write_export(root / "baseline.json", baseline)
    write_export(root / "candidate.json", candidate)
    return main(["gate", "--config", str(_config(root, extra))])


def _summary(root: Path) -> dict[str, Any]:
    return json.loads((root / "out" / "summary.json").read_text(encoding="utf-8"))


BASE = _rows("p" * 90 + "f" * 10)


# --- Suites that change ---------------------------------------------------------------------


def test_added_passing_cases_are_reported_and_left_out(tmp_path: Path) -> None:
    assert _gate(tmp_path, BASE, BASE + _rows("ppp", 200)) == 0
    summary = _summary(tmp_path)
    assert summary["status"] == "passed"
    assert summary["paired_cases"] == 100
    changes = summary["suite_changes"]
    assert (changes["added"], changes["added_not_passing"]) == (3, 0)
    assert "Cases added since the baseline: 3" in (tmp_path / "out/report.md").read_text("utf-8")


def test_added_failing_cases_warn(tmp_path: Path) -> None:
    assert _gate(tmp_path, BASE, BASE + _rows("pfe", 200)) == 0
    summary = _summary(tmp_path)
    assert summary["status"] == "warning"
    assert "2 of 3 added cases failed or had an error" in " ".join(summary["reasons"])


def test_an_added_critical_case_must_pass(tmp_path: Path) -> None:
    added = _rows("f", 200, ["allergy"])
    assert _gate(tmp_path, BASE, BASE + added, CRITICAL) == 1
    assert "1 of 1 critical cases failed" in " ".join(_summary(tmp_path)["reasons"])


def test_removed_cases_are_refused_with_the_way_forward(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _gate(tmp_path, BASE, BASE[:90]) == 2
    message = capsys.readouterr().err
    assert "10 removed" in message
    assert "allow_case_changes" in message and "baseline" in message
    assert not (tmp_path / "out" / "summary.json").exists()


def test_strict_mode_blocks_when_changed_cases_are_left_out(tmp_path: Path) -> None:
    strict = ALLOW + 'block_on = "not_shown_safe"\n'
    assert _gate(tmp_path, BASE, BASE[:90], strict) == 1
    assert "10 removed" in " ".join(_summary(tmp_path)["reasons"])


def test_allowed_removals_can_only_pass_with_a_warning(tmp_path: Path) -> None:
    assert _gate(tmp_path, BASE, BASE[:90], ALLOW) == 0
    summary = _summary(tmp_path)
    assert summary["status"] == "warning"
    assert summary["paired_cases"] == 90
    assert summary["missing_candidate_runs"] == 0
    assert "10 removed" in " ".join(summary["reasons"])


def test_a_removed_critical_case_blocks_even_when_changes_are_allowed(tmp_path: Path) -> None:
    baseline = BASE + _rows("pp", 200, ["allergy"])
    assert _gate(tmp_path, baseline, baseline[:-1], ALLOW + CRITICAL) == 1
    reasons = " ".join(_summary(tmp_path)["reasons"])
    assert "1 of 2 critical cases was removed" in reasons
    assert "case-201 | removed" in (tmp_path / "out/report.md").read_text("utf-8")


@pytest.mark.parametrize(
    "change",
    [
        {"vars": {"prompt": "another question"}},
        {"assert": [{"type": "contains", "value": "looser"}]},
        {"threshold": 0.1},
        {"options": {"transform": "output.trim()"}},
        {"providerOutput": "the right answer"},
    ],
)
def test_an_edited_case_is_refused_and_left_out_when_allowed(
    tmp_path: Path, change: dict[str, object], capsys: pytest.CaptureFixture[str]
) -> None:
    candidate = _edit(BASE, 95, **change)
    assert _gate(tmp_path, BASE, candidate) == 2
    message = capsys.readouterr().err
    assert "1 edited" in message
    assert PRIVATE_PROMPT not in message and "looser" not in message

    assert _gate(tmp_path, BASE, candidate, ALLOW) == 0
    summary = _summary(tmp_path)
    assert (summary["status"], summary["paired_cases"]) == ("warning", 99)
    assert summary["suite_changes"]["edited"] == 1


def test_renaming_a_description_or_tag_is_not_an_edit(tmp_path: Path) -> None:
    candidate = _edit(BASE, 0, description="new words", options={})
    candidate[1]["testCase"]["metadata"]["tags"] = ["billing"]
    assert _gate(tmp_path, BASE, candidate) == 0
    assert _summary(tmp_path)["suite_changes"]["edited"] == 0


def test_no_shared_case_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _gate(tmp_path, BASE, _rows("p" * 5, 500), ALLOW) == 2
    assert "no case in common" in capsys.readouterr().err


def _jsonl(path: Path, rows: Rows) -> None:
    path.write_text("".join(json.dumps(item) + "\n" for item in rows), encoding="utf-8")


@pytest.mark.parametrize(
    ("before", "after", "code"),
    [
        ({"expected": "a"}, {"expected": "b"}, 2),
        ({"case_version": "1"}, {"case_version": "2"}, 2),
        # A forgotten version bump must not hide a changed answer.
        ({"case_version": "1", "expected": "a"}, {"case_version": "1", "expected": "b"}, 2),
        ({"expected": "a"}, {"expected": "b", "case_version": "1"}, 2),
        # Everything the baseline recorded is unchanged, so adopting versions is no edit.
        ({"expected": "a"}, {"expected": "a", "case_version": "1"}, 0),
        ({}, {"expected": "b"}, 0),
    ],
)
def test_jsonl_definitions(
    tmp_path: Path, before: dict[str, str], after: dict[str, str], code: int
) -> None:
    config = _config(tmp_path, baseline="b.jsonl")
    config.write_text(config.read_text("utf-8").replace("candidate.json", "c.jsonl"), "utf-8")
    cases = [{"case_id": f"c{i}", "outcome": "pass"} for i in range(100)]
    _jsonl(tmp_path / "b.jsonl", [case | before for case in cases])
    _jsonl(tmp_path / "c.jsonl", [case | after for case in cases])
    assert main(["gate", "--config", str(config)]) == code
    if before == {}:
        assert _summary(tmp_path)["suite_changes"]["not_checked"] == 100
        assert "couldn't be checked for edits: 100" in (tmp_path / "out/report.md").read_text(
            "utf-8"
        )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ({"expected": "a"}, {}),
        ({"case_version": "1"}, {}),
        ({"expected": "a", "case_version": "1"}, {"expected": "a"}),
    ],
)
def test_definitions_that_cannot_be_compared_warn(
    tmp_path: Path, before: dict[str, str], after: dict[str, str]
) -> None:
    config = _config(tmp_path, baseline="b.jsonl")
    config.write_text(config.read_text("utf-8").replace("candidate.json", "c.jsonl"), "utf-8")
    cases = [{"case_id": f"c{i}", "outcome": "pass"} for i in range(100)]
    _jsonl(tmp_path / "b.jsonl", [case | before for case in cases])
    _jsonl(tmp_path / "c.jsonl", [case | after for case in cases])
    assert main(["gate", "--config", str(config)]) == 0
    summary = _summary(tmp_path)
    assert (summary["status"], summary["paired_cases"]) == ("warning", 100)
    assert "100 cases couldn't be checked for edits" in " ".join(summary["reasons"])

    text = config.read_text("utf-8")
    config.write_text(text + 'block_on = "not_shown_safe"\n', "utf-8")
    assert main(["gate", "--config", str(config)]) == 1
    _jsonl(tmp_path / "b.jsonl", [c | before | {"tags": ["allergy"]} for c in cases])
    config.write_text(text + CRITICAL, "utf-8")
    assert main(["gate", "--config", str(config)]) == 1
    reasons = " ".join(_summary(tmp_path)["reasons"])
    assert "100 of 100 critical cases couldn't be checked for edits" in reasons
    assert main(["baseline", "accept", "--config", str(config)]) == 2


def test_mixed_formats_warn_instead_of_calling_every_case_edited(tmp_path: Path) -> None:
    write_export(tmp_path / "candidate.json", _rows("p" * 100))
    rows = [{"case_id": f"case-{i}", "outcome": "pass", "expected": "a"} for i in range(100)]
    _jsonl(tmp_path / "b.jsonl", rows)
    assert main(["gate", "--config", str(_config(tmp_path, baseline="b.jsonl"))]) == 0
    assert _summary(tmp_path)["suite_changes"]["edited"] == 0


def test_deleting_the_only_assertions_is_an_edit(tmp_path: Path) -> None:
    baseline = copy.deepcopy(BASE)
    for item in baseline:
        item["testCase"] = {
            "metadata": item["testCase"]["metadata"],
            "assert": [{"type": "contains", "value": "yes"}],
        }
    candidate = _edit(baseline, 95, **NO_ASSERTIONS)
    candidate[95]["success"] = True
    assert _gate(tmp_path, baseline, candidate) == 2


def test_file_variables_match_across_machines_and_are_disclosed(tmp_path: Path) -> None:
    def from_folder(prefix: str, name: str = "ctx.txt") -> Rows:
        rows = copy.deepcopy(BASE)
        for item in rows:
            item["testCase"]["vars"] = {"question": "same", "context": [f"file://{prefix}{name}"]}
        return rows

    laptop = from_folder("C:\\Users\\someone\\suite\\")
    runner = from_folder("/home/runner/work/suite/")
    assert _gate(tmp_path, laptop, runner) == 0
    summary = _summary(tmp_path)
    assert (summary["status"], summary["suite_changes"]["reads_files"]) == ("passed", 100)
    report = (tmp_path / "out/report.md").read_text("utf-8")
    assert "Cases that read files, whose contents aren't checked: 100" in report
    assert _gate(tmp_path, laptop, from_folder("/home/runner/work/suite/", "other.txt")) == 2


def test_an_edited_critical_case_blocks_even_when_changes_are_allowed(tmp_path: Path) -> None:
    baseline = BASE + _rows("pf", 200, ["allergy"])
    candidate = _edit(BASE + _rows("pp", 200, ["allergy"]), 101, threshold=0.1)
    assert _gate(tmp_path, baseline, candidate, ALLOW + CRITICAL) == 1
    assert "1 of 2 critical cases was edited" in " ".join(_summary(tmp_path)["reasons"])
    assert "case-201 | edited" in (tmp_path / "out/report.md").read_text("utf-8")


@pytest.mark.parametrize("to_file", [True, False])
@pytest.mark.parametrize("extra", ["", CRITICAL, 'block_on = "not_shown_safe"\n'])
def test_moving_a_check_to_a_file_is_an_edit(tmp_path: Path, to_file: bool, extra: str) -> None:
    inline: dict[str, object] = {"assert": [{"type": "contains", "value": "yes"}]}
    in_file: dict[str, object] = {"assert": [{"type": "javascript", "value": "file://ok.js"}]}
    before, after = (inline, in_file) if to_file else (in_file, inline)
    rows = _rows("p" * 90 + "f" * 10, tags=["allergy"])
    baseline, candidate = rows, _rows("p" * 100, tags=["allergy"])
    for i in range(100):
        baseline = _edit(baseline, i, **before)
        candidate = _edit(candidate, i, **(after if i >= 90 else before))
    assert _gate(tmp_path, baseline, candidate, extra) == 2


def _stopped(rows: Rows, status: int = 401) -> Rows:
    rows = copy.deepcopy(rows)
    rows[-1]["response"] = {"error": "x", "metadata": {"http": {"status": status}}}
    return rows


@pytest.mark.parametrize(
    "candidate",
    [
        BASE[:39] + _rows("e", 39),  # stopped on a case the baseline has
        BASE[:39] + _rows("e", 900),  # on an added case
        BASE + _rows("e", 900),  # after every baseline case, before other added ones
    ],
)
@pytest.mark.parametrize("extra", ["", ALLOW])
def test_a_run_promptfoo_stopped_early_is_refused(
    tmp_path: Path, candidate: Rows, extra: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Promptfoo stops at HTTP 401, 403, 404 or 501, writes what it has, and exits with the
    failing-test code."""
    assert _gate(tmp_path, BASE, _stopped(candidate), extra) == 2
    assert "stopped early at HTTP 401" in capsys.readouterr().err


def test_a_stopped_run_cannot_become_the_first_baseline(tmp_path: Path) -> None:
    assert _accept(tmp_path, _stopped(BASE[:39] + _rows("e", 39))) == 2
    assert not (tmp_path / "baseline.jsonl").exists()


def test_one_timeout_beside_an_allowed_removal_is_not_a_stopped_run(tmp_path: Path) -> None:
    candidate = _stopped(BASE[:97] + _rows("e", 97), status=504)
    assert _gate(tmp_path, BASE, candidate, ALLOW) == 0


# --- Cached responses -----------------------------------------------------------------------


def test_cached_candidate_responses_warn(tmp_path: Path) -> None:
    candidate = copy.deepcopy(BASE)
    for item in candidate[:12]:
        item["response"]["cached"] = True
    assert _gate(tmp_path, BASE, candidate) == 0
    summary = _summary(tmp_path)
    assert (summary["status"], summary["cached_candidate_responses"]) == ("warning", 12)
    assert "12 of 100 candidate responses came from a cache" in " ".join(summary["reasons"])
    # The baseline's cache says nothing about what the candidate ran.
    assert _gate(tmp_path, candidate, BASE) == 0
    assert _summary(tmp_path)["status"] == "passed"


# --- Accepted baselines ---------------------------------------------------------------------


def _accept(root: Path, candidate: Rows, *extra: str, settings: str = "") -> int:
    write_export(root / "candidate.json", candidate)
    config = _config(root, settings, baseline="baseline.jsonl")
    return main(["baseline", "accept", "--config", str(config), *extra])


def _record(root: Path) -> dict[str, Any]:
    return json.loads((root / "baseline.jsonl.record.json").read_text(encoding="utf-8"))


def test_a_missing_baseline_says_how_to_make_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_export(tmp_path / "candidate.json", BASE)
    assert main(["gate", "--config", str(_config(tmp_path, baseline="baseline.jsonl"))]) == 2
    assert "evalid baseline accept" in capsys.readouterr().err


def test_accept_then_gate_round_trips_without_prompts_or_outputs(tmp_path: Path) -> None:
    candidate = BASE + _rows("p", 300, ["allergy"])
    candidate[0]["score"] = 0.25
    assert _accept(tmp_path, candidate, "--commit", "abc1234") == 0
    stored = (tmp_path / "baseline.jsonl").read_text(encoding="utf-8")
    record = _record(tmp_path)
    for text in (stored, json.dumps(record)):
        assert PRIVATE_PROMPT not in text and PRIVATE_RESPONSE not in text
        assert str(tmp_path) not in text and tmp_path.name not in text
    assert record["commit"] == "abc1234"
    assert record["models"] == ["local-fake"]
    assert (record["cases"], record["passed"], record["failed"]) == (101, 91, 10)
    assert record["accepted_at"].endswith("+00:00")
    assert record["gate_result"] == "first"

    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 0
    summary = _summary(tmp_path)
    assert (summary["status"], summary["paired_cases"]) == ("passed", 101)
    assert summary["suite_changes"]["not_checked"] == 0
    assert summary["difference"]["estimate"] == 0
    assert summary["baseline"]["commit"] == "abc1234"
    report = (tmp_path / "out/report.md").read_text("utf-8")
    assert "at commit abc1234" in report
    assert "it wasn't compared with an earlier one" in report

    write_export(tmp_path / "candidate.json", _edit(candidate, 3, threshold=0.2))
    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 2


def test_repeated_runs_are_kept(tmp_path: Path) -> None:
    assert _accept(tmp_path, BASE * 3, settings="repeated = true\n") == 0
    assert (_record(tmp_path)["cases"], _record(tmp_path)["runs"]) == (100, 300)
    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 0


def test_a_blocked_or_incomparable_candidate_needs_a_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _accept(tmp_path, BASE) == 0
    before = (tmp_path / "baseline.jsonl").read_bytes()
    worse = _rows("p" * 50 + "f" * 50)
    assert _accept(tmp_path, worse) == 2
    assert "--reason" in capsys.readouterr().err
    assert _accept(tmp_path, BASE[:50]) == 2  # removed cases can't be compared
    assert _accept(tmp_path, worse, "--reason", "  ") == 2
    assert (tmp_path / "baseline.jsonl").read_bytes() == before

    assert _accept(tmp_path, worse, "--reason", "Stricter rubric") == 0
    record = _record(tmp_path)
    assert record["reason"] == "Stricter rubric"
    assert record["gate_result"] == "blocked"
    assert "regression" in " ".join(record["gate_reasons"])

    # The next gate passes against the lowered bar, so its report has to say it was lowered.
    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 0
    report = (tmp_path / "out/report.md").read_text("utf-8")
    assert "The gate had blocked this baseline" in report and "Stricter rubric" in report


def test_accepting_changed_cases_needs_a_reason_even_if_the_gate_only_warns(
    tmp_path: Path,
) -> None:
    assert _accept(tmp_path, BASE) == 0
    assert _accept(tmp_path, BASE[:90], settings=ALLOW) == 2
    assert _accept(tmp_path, BASE[:90], "--reason", "Retired", settings=ALLOW) == 0
    record = _record(tmp_path)
    assert record["gate_result"] == "warning"
    assert "10 removed" in " ".join(record["gate_reasons"])


def test_the_record_never_holds_a_local_path(tmp_path: Path) -> None:
    (tmp_path / "baseline.jsonl").write_text("not json\n", encoding="utf-8")
    assert _accept(tmp_path, BASE, "--reason", "The old file was damaged") == 0
    record = _record(tmp_path)
    assert "baseline.jsonl" in " ".join(record["gate_reasons"])
    assert tmp_path.name not in json.dumps(record)


def test_a_passing_candidate_needs_no_reason(tmp_path: Path) -> None:
    assert _accept(tmp_path, BASE) == 0
    assert _accept(tmp_path, BASE + _rows("p", 400)) == 0
    assert (_record(tmp_path)["gate_result"], _record(tmp_path)["reason"]) == ("passed", None)


def test_a_baseline_changed_after_acceptance_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _accept(tmp_path, BASE) == 0
    path = tmp_path / "baseline.jsonl"
    accepted = path.read_bytes()
    path.write_bytes(accepted.replace(b"\n", b"\r\n"))  # a Windows checkout isn't an edit
    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 0
    path.write_bytes(accepted.replace(b'"pass"', b'"fail"', 5))
    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 2
    assert "no longer matches its record" in capsys.readouterr().err


def test_accept_refuses_a_baseline_path_that_would_hold_an_export(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_export(tmp_path / "candidate.json", BASE)
    assert main(["baseline", "accept", "--config", str(_config(tmp_path))]) == 2
    assert ".jsonl" in capsys.readouterr().err


def test_accept_warns_about_errors_and_cached_responses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    candidate = _rows("p" * 98 + "ee")
    candidate[0]["response"]["cached"] = True
    assert _accept(tmp_path, candidate) == 0
    message = capsys.readouterr().err
    assert "2 runs with an error" in message and "1 cached response" in message


def test_agents_cannot_move_the_baseline() -> None:
    assert not [tool.name for tool in cli.mcp_tools() if "baseline" in tool.name]


def test_accept_refuses_to_write_through_a_symbolic_link(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    target = tmp_path / "cases.jsonl"
    target.write_text("mine\n", encoding="utf-8")
    try:
        (tmp_path / "baseline.jsonl").symlink_to(target)
    except OSError:
        pytest.skip("Creating symlinks needs extra rights on this system.")
    assert _accept(tmp_path, BASE, "--reason", "x") == 2
    assert "symbolic link" in capsys.readouterr().err
    assert target.read_text(encoding="utf-8") == "mine\n"


def test_a_failed_accept_restores_the_old_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert _accept(tmp_path, BASE) == 0
    before = {p.name: p.read_bytes() for p in tmp_path.glob("baseline*")}
    real, calls = os.replace, 0

    def second_fails(source: str, target: str) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise PermissionError("in use")
        real(source, target)

    monkeypatch.setattr(os, "replace", second_fails)
    assert _accept(tmp_path, BASE + _rows("p", 400)) == 2
    assert {p.name: p.read_bytes() for p in tmp_path.glob("baseline*")} == before
    assert not list(tmp_path.glob("**/*.partial"))


def test_an_accepted_baseline_needs_its_record(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _accept(tmp_path, BASE) == 0
    (tmp_path / "baseline.jsonl.record.json").unlink()
    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 2
    assert "record is missing" in capsys.readouterr().err


@pytest.mark.parametrize("change", [{"commit": 123}, {"models": "x"}, {"cases": "1"}, {"new": 1}])
def test_a_damaged_record_is_refused(tmp_path: Path, change: dict[str, object]) -> None:
    assert _accept(tmp_path, BASE) == 0
    path = tmp_path / "baseline.jsonl.record.json"
    path.write_text(json.dumps(_record(tmp_path) | change), encoding="utf-8")
    assert main(["gate", "--config", str(tmp_path / "eval-gate.toml")]) == 2


def test_a_gate_output_never_replaces_the_record(tmp_path: Path) -> None:
    assert _accept(tmp_path, BASE) == 0
    config = tmp_path / "eval-gate.toml"
    text = config.read_text("utf-8").replace("out/summary.json", "baseline.jsonl.record.json")
    config.write_text(text, encoding="utf-8")
    assert main(["gate", "--config", str(config)]) == 2
    assert _record(tmp_path)["cases"] == 100


@pytest.mark.parametrize(
    ("model", "shown"),
    [
        ("vllm//home/someone/models/secret", ()),
        ("openai/gpt-4o", ("openai/gpt-4o",)),
        ("hf/meta-llama/Llama-3.1-8B", ("hf/meta-llama/Llama-3.1-8B",)),
    ],
)
def test_inspect_model_names_that_hold_a_path_are_not_shown(
    model: str, shown: tuple[str, ...]
) -> None:
    assert shown_models(model) == shown


def test_deleting_the_baseline_does_not_avoid_giving_a_reason(tmp_path: Path) -> None:
    assert _accept(tmp_path, BASE) == 0
    (tmp_path / "baseline.jsonl").unlink()
    assert _accept(tmp_path, _rows("p" * 50 + "f" * 50)) == 2
    assert _accept(tmp_path, BASE, "--reason", "Lost the file") == 0


@pytest.mark.parametrize("text", ["A fruit", "line one\nline two", "x" * 200])
def test_a_definition_column_of_your_own_is_ignored(tmp_path: Path, text: str) -> None:
    config = _config(tmp_path, baseline="b.jsonl")
    config.write_text(config.read_text("utf-8").replace("candidate.json", "c.jsonl"), "utf-8")
    rows = [{"case_id": f"c{i}", "outcome": "pass", "definition": text} for i in range(100)]
    _jsonl(tmp_path / "b.jsonl", rows)
    _jsonl(tmp_path / "c.jsonl", rows)
    assert main(["gate", "--config", str(config)]) == 0


@pytest.mark.parametrize("value", ["x", {"parts": {"a": 1}}, {"parts": {}, "reads_files": "no"}])
def test_a_damaged_stored_definition_is_refused(tmp_path: Path, value: object) -> None:
    row_ = {"case_id": "a", "outcome": "pass", "evalid_definition": value}
    _jsonl(tmp_path / "b.jsonl", [row_])
    with pytest.raises(ValueError, match="line 1.*evalid_definition"):
        jsonl_run(tmp_path / "b.jsonl")
