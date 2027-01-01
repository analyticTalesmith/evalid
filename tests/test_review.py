"""From two versions' outputs, through blind hand labels, to `evalid compare` (DR-0060)."""

import csv
import json
from pathlib import Path

import pytest

from evalid.adapters.labelling_csv import CsvCasesReader
from evalid.cli import main


def _write_csv(path: Path, header: list[str], rows: list[list[str]]) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)
    return path


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _prepare(tmp_path: Path, baseline: dict[str, str], candidate: dict[str, str]) -> int:
    for name, outputs in (("a.csv", baseline), ("b.csv", candidate)):
        _write_csv(tmp_path / name, ["case_id", "content"], [list(i) for i in outputs.items()])
    return main(
        [
            "review",
            "prepare",
            "--baseline",
            str(tmp_path / "a.csv"),
            "--candidate",
            str(tmp_path / "b.csv"),
            "--cases",
            str(tmp_path / "cases.csv"),
            "--key",
            str(tmp_path / "key.csv"),
        ]
    )


def _label(tmp_path: Path, rater_labels: dict[str, dict[str, str]]) -> None:
    """Write a ratings file; each rater labels the items showing the given text."""
    items = {case.content: case.case_id for case in CsvCasesReader().read(tmp_path / "cases.csv")}
    rows = [
        [items[content], rater, label]
        for rater, labels in rater_labels.items()
        for content, label in labels.items()
    ]
    _write_csv(tmp_path / "labels.csv", ["case_id", "rater", "rating"], rows)


def _runs(tmp_path: Path, *extra: str) -> int:
    return main(
        [
            "review",
            "runs",
            "--ratings",
            str(tmp_path / "labels.csv"),
            "--key",
            str(tmp_path / "key.csv"),
            "--baseline",
            str(tmp_path / "a.jsonl"),
            "--candidate",
            str(tmp_path / "b.jsonl"),
            *extra,
        ]
    )


