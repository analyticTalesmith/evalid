"""One label rule for every reader: a label is one line of at most 128 printable
characters, so invisible and direction-changing characters cannot make two case ids look
the same or reorder a report line (DR-0047 amendment, 2026-12-22)."""

import json
from pathlib import Path

import pytest

from evalid import cli
from evalid.adapters.markdown_text import code_span, escape_cell
from evalid.domain.labels import MAX_LABEL, label_shaped
from promptfoo_fixtures import write_export

UNSAFE = [
    "a\u202eb",  # right-to-left override
    "a\u2066b",  # left-to-right isolate
    "a\u200bb",  # zero-width space
    "a\u2028b",  # line separator
    "a\u0085b",  # next line (C1)
    "a\x7fb",  # delete
    "a\x00b",
    "a\tb",
    "a\u00a0b",  # no-break space
    "a\ufeffb",  # byte-order mark inside
]


@pytest.mark.parametrize("text", UNSAFE)
def test_unsafe_characters_are_not_labels(text: str) -> None:
    assert label_shaped(text) is None


@pytest.mark.parametrize("text", ["billing", "café", "数学 7", "a b", "x" * MAX_LABEL])
def test_ordinary_text_is_a_label(text: str) -> None:
    assert label_shaped(f"  {text} ") == text


def test_too_long_or_blank_is_not_a_label() -> None:
    assert label_shaped("x" * (MAX_LABEL + 1)) is None
    assert label_shaped("   ") is None


def _refused(argv: list[str], capsys: pytest.CaptureFixture[str]) -> dict[str, object]:
    code = cli.main([*argv, "--json", "-"])
    out, _ = capsys.readouterr()
    assert code == 2
    return json.loads(out)


def _compare(path: Path, tmp_path: Path) -> list[str]:
    return ["compare", "--baseline", str(path), "--candidate", str(path),
            "--output", str(tmp_path / "c.md")]  # fmt: skip


def test_jsonl_case_ids_with_a_direction_override_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "r.jsonl"
    path.write_text(json.dumps({"case_id": "q\u202e1", "outcome": "pass"}) + "\n", encoding="utf-8")
    assert "printable" in json.dumps(_refused(_compare(path, tmp_path), capsys))


def test_promptfoo_case_ids_with_delete_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    row: dict[str, object] = {
        "testCase": {"metadata": {"case_id": "q\x7f1"}},
        "provider": {"id": "echo"},
        "promptIdx": 0,
        "promptId": "p",
        "success": True,
        "score": 1.0,
    }
    path = write_export(tmp_path / "e.json", [row])
    assert "printable" in json.dumps(_refused(_compare(path, tmp_path), capsys))


@pytest.mark.parametrize("text", UNSAFE)
def test_report_cells_show_unsafe_characters_as_visible_escapes(text: str) -> None:
    for rendered in (escape_cell(text), code_span(text)):
        assert all(c.isprintable() for c in rendered), repr(rendered)
        assert f"{ord(text[1]):04x}" in rendered


def test_report_cells_keep_ordinary_unicode() -> None:
    assert escape_cell("café 数学") == "café 数学"
    assert code_span("café") == "`café`"


def test_characters_above_the_basic_plane_get_a_full_escape() -> None:
    assert "\\U000e0041" in escape_cell("a\U000e0041b").replace("\\\\", "\\")
    assert "\\U000e0041" in code_span("a\U000e0041b")


def test_a_non_printable_prediction_counts_as_invalid_not_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = [
        {"case_id": "a", "outcome": "pass", "expected": "x", "predicted": "x"},
        {"case_id": "b", "outcome": "pass", "expected": "y", "predicted": "y\u202e"},
        {"case_id": "c", "outcome": "pass", "expected": "y", "predicted": "y"},
    ]
    path = tmp_path / "k.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    argv = ["classification", "compare", "--baseline", str(path), "--candidate", str(path)]
    argv += ["--task", "binary", "--classes", "x,y", "--positive", "x"]
    code = cli.main([*argv, "--output", str(tmp_path / "k.md"), "--json", "-"])
    out, err = capsys.readouterr()
    assert code in (0, 1), err
    assert "invalid" in out
