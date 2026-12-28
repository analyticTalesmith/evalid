"""US-74, DR-0056: run the wheel recipe's own steps in a consumer repository, with real
Promptfoo and no model (its echo provider).

Needs Linux or macOS, this checkout's `npm ci`, and a built wheel named by EVALID_WHEEL:

    uv build --wheel && EVALID_WHEEL=dist/evalid-*.whl uv run pytest tests/test_ci_recipe.py
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from workflow_yaml import load_workflow, mapping, sequence

ROOT = Path(__file__).parents[1]
RECIPE = ROOT / "examples" / "ci" / "eval-gate.yml"
DRIFT_RECIPE = ROOT / "examples" / "ci" / "drift-nightly.yml"
WHEEL = os.environ.get("EVALID_WHEEL")

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or not WHEEL or not (ROOT / "node_modules" / "promptfoo").exists(),
    reason="needs a POSIX system, node_modules and EVALID_WHEEL",
)


def _write_suite(consumer: Path, wrong: int, extra: int = 0) -> None:
    """A suite of 200 cases whose echoed answer is wrong for the first `wrong` of them."""
    tests = [
        {
            "vars": {"question": f"Question {i}"},
            "assert": [{"type": "contains", "value": f"Question {i} answered"}],
            "metadata": {"case_id": f"case-{i}"},
        }
        for i in range(200 + extra)
    ]
    (consumer / "tests.json").write_text(json.dumps(tests), encoding="utf-8")
    # The prompt is the thing under test: this one answers all but the first `wrong` questions.
    prompt = (
        "{% set n = question.split(' ')[1] | int %}"
        f"{{{{ question }}}} {{% if n >= {wrong} %}}answered{{% else %}}missed{{% endif %}}"
    )
    (consumer / "prompt.txt").write_text(prompt, encoding="utf-8")
    (consumer / "promptfooconfig.yaml").write_text(
        "prompts: [file://prompt.txt]\nproviders: [echo]\ntests: file://tests.json\n", "utf-8"
    )


@pytest.fixture
def consumer(tmp_path: Path) -> Path:
    assert WHEEL is not None
    folder = tmp_path / "consumer"
    (folder / "tools").mkdir(parents=True)
    (folder / ".git").mkdir()
    shutil.copy(WHEEL, folder / "tools")
    (folder / "node_modules").symlink_to(ROOT / "node_modules")
    (folder / "eval-gate.toml").write_text(
        'name = "consumer"\n[gate]\nbaseline = "evals/baseline.jsonl"\n'
        'candidate = "out/candidate.json"\nreport = "out/gate-report.md"\n'
        'summary = "out/gate-summary.json"\nmargin = 0.05\n',
        encoding="utf-8",
    )
    return folder


def _run_steps(
    consumer: Path, *names: str, recipe: Path = RECIPE, job_name: str = "gate"
) -> dict[str, int]:
    """Run the recipe's named steps as Actions would, stopping at the first failure."""
    job = mapping(mapping(load_workflow(recipe)["jobs"])[job_name])
    scripts = {
        str(mapping(step)["name"]): str(mapping(step)["run"])
        for step in sequence(job["steps"])
        if "run" in mapping(step)
    }
    home = consumer.parent
    environment = {
        **os.environ,
        **{key: str(value) for key, value in mapping(job["env"]).items()},
        "RUNNER_TEMP": str(home),
        "GITHUB_REF_NAME": "main",
        "PROMPTFOO_CONFIG_DIR": str(home / "promptfoo"),
        "GITHUB_OUTPUT": str(home / "output.txt"),
        "GITHUB_STEP_SUMMARY": str(home / "summary.md"),
    }
    codes: dict[str, int] = {}
    for name in names:
        done = subprocess.run(
            ["/bin/bash", "-e", "-o", "pipefail", "-c", scripts[name]],
            cwd=consumer,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        codes[name] = done.returncode
        print(name, done.returncode, done.stdout[-1500:], done.stderr[-1500:])
        if done.returncode:
            break
    return codes


def test_the_recipe_gates_a_consumer_end_to_end(consumer: Path) -> None:
    evalid = consumer.parent / "evalid" / "bin" / "evalid"
    comment = "Write the pull-request comment"
    _write_suite(consumer, wrong=20)
    first = _run_steps(consumer, "Install Evalid", "Run the suite", "Gate")
    assert first == {"Install Evalid": 0, "Run the suite": 0, "Gate": 2}  # no baseline yet
    subprocess.run([evalid, "baseline", "accept"], cwd=consumer, check=True)

    # Tests still fail, one prompt change and three new cases: the gate runs, and passes.
    _write_suite(consumer, wrong=19, extra=3)
    assert set(_run_steps(consumer, "Run the suite", "Gate", comment).values()) == {0}
    summary = json.loads((consumer / "out" / "gate-summary.json").read_text(encoding="utf-8"))
    assert (summary["status"], summary["paired_cases"]) == ("passed", 200)
    assert summary["suite_changes"]["added"] == 3
    assert "Evalid" in (consumer / "out" / "comment.md").read_text(encoding="utf-8")

    _write_suite(consumer, wrong=80)
    assert _run_steps(consumer, "Run the suite", "Gate") == {"Run the suite": 0, "Gate": 1}
    assert _run_steps(consumer, comment) == {comment: 0}
    assert "blocked" in (consumer / "out" / "comment.md").read_text(encoding="utf-8")


def test_a_suite_that_crashes_stops_the_recipe(consumer: Path) -> None:
    _write_suite(consumer, wrong=0)
    (consumer / "tests.json").write_text("{ not json", encoding="utf-8")
    codes = _run_steps(consumer, "Run the suite", "Gate")
    assert codes["Run the suite"] != 0 and "Gate" not in codes
    assert not (consumer / "out" / "candidate.json").exists()


def _git(folder: Path, *arguments: str) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    git = shutil.which("git")
    assert git is not None
    done = subprocess.run(
        [git, *who, *arguments], cwd=folder, check=True, capture_output=True, text=True
    )
    return done.stdout


def test_the_drift_recipe_records_alerts_and_keeps_the_series(consumer: Path) -> None:
    # A model that gets worse without any change to the suite, its prompt or its name.
    model = """const fs = require("fs");
module.exports = class {
  id() { return "hosted-model"; }
  async callApi(prompt) {
    const wrong = Number(fs.readFileSync("wrong.txt", "utf8"));
    return { output: Number(prompt.split(" ")[1]) >= wrong ? `${prompt} answered` : prompt };
  }
};
"""
    _write_suite(consumer, wrong=0)
    (consumer / "model.js").write_text(model, encoding="utf-8")
    (consumer / "prompt.txt").write_text("{{ question }}", encoding="utf-8")
    config = consumer / "promptfooconfig.yaml"
    config.write_text(config.read_text("utf-8").replace("[echo]", "[file://model.js]"), "utf-8")

    def night(wrong: int) -> int:
        (consumer / "wrong.txt").write_text(str(wrong), encoding="utf-8")
        names = ("Run the suite", "Check for drift")
        codes = _run_steps(consumer, *names, recipe=DRIFT_RECIPE, job_name="drift")
        assert codes["Run the suite"] == 0
        return codes["Check for drift"]

    assert _run_steps(consumer, "Install Evalid") == {"Install Evalid": 0}
    assert night(20) == 0
    series = consumer / "evals" / "nightly.csv"
    header, first = series.read_text(encoding="utf-8").splitlines()
    # Twenty earlier nights of the same suite, so tonight's run is the first after the baseline.
    _, value, *rest = first.split(",")
    assert (float(value), rest[0]) == (0.9, "pass_rate")
    earlier = [
        ",".join([f"2026-01-{day:02}T03:17:00+00:00", str(0.9 + 0.005 * (day % 3 - 1)), *rest])
        for day in range(1, 21)
    ]
    series.write_text("\n".join([header, *earlier, first]) + "\n", encoding="utf-8")
    assert night(20) == 0
    assert night(60) == 1
    (consumer / "prompt.txt").write_text("{{ question }} please", encoding="utf-8")
    assert night(20) == 2  # a changed prompt is a different setup, so nothing is recorded
    assert len(series.read_text(encoding="utf-8").splitlines()) == 24
    (consumer / "prompt.txt").write_text("{{ question }}", encoding="utf-8")
    assert night(60) == 1
    assert len(series.read_text(encoding="utf-8").splitlines()) == 25
    assert _run_steps(consumer, "Show the report", recipe=DRIFT_RECIPE, job_name="drift")
    assert "**Alert:**" in (consumer.parent / "summary.md").read_text(encoding="utf-8")

    # The second job, in a fresh clone of the repository, with the series handed over.
    remote, clone = consumer.parent / "remote.git", consumer.parent / "clone"
    _git(consumer.parent, "init", "-q", "--bare", "-b", "main", str(remote))
    _git(consumer.parent, "clone", "-q", str(remote), str(clone))
    _git(clone, "checkout", "-q", "-b", "main")
    _git(clone, "commit", "-q", "--allow-empty", "-m", "start")
    _git(clone, "push", "-q", "-u", "origin", "main")
    commit = "Commit the series"

    def keep() -> dict[str, int]:
        return _run_steps(clone, commit, recipe=DRIFT_RECIPE, job_name="keep")

    assert keep() == {commit: 0}  # nothing handed over
    assert _git(remote, "rev-list", "--count", "main").strip() == "1"
    # Someone pushes while the suite runs, so the job's checkout is behind.
    other = consumer.parent / "other"
    _git(consumer.parent, "clone", "-q", str(remote), str(other))
    _git(other, "commit", "-q", "--allow-empty", "-m", "meanwhile")
    _git(other, "push", "-q", "origin", "HEAD:main")
    (consumer.parent / "series").mkdir()
    shutil.copy(series, consumer.parent / "series" / "nightly.csv")
    for _ in range(2):  # the second time there is nothing new
        assert keep() == {commit: 0}
    assert _git(remote, "rev-list", "--count", "main").strip() == "3"
    assert _git(remote, "show", "main:evals/nightly.csv") == series.read_text(encoding="utf-8")

    # A series someone edited meanwhile isn't overwritten.
    _git(other, "pull", "-q", "origin", "main")
    (other / "evals" / "nightly.csv").write_text(header + "\n", encoding="utf-8")
    _git(other, "commit", "-q", "-am", "start again")
    _git(other, "push", "-q", "origin", "HEAD:main")
    (other / "evals" / "nightly.csv").write_text(f"{header}\n{earlier[3]}\n", encoding="utf-8")
    _git(other, "commit", "-q", "-am", "keep one row")
    _git(other, "push", "-q", "origin", "HEAD:main")
    assert keep() == {commit: 1}
    assert len(_git(remote, "show", "main:evals/nightly.csv").splitlines()) == 2