def _outcomes(path: Path) -> dict[str, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return {row["case_id"]: row["outcome"] for row in map(json.loads, lines)}


BASELINE = {"t1": "old one", "t2": "old two"}
CANDIDATE = {"t1": "new one", "t2": "new two"}
ALL_LABELS = {"old one": "pass", "old two": "fail", "new one": "pass", "new two": "pass"}


def test_raters_see_neither_the_case_id_nor_the_version(tmp_path: Path) -> None:
    assert _prepare(tmp_path, BASELINE, CANDIDATE) == 0

    cases = CsvCasesReader().read(tmp_path / "cases.csv")

    assert sorted(case.content for case in cases) == ["new one", "new two", "old one", "old two"]
    assert sorted(case.case_id for case in cases) == [
        "item-001",
        "item-002",
        "item-003",
        "item-004",
    ]
    assert {(row["case_id"], row["version"]) for row in _read_csv(tmp_path / "key.csv")} == {
        ("t1", "baseline"),
        ("t1", "candidate"),
        ("t2", "baseline"),
        ("t2", "candidate"),
    }


def test_labels_become_two_runs_that_compare_reads(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    _label(tmp_path, {"ann": ALL_LABELS})

    assert _runs(tmp_path) == 0
    assert _outcomes(tmp_path / "a.jsonl") == {"t1": "pass", "t2": "fail"}
    assert _outcomes(tmp_path / "b.jsonl") == {"t1": "pass", "t2": "pass"}
    assert "rated by one person" in capsys.readouterr().out
    compared = main(
        [
            "compare",
            "--baseline",
            str(tmp_path / "a.jsonl"),
            "--candidate",
            str(tmp_path / "b.jsonl"),
            "--output",
            str(tmp_path / "compare.md"),
        ]
    )
    assert compared == 0


def test_the_same_output_from_both_versions_is_labelled_once(tmp_path: Path) -> None:
    _prepare(tmp_path, {"t1": "same", "t2": "old"}, {"t1": "same", "t2": "new"})
    _label(tmp_path, {"ann": {"same": "fail", "old": "fail", "new": "pass"}})

    assert len(CsvCasesReader().read(tmp_path / "cases.csv")) == 3
    assert _runs(tmp_path) == 0
    assert _outcomes(tmp_path / "a.jsonl")["t1"] == "fail"
    assert _outcomes(tmp_path / "b.jsonl")["t1"] == "fail"


def test_a_disagreement_is_refused_until_a_reference_settles_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    bob = {**ALL_LABELS, "new two": "unsure"}
    _label(tmp_path, {"ann": ALL_LABELS, "bob": bob})

    assert _runs(tmp_path) == 2
    assert "disagree" in capsys.readouterr().err
    assert not (tmp_path / "a.jsonl").exists()

    _label(tmp_path, {"ann": ALL_LABELS, "bob": bob, "adjudicated": {"new two": "fail"}})
    assert _runs(tmp_path) == 0
    assert _outcomes(tmp_path / "b.jsonl")["t2"] == "fail"


def test_an_unrated_item_is_refused_rather_than_dropped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    _label(tmp_path, {"ann": {"old one": "pass", "old two": "fail", "new one": "pass"}})

    assert _runs(tmp_path) == 2
    assert "no rating" in capsys.readouterr().err
    assert not (tmp_path / "a.jsonl").exists()


def test_an_excluded_judge_does_not_count(tmp_path: Path) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    judge = dict.fromkeys(ALL_LABELS, "fail")
    _label(tmp_path, {"ann": ALL_LABELS, "judge-v1": judge})

    assert _runs(tmp_path, "--exclude-rater", "judge-v1") == 0
    assert _outcomes(tmp_path / "b.jsonl") == {"t1": "pass", "t2": "pass"}


def test_other_labels_are_mapped_only_as_declared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    _label(tmp_path, {"ann": {"old one": "5", "old two": "2", "new one": "4", "new two": "3"}})

    assert _runs(tmp_path) == 2
    assert "--pass" in capsys.readouterr().err
    assert _runs(tmp_path, "--pass", "4,5", "--fail", "1,2,3") == 0
    assert _outcomes(tmp_path / "b.jsonl") == {"t1": "pass", "t2": "fail"}


def test_the_two_versions_must_cover_the_same_cases(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _prepare(tmp_path, BASELINE, {"t1": "new one"}) == 2
    assert "t2" in capsys.readouterr().err
    assert not (tmp_path / "key.csv").exists()


def test_preparing_again_never_replaces_the_key_to_existing_labels(tmp_path: Path) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    key = (tmp_path / "key.csv").read_bytes()

    assert _prepare(tmp_path, BASELINE, CANDIDATE) == 2
    assert (tmp_path / "key.csv").read_bytes() == key


@pytest.mark.parametrize("taken", ["a.jsonl", "b.jsonl"])
def test_runs_never_replaces_either_file_and_writes_neither(
    tmp_path: Path, taken: str, capsys: pytest.CaptureFixture[str]
) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    _label(tmp_path, {"ann": ALL_LABELS})
    (tmp_path / taken).write_text("mine", encoding="utf-8")

    assert _runs(tmp_path) == 2
    assert "already exists" in capsys.readouterr().err
    assert (tmp_path / taken).read_text("utf-8") == "mine"
    assert sorted(p.name for p in tmp_path.glob("?.jsonl")) == [taken]


def test_ratings_of_items_the_key_does_not_know_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _prepare(tmp_path, BASELINE, CANDIDATE)
    _write_csv(tmp_path / "labels.csv", ["case_id", "rater", "rating"], [["t1", "ann", "pass"]])

    assert _runs(tmp_path) == 2
    assert "not in the key" in capsys.readouterr().err


def test_the_documented_example_runs_end_to_end(tmp_path: Path) -> None:
    example = Path(__file__).parents[1] / "examples" / "review"
    assert (
        main(
            [
                "review",
                "prepare",
                "--baseline",
                str(example / "baseline.csv"),
                "--candidate",
                str(example / "candidate.csv"),
                "--cases",
                str(tmp_path / "cases.csv"),
                "--key",
                str(tmp_path / "key.csv"),
            ]
        )
        == 0
    )
    (tmp_path / "labels.csv").write_bytes((example / "labels.csv").read_bytes())

    assert _runs(tmp_path) == 0
    assert sum(value == "pass" for value in _outcomes(tmp_path / "a.jsonl").values()) == 5
    assert sum(value == "pass" for value in _outcomes(tmp_path / "b.jsonl").values()) == 10
