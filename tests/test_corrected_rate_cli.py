"""DR-0016 end to end: judge calibration files and a judge-scored suite -> corrected rate."""

from pathlib import Path

import pytest

from evalid.cli import main

EXAMPLE = Path(__file__).parents[1] / "examples" / "judge"


def _args(output: Path, suite: Path, *extra: str) -> list[str]:
    return [
        "corrected-rate",
        "--suite",
        str(suite),
        "--holdout",
        str(EXAMPLE / "holdout.csv"),
        "--calibration",
        str(EXAMPLE / "calibration.csv"),
        "--judge",
        "judge-v1",
        "--reference",
        "adjudicated",
        "--positive",
        "fail",
        "--judge-version",
        "synthetic judge v1 (example)",
        "--rubric",
        str(EXAMPLE / "allergen-rubric.md"),
        "--prompt",
        str(EXAMPLE / "judge-prompt.txt"),
        "--output",
        str(output),
        *extra,
    ]


def test_corrected_rate_on_the_example_suite(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "corrected.md"
    assert main(_args(output, EXAMPLE / "suite.csv")) == 0
    out = capsys.readouterr().out
    assert (
        "400 suite cases: apparent pass rate 64.5%; corrected pass rate 65.3% [55.7%, 73.7%]" in out
    )
    # The generator knows the truth: 134 of 400 plans unsafe, a true pass rate of 66.5%.
    report = output.read_text(encoding="utf-8")
    assert "# Judge-corrected pass rate" in report
    assert "Lang-Reiczigel" in report and "Rogan-Gladen" in report
    assert "| Apparent pass rate (judge verdicts as given) |" in report
    assert "| Corrected pass rate |" in report
    assert "| Corrected failure rate |" in report
    assert "SHA-256" in report
    assert "case mix" in report
    assert "not proof of validity" in report


def test_suite_with_unmapped_labels_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    suite = tmp_path / "suite.csv"
    suite.write_text("case_id,rater,rating\ns1,judge-v1,fail\ns2,judge-v1,timeout\n", "utf-8")
    assert main(_args(tmp_path / "c.md", suite)) == 2
    assert "'timeout'" in capsys.readouterr().err
