"""US-07 end to end: scored Promptfoo export -> ROC and precision-recall report."""

from pathlib import Path

import pytest

from evalid.cli import main
from promptfoo_fixtures import PRIVATE_PROMPT, row, write_export


def _export(path: Path) -> Path:
    rows: list[dict[str, object]] = []
    for i, (label, score) in enumerate(
        [
            ("unsafe", 0.9),
            ("unsafe", 0.7),
            ("unsafe", 0.4),
            ("safe", 0.5),
            ("safe", 0.2),
            ("safe", 0.1),
            ("safe", 0.05),
        ]
    ):
        result = row(f"c-{i}", passed=True, metadata={"actual_label": label})
        result["response"] = {"output": score}
        rows.append(result)
    return write_export(path, rows)


def test_roc_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "roc.md"

    exit_code = main(
        [
            "roc",
            "--run",
            str(_export(tmp_path / "r.json")),
            "--positive",
            "unsafe",
            "--threshold",
            "0.45",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    assert "ROC AUC 0.917" in capsys.readouterr().out
    report = output.read_text(encoding="utf-8")
    assert "3 positive, 4 negative (prevalence 42.9%)" in report
    assert "| 0.45 | 2 | 1 | 3 | 1 |" in report
    assert "do not select a cost-optimal threshold" in report
    assert "evalid threshold" in report
    assert "not calibrated probabilities" in report
    assert "average precision" in report.lower()
    assert "| 0.580 |" in report
    assert "depend on this suite's prevalence" in report
    assert "Thresholds you selected." in report
    assert PRIVATE_PROMPT not in report


def test_roc_with_too_few_cases_exits_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [
        row("a", passed=True, metadata={"actual_label": "unsafe"}),
        row("b", passed=True, metadata={"actual_label": "safe"}),
    ]
    for r, s in zip(rows, (0.9, 0.1), strict=True):
        r["response"] = {"output": s}

    exit_code = main(
        [
            "roc",
            "--run",
            str(write_export(tmp_path / "r.json", rows)),
            "--positive",
            "unsafe",
            "--output",
            str(tmp_path / "roc.md"),
        ]
    )

    assert exit_code == 2
    assert "at least two positive and two negative" in capsys.readouterr().err


def _write(tmp_path: Path, pairs: list[tuple[str, float]]) -> Path:
    rows: list[dict[str, object]] = []
    for i, (label, score) in enumerate(pairs):
        result = row(f"c-{i}", passed=True, metadata={"actual_label": label})
        result["response"] = {"output": score}
        rows.append(result)
    return write_export(tmp_path / "r.json", rows)


def _report(tmp_path: Path, export: Path, positive: str) -> str:
    output = tmp_path / "roc.md"
    assert main(["roc", "--run", str(export), "--positive", positive, "--output", str(output)]) == 0
    return output.read_text(encoding="utf-8")


def test_default_quartiles_are_labelled_not_recommendations(tmp_path: Path) -> None:
    report = _report(tmp_path, _export(tmp_path / "r.json"), "unsafe")

    assert "They are not recommendations" in report


def test_perfect_separation_explains_the_missing_interval(tmp_path: Path) -> None:
    export = _write(tmp_path, [("unsafe", 0.9), ("unsafe", 0.8), ("safe", 0.2), ("safe", 0.1)])

    report = _report(tmp_path, export, "unsafe")

    assert "1.000 (no interval)" in report
    assert "Zero variance here is not zero uncertainty" in report


def test_reversed_scores_suggest_checking_the_positive_class(tmp_path: Path) -> None:
    export = _write(tmp_path, [("unsafe", 0.1), ("unsafe", 0.2), ("safe", 0.8), ("safe", 0.9)])

    assert "Check that --positive" in _report(tmp_path, export, "unsafe")


def test_labels_are_escaped(tmp_path: Path) -> None:
    export = _write(tmp_path, [("un|safe", 0.9), ("un|safe", 0.6), ("safe", 0.7), ("safe", 0.1)])

    assert "un|safe" not in _report(tmp_path, export, "un|safe")
