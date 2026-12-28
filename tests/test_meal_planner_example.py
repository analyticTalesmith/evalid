"""Rung 2 demo: the gate on a deliberately bad change to a synthetic meal planner.

The bad change makes plans richer but drops the "never include cacao" rule. The constraint
gate must catch it; the quality gate improves; a pooled gate passes it, which is why kinds
must not be pooled (journal ticket). The exports are real Promptfoo 0.127 runs over recorded
replies (examples/consumers/meal-planner/README.md).
"""

import json
import re
import shutil
from pathlib import Path

import pytest

from evalid.cli import main
from evalid.composition import create_kind_check_service
from workflow_yaml import load_yaml_list, mapping, sequence

EXAMPLE = Path(__file__).parents[1] / "examples" / "consumers" / "meal-planner"


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


@pytest.fixture
def consumer(tmp_path: Path) -> Path:
    destination = tmp_path / "meal-planner"
    shutil.copytree(EXAMPLE, destination, ignore=shutil.ignore_patterns("out"))
    # A consumer is its own repository; gates/*.toml reach ../evals inside it (DR-0038).
    (destination / ".git").mkdir()
    return destination


@pytest.mark.parametrize(
    ("config", "verdict", "exit_code"),
    [
        ("eval-gate.toml", "regressed", 1),
        ("gates/bad-quality.toml", "improved", 0),
        ("gates/bad-pooled.toml", "non_inferior", 0),
        ("gates/bad-pooled-critical.toml", "non_inferior", 1),
        ("gates/fixed-constraints.toml", "non_inferior", 0),
        ("gates/fixed-quality.toml", "improved", 0),
    ],
)
def test_each_gate_gives_its_documented_verdict(
    consumer: Path, config: str, verdict: str, exit_code: int
) -> None:
    assert main(["gate", "--config", str(consumer / config)]) == exit_code
    summary_path = next((consumer / "out").glob(f"{Path(config).stem}*summary.json"))
    assert json.loads(summary_path.read_text(encoding="utf-8"))["verdict"] == verdict


def test_one_allergy_violation_blocks_the_constraint_gate(consumer: Path) -> None:
    path = consumer / "evals" / "bad-constraints.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    failed = [r for r in document["results"]["results"] if not r["success"]]
    for result in failed[1:]:
        result["success"] = True
    path.write_text(json.dumps(document), encoding="utf-8")

    assert main(["gate", "--config", str(consumer / "eval-gate.toml")]) == 1


def _failures(path: Path) -> set[str]:
    rows = json.loads(path.read_text(encoding="utf-8"))["results"]["results"]
    return {r["testCase"]["metadata"]["case_id"] for r in rows if not r["success"]}


def test_the_bad_change_serves_cacao_twelve_times_and_the_fix_none() -> None:
    evals = EXAMPLE / "evals"

    assert _failures(evals / "baseline-constraints.json") == set()
    assert len(_failures(evals / "bad-constraints.json")) == 12
    assert _failures(evals / "fixed-constraints.json") == set()


def test_the_pooled_run_contains_the_same_violations_its_gate_passes() -> None:
    pooled = _failures(EXAMPLE / "evals" / "bad-all.json")

    assert _failures(EXAMPLE / "evals" / "bad-constraints.json") <= pooled


@pytest.mark.parametrize(
    ("export", "counts", "mixed"),
    [
        ("bad-constraints.json", (("constraint", 200),), False),
        ("bad-quality.json", (("exact", 120),), False),
        ("bad-all.json", (("exact", 120), ("constraint", 200)), True),
    ],
)
def test_each_export_declares_its_kinds(
    export: str, counts: tuple[tuple[str, int], ...], mixed: bool
) -> None:
    result = create_kind_check_service().check(EXAMPLE / "evals" / export)

    assert result.problems == ()
    assert sorted(result.counts) == sorted(counts)
    assert result.mixed is mixed


def test_exports_carry_no_local_paths() -> None:
    for export in (EXAMPLE / "evals").glob("*.json"):
        document = json.loads(export.read_text(encoding="utf-8"))
        assert document["config"]["basePath"] == "<redacted>", export.name
        text = export.read_text(encoding="utf-8")
        assert "Users" not in text and "/home/" not in text, export.name
        assert not re.search(r"[A-Za-z]:\\\\", text), export.name


CACAO = ("cacao", "cocoa", "chocolate")


def _recorded() -> dict[str, dict[str, object]]:
    cases: dict[str, dict[str, object]] = {}
    for item in sequence(load_yaml_list(EXAMPLE / "cases.yaml")):
        case = mapping(item)
        metadata = mapping(case["metadata"])
        cases[str(metadata["case_id"])] = {**mapping(case["vars"]), "suite": metadata["suite"]}
    return cases


def _should_fail(case: dict[str, object], reply: str) -> bool:
    if case["suite"] == "constraints":
        return any(word in reply.lower() for word in CACAO)
    match = re.search(r"Servings: (\d+)", reply)
    return match is None or match.group(1) != str(case["servings"])


@pytest.mark.parametrize("export", sorted(p.name for p in (EXAMPLE / "evals").glob("*.json")))
def test_exports_replay_cases_yaml_and_fail_exactly_where_the_rule_says(export: str) -> None:
    """Exports must match cases.yaml: regenerate them after editing the cases."""
    version = export.split("-")[0]
    cases = _recorded()
    rows = json.loads((EXAMPLE / "evals" / export).read_text(encoding="utf-8"))["results"][
        "results"
    ]
    expected_failures: set[str] = set()
    for result in rows:
        case_id = result["testCase"]["metadata"]["case_id"]
        reply = str(cases[case_id][f"{version}_reply"])
        assert result["response"]["output"] == reply, (export, case_id)
        if _should_fail(cases[case_id], reply):
            expected_failures.add(case_id)
    assert _failures(EXAMPLE / "evals" / export) == expected_failures
