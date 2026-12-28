"""A sealed holdout and attempt counting for agent tuning (US-71, DR-0052)."""

import json
from pathlib import Path
from typing import Any

import pytest

from evalid import cli

CASES = [f"case-{i:02d}" for i in range(40)]


@pytest.fixture(autouse=True)
def _no_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _run_file(path: Path, passed: set[str], cases: list[str] = CASES) -> Path:
    rows = [
        {"case_id": c, "outcome": "pass" if c in passed else "fail", "output": "PRIVATE OUTPUT"}
        for c in cases
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any], str]:
    try:
        code = cli.main([*argv, "--json", "-"])
    except SystemExit as exit_:
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, json.loads(out) if out.strip() else {}, err


def _split(tmp_path: Path, capsys: pytest.CaptureFixture[str], *extra: str) -> Path:
    manifest = tmp_path / "holdout.json"
    run = _run_file(tmp_path / "suite.jsonl", set())
    argv = ["holdout", "split", "--run", str(run), "--manifest", str(manifest)]
    code, _, err = _run([*argv, "--fraction", "0.25", "--seed", "11", *extra], capsys)
    assert code == 0, err
    return manifest


def _manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _use(
    kind: str,
    manifest: Path,
    baseline: Path,
    candidate: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    *extra: str,
) -> tuple[int, dict[str, Any], str]:
    argv = ["holdout", kind, "--manifest", str(manifest), "--baseline", str(baseline)]
    argv += ["--candidate", str(candidate), "--output", str(tmp_path / f"{kind}.md")]
    return _run([*argv, *extra], capsys)


def _pair(tmp_path: Path, better: set[str]) -> tuple[Path, Path]:
    baseline = _run_file(tmp_path / "baseline.jsonl", set(CASES[:20]))
    candidate = _run_file(tmp_path / "candidate.jsonl", set(CASES[:20]) | better)
    return baseline, candidate


# Split


def test_a_split_partitions_the_cases_and_seals_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data = _manifest(_split(tmp_path, capsys))
    development, holdout = data["development"], data["holdout"]
    assert len(holdout) == 10
    assert sorted(development + holdout) == CASES
    assert not set(development) & set(holdout)
    assert len(data["seal"]) == 64
    assert data["max_verdicts"] == 1
    assert data["log"] == []


def test_a_split_is_reproducible_from_its_seed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folders = [tmp_path / "a", tmp_path / "b"]
    for folder in folders:
        folder.mkdir()
    first, second = (_manifest(_split(folder, capsys)) for folder in folders)
    assert first["holdout"] == second["holdout"]
    assert first["seal"] == second["seal"]


def test_a_split_never_redraws_an_existing_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    before = manifest.read_bytes()
    run = tmp_path / "suite.jsonl"
    argv = ["holdout", "split", "--run", str(run), "--manifest", str(manifest), "--seed", "12"]
    code, data, _ = _run(argv, capsys)
    assert code == 2
    assert "already exists" in data["error"]["message"]
    assert manifest.read_bytes() == before


@pytest.mark.parametrize(
    ("option", "value"),
    [("--fraction", "0"), ("--fraction", "1"), ("--fraction", "0.001"), ("--max-verdicts", "0")],
)
def test_a_split_refuses_settings_that_leave_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], option: str, value: str
) -> None:
    run = _run_file(tmp_path / "suite.jsonl", set())
    argv = ["holdout", "split", "--run", str(run), "--manifest", str(tmp_path / "h.json")]
    code, _, _ = _run([*argv, option, value], capsys)
    assert code == 2
    assert not (tmp_path / "h.json").exists()


