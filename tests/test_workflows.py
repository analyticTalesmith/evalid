"""Local verification of the GitHub workflows while Actions are disabled (DR-0004, DR-0007)."""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from promptfoo_fixtures import outcome_rows, write_export
from workflow_yaml import load_workflow, mapping, sequence

ROOT = Path(__file__).parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
GATE_WORKFLOW = ROOT / ".github" / "workflows" / "eval-gate.yml"
PINNED = re.compile(r"^[\w.-]+/[\w.-]+(/[\w./-]+)?@[0-9a-f]{40}$")


def _steps(workflow: dict[str, object]) -> list[dict[str, object]]:
    return [
        mapping(step)
        for job in mapping(workflow["jobs"]).values()
        for step in sequence(mapping(job).get("steps", []))
    ]


def test_there_are_workflows_to_check() -> None:
    assert {path.name for path in WORKFLOWS} >= {"eval-gate.yml", "ci.yml"}


@pytest.mark.parametrize("path", WORKFLOWS, ids=lambda path: path.name)
def test_workflow_hygiene(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    workflow = load_workflow(path)

    assert workflow["permissions"] == {"contents": "read"}
    assert "secrets." not in text
    assert "pull_request_target" not in text
    for step in _steps(workflow):
        uses = step.get("uses")
        if isinstance(uses, str):
            assert PINNED.match(uses), f"{path.name}: {uses} is not pinned to a commit SHA"
            if uses.startswith("actions/checkout@"):
                assert mapping(step.get("with")).get("persist-credentials") is False
        run = step.get("run")
        if isinstance(run, str):
            assert "${{" not in run, f"{path.name}: pass expressions to run steps via env"


def test_gate_workflow_is_reusable_and_needs_no_secrets() -> None:
    call = mapping(mapping(load_workflow(GATE_WORKFLOW)["on"])["workflow_call"])

    assert set(mapping(call["inputs"])) == {
        "config",
        "working-directory",
        "suite-command",
        "platform-ref",
    }
    assert "secrets" not in call
    assert set(mapping(call["outputs"])) == {"verdict", "passed", "status"}
    platform_ref = mapping(mapping(call["inputs"])["platform-ref"])
    assert platform_ref.get("required") is True  # the gate code must be pinned like the file
    assert "default" not in platform_ref


def test_gate_step_calls_the_gate_command_and_uploads_even_when_blocked() -> None:
    steps = {step.get("name"): step for step in _steps(load_workflow(GATE_WORKFLOW))}

    gate_run = steps["Gate"]["run"]
    assert isinstance(gate_run, str)
    assert "evalid gate --config" in gate_run
    condition = steps["Upload the gate report"]["if"]
    assert isinstance(condition, str)
    assert "always()" in condition
    assert "steps.gate.outputs.report != ''" in condition


def _bash() -> str | None:
    candidate = shutil.which("bash")
    if candidate is None:
        return None
    if sys.platform == "win32" and "system32" in candidate.lower():
        return None  # WSL launcher, not a POSIX shell for this checkout
    return candidate


@pytest.mark.parametrize(("candidate", "expected_exit"), [([True] * 40, 0), ([False] * 40, 1)])
def test_gate_step_script_runs_against_a_synthetic_consumer(
    tmp_path: Path, candidate: list[bool], expected_exit: int
) -> None:
    """Execute the workflow's own gate command, as Actions would, with local env files."""
    bash = _bash()
    if bash is None:
        pytest.skip("bash is not available")
    steps = {step.get("name"): step for step in _steps(load_workflow(GATE_WORKFLOW))}
    script = steps["Gate"]["run"]
    assert isinstance(script, str)
    consumer = tmp_path / "consumer"
    (consumer / "evals").mkdir(parents=True)
    write_export(consumer / "evals" / "baseline.json", outcome_rows([True] * 32 + [False] * 8))
    write_export(consumer / "evals" / "candidate.json", outcome_rows(candidate))
    (consumer / "eval-gate.toml").write_text(
        'name = "workflow-check"\n[gate]\nbaseline = "evals/baseline.json"\n'
        'candidate = "evals/candidate.json"\nreport = "out/gate-report.md"\n'
        'summary = "out/gate-summary.json"\nmargin = 0.05\nbootstrap_iterations = 100\n',
        encoding="utf-8",
    )
    github_output = tmp_path / "github-output.txt"
    environment = {
        **os.environ,
        "GATE_CONFIG": "eval-gate.toml",
        "PLATFORM_DIR": str(ROOT),
        "GITHUB_OUTPUT": str(github_output),
        "GITHUB_STEP_SUMMARY": str(tmp_path / "step-summary.md"),
        "UV_OFFLINE": "1",
    }

    completed = subprocess.run(
        [bash, "-c", script],
        cwd=consumer,
        env=environment,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )

    assert completed.returncode == expected_exit, completed.stderr
    outputs = github_output.read_text(encoding="utf-8")
    assert ("passed=true" if expected_exit == 0 else "passed=false") in outputs
    assert (consumer / "out" / "gate-report.md").exists()


# --- US-74: failing tests reach the gate, and the wheel recipe --------------------------------

RECIPE = ROOT / "examples" / "ci" / "eval-gate.yml"
DRIFT_RECIPE = ROOT / "examples" / "ci" / "drift-nightly.yml"


@pytest.mark.parametrize("path", [GATE_WORKFLOW, RECIPE], ids=["reusable", "recipe"])
def test_failing_tests_do_not_stop_the_job_before_the_gate(path: Path) -> None:
    jobs = mapping(load_workflow(path)["jobs"])
    environment = mapping(mapping(jobs["gate"])["env"])
    assert environment["PROMPTFOO_FAILED_TEST_EXIT_CODE"] == "0"


def test_the_recipe_passes_the_same_hygiene_checks() -> None:
    test_workflow_hygiene(RECIPE)


# --- US-76: the nightly drift recipe ----------------------------------------------------------


def test_the_drift_recipe_writes_only_from_the_job_that_runs_no_suite() -> None:
    text = DRIFT_RECIPE.read_text(encoding="utf-8")
    workflow = load_workflow(DRIFT_RECIPE)
    jobs = {name: mapping(job) for name, job in mapping(workflow["jobs"]).items()}
    assert workflow["permissions"] == {"contents": "read"}
    assert "permissions" not in jobs["drift"]
    assert jobs["keep"]["permissions"] == {"contents": "write"}
    assert "secrets." not in text and "pull_request" not in text
    assert mapping(jobs["drift"]["env"])["SERIES"] == mapping(jobs["keep"]["env"])["SERIES"]
    for name, job in jobs.items():
        for step in map(mapping, sequence(job["steps"])):
            uses, run = str(step.get("uses", "")), str(step.get("run", ""))
            assert not uses or PINNED.match(uses)
            assert "${{" not in run
            if name == "keep":
                assert not any(tool in run for tool in ("npm", "npx", "evalid", "uv "))
            elif uses.startswith("actions/checkout@"):
                assert mapping(step["with"])["persist-credentials"] is False
