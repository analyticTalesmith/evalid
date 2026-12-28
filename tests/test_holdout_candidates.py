"""One holdout verdict on several candidates (US-72, DR-0053)."""

import json
from pathlib import Path
from typing import Any

import pytest

from evalid import cli

CASES = [f"case-{i:03d}" for i in range(160)]


@pytest.fixture(autouse=True)
def _no_github_actions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


def _run(argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, dict[str, Any], str]:
    try:
        code = cli.main([*argv, "--json", "-"])
    except SystemExit as exit_:
        code = exit_.code if isinstance(exit_.code, int) else 2
    out, err = capsys.readouterr()
    return code, json.loads(out) if out.strip() else {}, err


def _run_file(path: Path, passed: set[str], cases: list[str] = CASES) -> Path:
    rows = [{"case_id": c, "outcome": "pass" if c in passed else "fail"} for c in cases]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


@pytest.fixture
def setup(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    manifest = tmp_path / "holdout.json"
    suite = _run_file(tmp_path / "suite.jsonl", set())
    argv = ["holdout", "split", "--run", str(suite), "--manifest", str(manifest)]
    code, _, err = _run([*argv, "--fraction", "0.5", "--seed", "3", "--max-verdicts", "2"], capsys)
    assert code == 0, err
    held = json.loads(manifest.read_text(encoding="utf-8"))["holdout"]
    base = set(held[:40])
    folder = tmp_path / "runs"
    folder.mkdir()
    return {
        "manifest": manifest,
        "held": held,
        "baseline": _run_file(folder / "baseline.jsonl", base),
        "strong": _run_file(folder / "strong.jsonl", base | set(held[40:75])),
        "weak": _run_file(folder / "weak.jsonl", base | set(held[40:44])),
        "worse": _run_file(folder / "worse.jsonl", set(held[:10])),
        "tmp": tmp_path,
    }


def _verdict(
    setup: dict[str, Any],
    capsys: pytest.CaptureFixture[str],
    *candidates: str,
    extra: tuple[str, ...] = (),
) -> tuple[int, dict[str, Any], str]:
    argv = ["holdout", "verdict", "--manifest", str(setup["manifest"])]
    argv += ["--baseline", str(setup["baseline"]), "--output", str(setup["tmp"] / "v.md")]
    for name in candidates:
        argv += ["--candidate", str(setup[name])]
    return _run([*argv, *extra], capsys)


def test_each_candidate_gets_its_own_verdict_and_level(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    code, data, err = _verdict(setup, capsys, "strong", "weak", "worse")
    assert code == 0, err
    result = data["result"]
    names = [c["name"] for c in result["candidates"]]
    assert names == ["strong.jsonl", "weak.jsonl", "worse.jsonl"]
    words = {c["name"]: c["comparison"]["decision"]["verdict"] for c in result["candidates"]}
    assert words["strong.jsonl"] == "improved"
    assert words["weak.jsonl"] != "improved"
    # Verdict level 1 - 0.05/2 = 0.975; Holm tests the strong one first at 0.05/2/3, then
    # the other two at 0.05/2/2.
    levels = {c["name"]: c["tested_at"] for c in result["candidates"]}
    assert levels["strong.jsonl"] == pytest.approx(1 - 0.025 / 3)
    assert levels["weak.jsonl"] == pytest.approx(1 - 0.025 / 2)
    assert data["verdict"] == "improved"


def test_several_candidates_spend_one_verdict(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _verdict(setup, capsys, "strong", "weak")
    log = json.loads(setup["manifest"].read_text(encoding="utf-8"))["log"]
    assert [(e["kind"], e["number"]) for e in log] == [("verdict", 1), ("verdict", 1)]
    code, data, _ = _verdict(setup, capsys, "weak")
    assert code == 0
    assert data["result"]["number"] == 2
    code, data, _ = _verdict(setup, capsys, "weak")
    assert code == 2
    assert "have been used" in data["error"]["message"]


def test_one_candidate_is_the_single_verdict(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _, data, _ = _verdict(setup, capsys, "weak")
    candidate = data["result"]["candidates"][0]
    assert candidate["tested_at"] == pytest.approx(0.975)
    assert data["result"]["confidence"] == pytest.approx(0.975)


def test_the_report_says_candidates_were_not_compared_with_each_other(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _, data, _ = _verdict(setup, capsys, "strong", "weak")
    report = (setup["tmp"] / "v.md").read_text(encoding="utf-8")
    assert "Holm" in report
    assert "not compared with each other" in report
    assert "strong.jsonl" in report and "weak.jsonl" in report
    shown = report + json.dumps(data)
    assert not [case for case in setup["held"] if case in shown]


def test_the_gate_passes_when_any_candidate_passes(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    assert _verdict(setup, capsys, "worse", "strong", extra=("--gate",))[0] == 0
    assert _verdict(setup, capsys, "worse", "weak", extra=("--gate",))[0] == 1


def test_candidates_with_the_same_file_name_are_refused(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    other = setup["tmp"] / "other"
    other.mkdir()
    setup["copy"] = _run_file(other / "strong.jsonl", set())
    code, data, _ = _verdict(setup, capsys, "strong", "copy")
    assert code == 2
    assert "same file name" in data["error"]["message"]
    assert json.loads(setup["manifest"].read_text(encoding="utf-8"))["log"] == []


def test_every_candidate_needs_the_whole_holdout(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    setup["short"] = _run_file(setup["tmp"] / "short.jsonl", set(), CASES[:100])
    code, data, _ = _verdict(setup, capsys, "strong", "short")
    assert code == 2
    assert "held-out cases" in data["error"]["message"]


def test_a_margin_tests_non_inferiority_before_improvement(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    manifest = tmp_path / "holdout.json"
    suite = _run_file(tmp_path / "suite.jsonl", set())
    argv = ["holdout", "split", "--run", str(suite), "--manifest", str(manifest)]
    _run([*argv, "--fraction", "0.5", "--seed", "3", "--margin", "0.1"], capsys)
    held = json.loads(manifest.read_text(encoding="utf-8"))["holdout"]
    base = set(held[:40])
    baseline = _run_file(tmp_path / "baseline.jsonl", base)
    same = _run_file(tmp_path / "same.jsonl", base)
    strong = _run_file(tmp_path / "strong.jsonl", base | set(held[40:75]))
    argv = ["holdout", "verdict", "--manifest", str(manifest), "--baseline", str(baseline)]
    argv += ["--candidate", str(same), "--candidate", str(strong)]
    code, data, err = _run([*argv, "--output", str(tmp_path / "v.md")], capsys)
    assert code == 0, err
    words = {
        c["name"]: c["comparison"]["decision"]["verdict"] for c in data["result"]["candidates"]
    }
    assert words == {"same.jsonl": "non_inferior", "strong.jsonl": "improved"}


# Review additions (DR-0053)


def _repeated_file(path: Path, passed: set[str]) -> Path:
    rows = [
        {"case_id": c, "outcome": "pass" if c in passed else "fail"}
        for c in CASES
        for _ in range(3)
    ]
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_several_candidates_with_repeated_runs_are_refused(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    """No interval Evalid has keeps the familywise bound at Holm's levels when a few cases
    break badly, so a shortlist needs one run per case (DR-0053 and its amendment)."""
    setup["baseline"] = _repeated_file(setup["tmp"] / "rb.jsonl", set())
    setup["a"] = _repeated_file(setup["tmp"] / "ra.jsonl", set(setup["held"][:30]))
    setup["b"] = _repeated_file(setup["tmp"] / "rc.jsonl", set(setup["held"][:20]))
    code, data, _ = _verdict(setup, capsys, "a", "b", extra=("--repeated",))
    assert code == 2
    assert "one candidate per verdict" in data["error"]["message"]
    assert json.loads(setup["manifest"].read_text(encoding="utf-8"))["log"] == []


def test_a_repeated_verdict_does_not_depend_on_the_resample_count(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    """The verdict's interval is not a bootstrap, so the resample count can't thin its tails
    or change its verdict."""
    setup["baseline"] = _repeated_file(setup["tmp"] / "rb.jsonl", set())
    setup["a"] = _repeated_file(setup["tmp"] / "ra.jsonl", set(setup["held"][:30]))
    code, few, err = _verdict(
        setup, capsys, "a", extra=("--repeated", "--bootstrap-iterations", "100")
    )
    assert code == 0, err
    code, many, err = _verdict(
        setup, capsys, "a", extra=("--repeated", "--bootstrap-iterations", "5000")
    )
    assert code == 0, err
    assert (
        "paired t interval"
        in few["result"]["candidates"][0]["comparison"]["pass_rate_difference_interval"]["method"]
    )
    first = few["result"]["candidates"][0]["comparison"]["pass_rate_difference_interval"]
    second = many["result"]["candidates"][0]["comparison"]["pass_rate_difference_interval"]
    assert (first["lower"], first["upper"]) == (second["lower"], second["upper"])


def test_a_gap_in_the_log_does_not_reuse_a_verdict_number(
    setup: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    _verdict(setup, capsys, "strong")
    _verdict(setup, capsys, "weak")
    data = json.loads(setup["manifest"].read_text(encoding="utf-8"))
    data["log"] = [e for e in data["log"] if e["number"] == 2]  # verdict 1 deleted by hand
    setup["manifest"].write_text(json.dumps(data), encoding="utf-8")
    code, result, _ = _verdict(setup, capsys, "weak")
    assert code == 0
    assert result["result"]["number"] == 3
    assert _verdict(setup, capsys, "weak")[0] == 2  # two distinct verdicts are logged


def test_the_service_refuses_candidate_counts_the_command_never_sends(
    setup: dict[str, Any],
) -> None:
    from evalid.composition import create_holdout_service

    service = create_holdout_service()
    report = setup["tmp"] / "service.md"
    two = [setup["strong"], setup["weak"]]
    with pytest.raises(ValueError, match="exactly one candidate"):
        service.use("attempt", setup["manifest"], setup["baseline"], two, report, 200, 0, False)
    with pytest.raises(ValueError, match="at least one candidate"):
        service.use("verdict", setup["manifest"], setup["baseline"], [], report, 200, 0, False)
    assert not report.exists()
