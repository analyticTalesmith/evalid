"""US-25 end to end: ratings CSVs, rubric and prompt files -> judge calibration report."""

import hashlib
from pathlib import Path

import pytest

from evalid.cli import main

PROMPT_TEXT = "You are a strict reviewer. Private example: patient record 4471."
RUBRIC_TEXT = "fail if the plan contains cacao, cocoa or chocolate."


def _csv(path: Path, rows: list[tuple[str, str, str, str]]) -> Path:
    lines = ["case_id,rater,rating,case_type"] + [",".join(row) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _files(tmp_path: Path) -> dict[str, Path]:
    holdout: list[tuple[str, str, str, str]] = []
    plan = [("fail", "fail")] * 40 + [("fail", "pass")] * 8 + [("pass", "fail")] * 6
    plan += [("pass", "pass")] * 66
    for index, (human, judge) in enumerate(plan):
        case = f"hold-{index:03d}"
        case_type = "multi-day" if index % 3 == 0 else "single-day"
        swapped = judge if index not in (0, 1, 2) else ("pass" if judge == "fail" else "fail")
        holdout += [
            (case, "adjudicated", human, case_type),
            (case, "judge-v1", judge, case_type),
            (case, "judge-v1-swapped", swapped, case_type),
        ]
    calibration: list[tuple[str, str, str, str]] = []
    for index in range(30):
        label = "fail" if index < 12 else "pass"
        case = f"tune-{index:03d}"
        calibration += [(case, "adjudicated", label, ""), (case, "judge-v1", label, "")]
    prompt = tmp_path / "judge-prompt.txt"
    prompt.write_text(PROMPT_TEXT, encoding="utf-8")
    rubric = tmp_path / "allergen-rubric.md"
    rubric.write_text(RUBRIC_TEXT, encoding="utf-8")
    return {
        "holdout": _csv(tmp_path / "holdout.csv", holdout),
        "calibration": _csv(tmp_path / "calibration.csv", calibration),
        "prompt": prompt,
        "rubric": rubric,
    }


def _args(files: dict[str, Path], output: Path, *extra: str) -> list[str]:
    return [
        "judge",
        "--holdout",
        str(files["holdout"]),
        "--judge",
        "judge-v1",
        "--reference",
        "adjudicated",
        "--positive",
        "fail",
        "--judge-version",
        "ollama llama3.2, temperature 0",
        "--rubric",
        str(files["rubric"]),
        "--prompt",
        str(files["prompt"]),
        "--output",
        str(output),
        *extra,
    ]


def test_judge_report_covers_the_story(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = _files(tmp_path)
    output = tmp_path / "judge.md"
    code = main(
        _args(
            files,
            output,
            "--calibration",
            str(files["calibration"]),
            "--order-check",
            "judge-v1-swapped",
        )
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "hit rate 83.3%" in out and "false-alarm rate 8.3%" in out
    report = output.read_text(encoding="utf-8")
    prompt_hash = hashlib.sha256(PROMPT_TEXT.encode("utf-8")).hexdigest()
    rubric_hash = hashlib.sha256(RUBRIC_TEXT.encode("utf-8")).hexdigest()
    assert "ollama llama3.2, temperature 0" in report
    assert prompt_hash in report and rubric_hash in report
    assert "judge-prompt.txt" in report and "allergen-rubric.md" in report
    assert PROMPT_TEXT not in report and "4471" not in report and RUBRIC_TEXT not in report
    assert "120 held-out cases" in report
    assert "| Hit rate (sensitivity) | 83.3% |" in report
    assert "| False-alarm rate | 8.3% |" in report
    assert "| 40 | 8 |" in report and "| 6 | 66 |" in report
    assert "Cohen's kappa" in report and "Youden's J" in report
    assert "hold-040" in report and "hold-048" in report
    assert "| multi-day |" in report and "| single-day |" in report
    assert "Order check" in report and "3 of 120" in report
    assert "30 calibration cases" in report and "optimistic" in report
    assert "share no case ID" in report
    assert "not proof of validity" in report


def test_missing_calibration_file_is_flagged(tmp_path: Path) -> None:
    files = _files(tmp_path)
    output = tmp_path / "judge.md"
    assert main(_args(files, output)) == 0
    report = output.read_text(encoding="utf-8")
    assert "No calibration file was given" in report


def test_overlapping_calibration_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = _files(tmp_path)
    code = main(_args(files, tmp_path / "j.md", "--calibration", str(files["holdout"])))
    assert code == 2
    assert "shares 120 case ID(s)" in capsys.readouterr().err


def test_missing_prompt_file_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    files = _files(tmp_path)
    files["prompt"] = tmp_path / "absent.txt"
    assert main(_args(files, tmp_path / "j.md")) == 2
    assert "absent.txt" in capsys.readouterr().err


def test_required_setup_options(tmp_path: Path) -> None:
    files = _files(tmp_path)
    args = _args(files, tmp_path / "j.md")
    index = args.index("--judge-version")
    with pytest.raises(SystemExit):
        main(args[:index] + args[index + 2 :])


def test_fingerprint_ignores_line_ending_style(tmp_path: Path) -> None:
    from evalid.adapters.fingerprint import Sha256Fingerprinter

    unix = tmp_path / "unix.txt"
    windows = tmp_path / "windows.txt"
    unix.write_bytes(b"line one\nline two\n")
    windows.write_bytes(b"line one\r\nline two\r\n")
    first = Sha256Fingerprinter().fingerprint(unix)
    second = Sha256Fingerprinter().fingerprint(windows)
    assert (first.size, first.sha256) == (second.size, second.sha256)
    assert first.sha256 == hashlib.sha256(b"line one\nline two\n").hexdigest()


def test_judge_example_reproduces_its_readme_figures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = Path(__file__).parents[1] / "examples" / "judge"
    output = tmp_path / "judge.md"
    code = main(
        [
            "judge",
            "--holdout",
            str(folder / "holdout.csv"),
            "--calibration",
            str(folder / "calibration.csv"),
            "--judge",
            "judge-v1",
            "--reference",
            "adjudicated",
            "--positive",
            "fail",
            "--judge-version",
            "synthetic judge v1 (example)",
            "--rubric",
            str(folder / "allergen-rubric.md"),
            "--prompt",
            str(folder / "judge-prompt.txt"),
            "--order-check",
            "judge-v1-swapped",
            "--output",
            str(output),
        ]
    )
    assert code == 0
    assert "hit rate 88.9%, false-alarm rate 7.1%; 4 missed, 6 false alarms" in (
        capsys.readouterr().out
    )
    report = output.read_text(encoding="utf-8")
    assert "| multi-day | 6 | 2 | 1 | 31 |" in report
    assert "changed on 8 of 120 cases" in report
    readme = (folder / "README.md").read_text(encoding="utf-8")
    for figure in ("88.9%", "[74.7%, 95.6%]", "7.1%", "[3.3%, 14.7%]", "0.805", "8 of 120"):
        assert figure in readme and figure in report