def test_a_small_holdout_is_warned_about(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = _run_file(tmp_path / "suite.jsonl", set())
    argv = ["holdout", "split", "--run", str(run), "--manifest", str(tmp_path / "h.json")]
    code, data, _ = _run([*argv, "--fraction", "0.25"], capsys)
    assert code == 0
    assert "30" in json.dumps(data["result"]["notes"])


def test_the_manifest_holds_case_ids_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert "PRIVATE" not in _split(tmp_path, capsys).read_text(encoding="utf-8")


def test_split_is_not_offered_to_agents() -> None:
    names = {tool.name for tool in cli.mcp_tools()}
    assert "holdout_split" not in names and "holdout split" not in names
    assert any("attempt" in name for name in names)
    assert any("verdict" in name for name in names)


# Attempts


def test_an_attempt_compares_development_cases_only_and_is_logged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    development = _manifest(manifest)["development"]
    baseline, candidate = _pair(tmp_path, set(CASES[20:30]))
    for number in (1, 2):
        code, data, err = _use("attempt", manifest, baseline, candidate, tmp_path, capsys)
        assert code == 0, err
        assert data["result"]["phase"] == "attempt"
        assert data["result"]["number"] == number
        assert data["result"]["candidates"][0]["comparison"]["paired_count"] == len(development)
        assert data["verdict"] is None  # an attempt is not a verdict
    log = _manifest(manifest)["log"]
    assert [entry["kind"] for entry in log] == ["attempt", "attempt"]
    assert log[0]["candidate"] == "candidate.jsonl"
    assert len(log[0]["candidate_sha256"]) == 64


def test_an_attempt_warns_that_holdout_results_were_in_the_runs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    _, data, _ = _use("attempt", manifest, baseline, candidate, tmp_path, capsys)
    assert data["result"]["ignored_holdout_cases"] == 10
    assert "holdout" in json.dumps(data["result"]["notes"])


def test_an_attempt_says_it_is_not_a_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    _use("attempt", manifest, baseline, candidate, tmp_path, capsys)
    report = (tmp_path / "attempt.md").read_text(encoding="utf-8")
    assert "not a verdict" in report
    assert "Attempt 1" in report
    assert "**Verdict:" not in report


# Verdicts


def test_a_verdict_uses_holdout_cases_at_an_adjusted_confidence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys, "--max-verdicts", "2")
    holdout = _manifest(manifest)["holdout"]
    baseline, candidate = _pair(tmp_path, set(CASES[20:]))
    _use("attempt", manifest, baseline, candidate, tmp_path, capsys)
    code, data, err = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code == 0, err
    result = data["result"]
    assert result["phase"] == "verdict"
    assert result["number"] == 1
    assert result["allowed"] == 2
    assert result["attempts_before"] == 1
    assert result["confidence"] == pytest.approx(0.975)
    assert result["candidates"][0]["comparison"]["paired_count"] == len(holdout)
    interval = result["candidates"][0]["comparison"]["pass_rate_difference_interval"]
    assert interval["confidence_level"] == pytest.approx(0.975)
    assert data["verdict"] is not None
    assert _manifest(manifest)["log"][-1]["kind"] == "verdict"


def test_verdicts_stop_at_the_allowed_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    assert _use("verdict", manifest, baseline, candidate, tmp_path, capsys)[0] in (0, 1)
    code, data, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code == 2
    assert "new holdout" in data["error"]["message"]
    assert len(_manifest(manifest)["log"]) == 1


