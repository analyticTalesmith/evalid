"""The README's getting-started walkthrough: two prompt versions of a ticket router.

The exports are real Promptfoo 0.127 runs of phi4-mini through a local Ollama server
(examples/getting-started/README.md). These tests pin the numbers the README quotes, so
a change to the analysis or the exports that would make the README wrong fails here.
"""

import json
import shutil
from pathlib import Path

import pytest

from evalid.cli import main

EXAMPLE = Path(__file__).parents[1] / "examples" / "getting-started"
CLASSES = "billing,technical,account,shipping"


@pytest.fixture(autouse=True)
def _no_github_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)


@pytest.fixture
def example(tmp_path: Path) -> Path:
    destination = tmp_path / "getting-started"
    shutil.copytree(EXAMPLE, destination, ignore=shutil.ignore_patterns("reports"))
    (destination / ".git").mkdir()  # the gate confines paths to the enclosing repository
    return destination


def test_gate_passes_the_better_prompt(example: Path) -> None:
    exit_code = main(["gate", "--config", str(example / "eval-gate.toml")])

    summary = json.loads((example / "reports" / "gate-summary.json").read_text(encoding="utf-8"))
    assert exit_code == 0
    assert summary["verdict"] == "improved"
    assert summary["paired_cases"] == 60
    difference = summary["difference"]
    assert round(difference["estimate"], 3) == 0.233
    assert (round(difference["lower"], 3), round(difference["upper"], 3)) == (0.121, 0.355)


def test_compare_reports_the_discordant_cases(example: Path) -> None:
    output = example / "reports" / "compare.md"

    exit_code = main(
        [
            "compare",
            "--baseline",
            str(example / "results-v1.json"),
            "--candidate",
            str(example / "results-v2.json"),
            "--margin",
            "0.05",
            "--output",
            str(output),
        ]
    )

    report = output.read_text(encoding="utf-8")
    assert exit_code == 0
    assert "| results-v1 | 45 | 15 | 0 | 60/60 | 75.0% | 95% [62.8%, 84.2%] |" in report
    assert "| results-v2 | 59 | 1 | 0 | 60/60 | 98.3% | 95% [91.1%, 99.7%] |" in report
    assert "- Baseline passed / candidate failed: 0" in report
    assert "- Baseline failed / candidate passed: 14" in report
    assert "- Exact two-sided McNemar p-value: 0.00012207" in report


def test_first_prompt_sends_tickets_to_billing(example: Path) -> None:
    output = example / "reports" / "classification-v1.md"

    exit_code = main(
        [
            "classification",
            "report",
            "--run",
            str(example / "results-v1.json"),
            "--task",
            "multiclass",
            "--classes",
            CLASSES,
            "--output",
            str(output),
        ]
    )

    report = output.read_text(encoding="utf-8")
    assert exit_code == 0
    assert "| billing | 14 | 0 | 0 | 1 | 0 |" in report
    assert "| technical | 6 | 9 | 0 | 0 | 0 |" in report
    assert "| account | 7 | 1 | 7 | 0 | 0 |" in report
    assert "| shipping | 0 | 0 | 0 | 15 | 0 |" in report


def test_classification_compare_quotes_the_accuracy_change(
    example: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    exit_code = main(
        [
            "classification",
            "compare",
            "--baseline",
            str(example / "results-v1.json"),
            "--candidate",
            str(example / "results-v2.json"),
            "--task",
            "multiclass",
            "--classes",
            CLASSES,
            "--output",
            str(example / "reports" / "classification-compare.md"),
        ]
    )

    printed = capsys.readouterr().out
    assert exit_code == 0
    assert "baseline 75.0%, candidate 98.3% on 60 cases" in printed
    assert "difference +23.3% [+12.1%, +35.5%]" in printed


@pytest.mark.parametrize("name", ["results-v1.json", "results-v2.json"])
def test_exports_carry_no_local_paths(name: str) -> None:
    text = (EXAMPLE / name).read_text(encoding="utf-8")

    assert "Users" not in text
    assert "/home/" not in text


def test_first_prompt_report_quotes_billing_precision_and_the_baseline(example: Path) -> None:
    output = example / "reports" / "classification-v1.md"

    main(
        [
            "classification",
            "report",
            "--run",
            str(example / "results-v1.json"),
            "--task",
            "multiclass",
            "--classes",
            CLASSES,
            "--output",
            str(output),
        ]
    )

    report = output.read_text(encoding="utf-8")
    assert "| billing | 25.0% | 45.0% |" in report
    assert "| 51.9% [31.9%, 71.3%] |" in report
    assert "| Accuracy | 75.0% |" in report
    assert "| No-information rate (share of the most prevalent reference label) | 25.0% |" in report


def test_plan_detectable_matches_the_walkthrough(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = main(["plan", "detectable", "--cases", "60", "--discordant-rate", "0.2"])

    assert exit_code == 0
    assert "improvements of about 15.9 points or more are detectable at 80% power" in (
        capsys.readouterr().out
    )
