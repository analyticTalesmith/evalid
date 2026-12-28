"""US-39 end to end: scored Promptfoo export -> threshold proposals by profile."""

from pathlib import Path

import pytest

from evalid.adapters.promptfoo_json import PromptfooScoredReader
from evalid.cli import main
from promptfoo_fixtures import PRIVATE_PROMPT, row, write_export


def _scored_row(
    case_id: str, label: str, output: object, *, profile: str | None = "balanced"
) -> dict[str, object]:
    metadata: dict[str, object] = {"actual_label": label}
    if profile is not None:
        metadata["error_cost_profile"] = profile
    result = row(case_id, passed=True, metadata=metadata)
    result["response"] = {"output": output}
    return result


def _export(path: Path, profile: str | None = "balanced", prefix: str = "") -> Path:
    positives = [0.9, 0.85, 0.8, 0.7, 0.65, 0.4]
    negatives = [0.75, 0.5, 0.3, 0.2, 0.1, 0.05]
    rows = [
        _scored_row(f"{prefix}p-{i}", "unsafe", str(score), profile=profile)
        for i, score in enumerate(positives)
    ]
    rows += [
        _scored_row(f"{prefix}n-{i}", "safe", score, profile=profile)
        for i, score in enumerate(negatives)
    ]
    return write_export(path, rows)


def test_reader_accepts_numbers_and_numeric_text_and_counts_the_rest(tmp_path: Path) -> None:
    rows = [
        _scored_row("a", "unsafe", " 0.7 "),
        _scored_row("b", "safe", 0.2),
        _scored_row("c", "safe", "high SECRET_TEXT_31"),
        _scored_row("d", "unsafe", True),
        _scored_row("e", "unsafe", "nan"),
        _scored_row("f", "unsafe", "1e999"),
        _scored_row("g", "unsafe", "inf"),
        _scored_row("h", "unsafe", 10**400),
        _scored_row("i", "unsafe", "1_000"),
        _scored_row("j", "unsafe", "\uff10.5"),
        _scored_row("k", "unsafe", "0x10"),
        _scored_row("l", "unsafe", "-2.5e-1"),
    ]

    run = PromptfooScoredReader().read(write_export(tmp_path / "r.json", rows), "unsafe")

    scores = {case.case_id: case.score for case in run.cases}
    assert scores == {
        "a": 0.7,
        "b": 0.2,
        "c": None,
        "d": None,
        "e": None,
        "f": None,
        "g": None,
        "h": None,
        "i": None,
        "j": None,
        "k": None,
        "l": -0.25,
    }
    assert run.declared_profiles == ("balanced",)
    assert "SECRET_TEXT_31" not in repr(run)


def test_unknown_positive_label_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="'safe', 'unsafe'"):
        PromptfooScoredReader().read(_export(tmp_path / "r.json"), "toxic")


def test_threshold_report_shows_every_profile_and_labels_the_choice(tmp_path: Path) -> None:
    output = tmp_path / "thresholds.md"

    exit_code = main(
        [
            "threshold",
            "--run",
            str(_export(tmp_path / "r.json", profile="must-never-miss")),
            "--positive",
            "unsafe",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    report = output.read_text(encoding="utf-8")
    assert "Declared profile: must-never-miss (suite metadata)" in report
    assert "stakeholder choice, not a statistical finding" in report
    assert "| **must-never-miss** (declared) |" in report
    assert "| balanced |" in report
    assert "| ranked-not-gated |" in report
    assert "chosen on these cases" in report
    assert "--holdout" in report
    assert "rate up to" not in report
    assert PRIVATE_PROMPT not in report


def test_threshold_report_with_a_holdout(tmp_path: Path) -> None:
    output = tmp_path / "thresholds.md"

    main(
        [
            "threshold",
            "--run",
            str(_export(tmp_path / "r.json")),
            "--holdout",
            str(_export(tmp_path / "h.json", prefix="h-")),
            "--positive",
            "unsafe",
            "--output",
            str(output),
        ]
    )

    report = output.read_text(encoding="utf-8")
    assert "## Holdout: h (cases not used to choose the thresholds)" in report
    assert "plan zero-failure" in report
    fit = report.split("## Holdout")[0]
    assert "up to" not in fit


def test_threshold_without_a_declared_profile_exits_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "thresholds.md"

    exit_code = main(
        [
            "threshold",
            "--run",
            str(_export(tmp_path / "r.json", profile=None)),
            "--positive",
            "unsafe",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 2
    assert "Declare an error-cost profile" in capsys.readouterr().err
    assert not output.exists()


def _threshold(tmp_path: Path, *extra: str) -> int:
    return main(
        [
            "threshold",
            "--positive",
            "unsafe",
            "--output",
            str(tmp_path / "thresholds.md"),
            *extra,
        ]
    )


def test_the_same_file_as_holdout_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    export = str(_export(tmp_path / "r.json"))

    assert _threshold(tmp_path, "--run", export, "--holdout", export) == 2
    assert "shares 12 case IDs" in capsys.readouterr().err


def test_a_holdout_declaring_another_profile_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    run = str(_export(tmp_path / "r.json", profile="must-never-miss"))
    holdout = str(_export(tmp_path / "h.json", profile="balanced", prefix="h-"))

    assert _threshold(tmp_path, "--run", run, "--holdout", holdout) == 2
    assert "more than one error-cost profile" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("profile", "rule"),
    [
        ("must-never-miss", "flag when score >= 0.4"),
        ("must-never-falsely-flag", "flag when score >= 0.8"),
        ("ranked-not-gated", "no gate"),
    ],
)
def test_the_declared_profile_changes_the_headline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], profile: str, rule: str
) -> None:
    run = str(_export(tmp_path / "r.json", profile=None))

    assert _threshold(tmp_path, "--run", run, "--profile", profile) == 0
    assert f"Declared profile {profile}: {rule}" in capsys.readouterr().out
    report = (tmp_path / "thresholds.md").read_text(encoding="utf-8")
    assert f"| **{profile}** (declared) |" in report


def test_labels_are_escaped_in_the_report(tmp_path: Path) -> None:
    rows = [
        _scored_row("a", "un|safe*", "0.9"),
        _scored_row("b", "safe", "0.1"),
    ]
    export = write_export(tmp_path / "r.json", rows)

    main(
        [
            "threshold",
            "--run",
            str(export),
            "--positive",
            "un|safe*",
            "--output",
            str(tmp_path / "t.md"),
        ]
    )

    report = (tmp_path / "t.md").read_text(encoding="utf-8")
    assert "un|safe*" not in report