def test_a_verdict_needs_every_held_out_case(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    holdout = _manifest(manifest)["holdout"]
    partial = [c for c in CASES if c != holdout[0]]
    baseline = _run_file(tmp_path / "baseline.jsonl", set(), partial)
    candidate = _run_file(tmp_path / "candidate.jsonl", set(), CASES)
    code, data, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code == 2
    assert "held-out" in data["error"]["message"]
    assert _manifest(manifest)["log"] == []


def test_an_edited_split_breaks_the_seal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    data = _manifest(manifest)
    data["development"].append(data["holdout"].pop())
    manifest.write_text(json.dumps(data), encoding="utf-8")
    baseline, candidate = _pair(tmp_path, set())
    for kind in ("attempt", "verdict"):
        code, result, _ = _use(kind, manifest, baseline, candidate, tmp_path, capsys)
        assert code == 2
        assert "seal" in result["error"]["message"]


def test_a_file_that_is_not_a_manifest_is_never_rewritten(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    notes = tmp_path / "notes.json"
    notes.write_text('{"mine": true}', encoding="utf-8")
    baseline, candidate = _pair(tmp_path, set())
    code, _, _ = _use("attempt", notes, baseline, candidate, tmp_path, capsys)
    assert code == 2
    assert notes.read_text(encoding="utf-8") == '{"mine": true}'


def test_the_verdict_report_states_the_honest_use_limit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    report = (tmp_path / "verdict.md").read_text(encoding="utf-8")
    assert "Holdout verdict 1 of 1" in report
    assert "honest use" in report
    assert "PRIVATE" not in report


# The example (examples/holdout/README.md), run on a copy so the repository is untouched


def test_the_example_gives_the_numbers_its_readme_quotes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import shlex

    root = Path(__file__).resolve().parents[1]
    readme = (root / "examples" / "holdout" / "README.md").read_text(encoding="utf-8")
    commands = [shlex.split(line)[3:] for line in readme.splitlines()
                if line.startswith("uv run evalid holdout ")]  # fmt: skip
    assert [c[1] for c in commands] == ["split", "attempt", "verdict", "verdict"]
    monkeypatch.chdir(root)
    results: dict[str, dict[str, Any]] = {}
    for argv in commands:
        argv[argv.index("--manifest") + 1] = str(tmp_path / "holdout.json")
        if argv[1] != "split":
            argv += ["--output", str(tmp_path / f"{argv[1]}.md")]
        code, data, err = _run(argv, capsys)
        assert code == 0, err
        results[argv[1] if argv[1] not in results else "shortlist"] = data["result"]
    attempt = results["attempt"]["candidates"][0]["comparison"]["pass_rate_difference_interval"]
    verdict = results["verdict"]["candidates"][0]["comparison"]["pass_rate_difference_interval"]
    assert (round(attempt["estimate"], 3), round(attempt["lower"], 3)) == (0.2, 0.045)
    assert round(attempt["upper"], 3) == 0.373
    assert (round(verdict["estimate"], 3), round(verdict["lower"], 3)) == (0.267, 0.057)
    assert round(verdict["upper"], 3) == 0.471
    assert results["verdict"]["confidence"] == pytest.approx(0.975)
    shortlist = {
        c["name"]: (
            c["comparison"]["decision"]["verdict"],
            round(c["tested_at"], 6),
            round(c["comparison"]["pass_rate_difference_interval"]["estimate"], 3),
            round(c["comparison"]["pass_rate_difference_interval"]["lower"], 3),
        )
        for c in results["shortlist"]["candidates"]
    }
    assert shortlist == {
        "results-v2.json": ("improved", round(1 - 0.025 / 3, 6), 0.267, 0.014),
        "v2-llama3.1-8b.jsonl": ("non_inferior", 0.975, 0.2, -0.019),
        "v2-qwen3-vl-8b.jsonl": ("improved", 0.9875, 0.3, 0.066),
    }
    assert results["shortlist"]["number"] == 2


# Review findings (DR-0052)


def test_a_verdict_names_no_held_out_case(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    holdout = _manifest(manifest)["holdout"]
    baseline, candidate = _pair(tmp_path, set(CASES[20:]))
    _, data, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    shown = json.dumps(data) + (tmp_path / "verdict.md").read_text(encoding="utf-8")
    assert data["result"]["candidates"][0]["comparison"]["drilldown"] is None
    assert not [case for case in holdout if case in shown]


def test_a_verdict_with_errors_on_held_out_cases_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    holdout = set(_manifest(manifest)["holdout"])
    baseline = _run_file(tmp_path / "baseline.jsonl", set())
    rows = [{"case_id": c, "outcome": "error" if c in holdout else "pass"} for c in CASES]
    candidate = tmp_path / "candidate.jsonl"
    candidate.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    code, data, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code == 2
    assert "errors on" in data["error"]["message"]
    assert _manifest(manifest)["log"] == []


def test_confidence_and_margin_are_fixed_at_the_split(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys, "--confidence", "0.9", "--margin", "0.05")
    baseline, candidate = _pair(tmp_path, set())
    code, _, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys,
                      "--confidence", "0.5")  # fmt: skip
    assert code == 2  # not an option of a verdict
    code, data, err = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code in (0, 1), err
    assert data["result"]["confidence"] == pytest.approx(0.9)
    assert data["result"]["candidates"][0]["comparison"]["decision"]["margin"] == pytest.approx(
        0.05
    )
    entry = _manifest(manifest)["log"][0]
    assert (entry["confidence"], entry["margin"]) == (pytest.approx(0.9), pytest.approx(0.05))


def test_loosening_the_confidence_breaks_the_seal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    data = _manifest(manifest)
    data["confidence"] = 0.5
    manifest.write_text(json.dumps(data), encoding="utf-8")
    baseline, candidate = _pair(tmp_path, set())
    code, result, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code == 2
    assert "seal" in result["error"]["message"]


def test_a_use_in_progress_blocks_another(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    lock = tmp_path / ".holdout.json.lock"
    lock.write_text("", encoding="utf-8")
    baseline, candidate = _pair(tmp_path, set())
    code, data, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code == 2
    assert "in progress" in data["error"]["message"]
    lock.unlink()
    assert _use("verdict", manifest, baseline, candidate, tmp_path, capsys)[0] in (0, 1)
    assert not lock.exists()


def test_two_verdicts_at_once_spend_the_limit_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading
    import time

    from evalid.application import holdout as holdout_module
    from evalid.composition import create_holdout_service

    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    real_require = holdout_module._require_whole_holdout  # pyright: ignore[reportPrivateUsage]

    def slow(*args: Any) -> None:
        time.sleep(0.3)
        real_require(*args)

    monkeypatch.setattr(holdout_module, "_require_whole_holdout", slow)
    outcomes: list[str] = []

    def verdict(n: int) -> None:
        try:
            create_holdout_service().use(
                "verdict", manifest, baseline, [candidate], tmp_path / f"v{n}.md", 200, 0, False
            )
            outcomes.append("ok")
        except ValueError as error:
            outcomes.append(str(error))

    threads = [threading.Thread(target=verdict, args=(n,)) for n in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert outcomes.count("ok") == 1
    assert len(_manifest(manifest)["log"]) == 1


def test_a_report_that_cannot_be_written_spends_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    (tmp_path / "verdict.md").mkdir()  # the report path is a folder
    code, _, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert code != 0
    assert _manifest(manifest)["log"] == []


def test_attempts_that_ran_held_out_cases_are_logged_and_named_at_the_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    _use("attempt", manifest, baseline, candidate, tmp_path, capsys)
    assert _manifest(manifest)["log"][0]["ignored_holdout_cases"] == 10
    _, data, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert data["result"]["exposed_attempts"] == 1
    assert "may not hold" in json.dumps(data["result"]["notes"])


def test_the_single_verdict_note_states_its_condition(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    baseline, candidate = _pair(tmp_path, set())
    _, data, _ = _use("verdict", manifest, baseline, candidate, tmp_path, capsys)
    assert "did not see held-out results" in data["result"]["notes"][0]


@pytest.mark.parametrize(
    "edit",
    [
        "overlap",
        "duplicate",
        "empty",
        "nan",
        "zero_verdicts",
    ],
)
def test_a_crafted_manifest_with_a_matching_seal_is_still_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], edit: str
) -> None:
    from evalid.statistics.holdout import seal

    manifest = _split(tmp_path, capsys)
    data = _manifest(manifest)
    if edit == "overlap":
        data["development"].append(data["holdout"][0])
    elif edit == "duplicate":
        data["holdout"].append(data["holdout"][0])
    elif edit == "empty":
        data["holdout"] = list[str]()
    elif edit == "nan":
        data["fraction"] = float("nan")
    else:
        data["max_verdicts"] = 0
    development = list[str](data["development"])
    holdout = list[str](data["holdout"])
    data["seal"] = seal(data["seed"], data["fraction"], data["max_verdicts"],
                        data["confidence"], data["margin"], development, holdout)  # fmt: skip
    manifest.write_text(json.dumps(data), encoding="utf-8")
    baseline, candidate = _pair(tmp_path, set())
    code, result, _ = _use("attempt", manifest, baseline, candidate, tmp_path, capsys)
    assert code == 2, result


def test_cases_added_after_the_split_are_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = _split(tmp_path, capsys)
    extra = [*CASES, "case-new"]
    baseline = _run_file(tmp_path / "baseline.jsonl", set(), extra)
    candidate = _run_file(tmp_path / "candidate.jsonl", set(), extra)
    _, data, _ = _use("attempt", manifest, baseline, candidate, tmp_path, capsys)
    assert data["result"]["unlisted_cases"] == 1
    assert "neither list" in json.dumps(data["result"]["notes"])
