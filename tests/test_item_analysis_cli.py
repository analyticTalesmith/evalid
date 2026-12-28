"""DR-0022 end to end: item scores CSV -> item analysis report; the item scores contract."""

from pathlib import Path

import pytest

from evalid.adapters.item_scores_csv import CsvItemScoresReader
from evalid.adapters.markdown_item_report import MarkdownItemReportWriter
from evalid.cli import main
from evalid.domain.item_analysis import ItemScore, ItemScoreSet, ItemSetup
from evalid.statistics.item_analysis import analyze_items

EXAMPLE = Path(__file__).parents[1] / "examples" / "item-analysis" / "item-scores.csv"


def _run(tmp_path: Path, *extra: str) -> tuple[int, str]:
    output = tmp_path / "item-analysis.md"
    code = main(["item-analysis", "--output", str(output), *extra])
    return code, output.read_text(encoding="utf-8") if output.exists() else ""


def test_example_reproduces_its_readme(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, report = _run(tmp_path, "--scores", str(EXAMPLE))
    assert code == 0
    out = capsys.readouterr().out
    assert "Cronbach's alpha 0.767 [0.679, 0.837] over 7 items and 80 complete subjects." in out
    assert "safe: weak, raises alpha, near ceiling" in out
    assert "| accuracy | 3.062 | 1.162 | 0.712 | [0.584, 0.806] | 0.680 | — |" in report
    assert "| length | 2.913 | 0.750 | 0.052 | [-0.170, 0.268] | 0.806 | weak, raises alpha |" in (
        report
    )
    assert "- **length:** correlates below 0.2" in report
    assert "capitalises on chance" in report


def test_excluding_items_reproduces_the_readme(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, report = _run(
        tmp_path, "--scores", str(EXAMPLE), "--exclude-item", "length", "--exclude-item", " safe"
    )
    assert code == 0
    assert "0.840 [0.776, 0.889]" in capsys.readouterr().out
    assert "**Excluded items:** length, safe (160 scores)." in report


def test_analysis_errors_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = _run(tmp_path, "--scores", str(EXAMPLE), "--exclude-item", "speed")
    assert code == 2
    assert "'speed'" in capsys.readouterr().err


def _write(tmp_path: Path, text: str) -> Path:
    source = tmp_path / "items.csv"
    source.write_bytes(text.encode("utf-8"))
    return source


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("subject_id,item_id\ns,q\n", "missing the required column 'score'"),
        ("subject_id,item_id,score,rater\ns,q,1,a\n", "Unknown column 'rater'"),
        ("subject_id,item_id,score,score\ns,q,1,1\n", "appears more than once"),
        ("subject_id,item_id,score\ns,q,1,2\n", "line 2 has 4 fields"),
        ("subject_id,item_id,score\n,q,1\n", "line 2: subject_id is blank"),
        ("subject_id,item_id,score\ns,,1\n", "line 2: item_id is blank"),
        ("subject_id,item_id,score\ns,q,high\n", "line 2: score 'high' is not a plain decimal"),
        ("subject_id,item_id,score\ns,q,nan\n", "line 2: score 'nan' is not a plain decimal"),
        ("subject_id,item_id,score\ns,q,1_000\n", "line 2: score '1_000' is not a plain"),
        ("subject_id,item_id,score\ns,q,1\ns,q,2\n", "line 3: subject 's' already has"),
        ("subject_id,item_id,score\ns,q,\n", "has no scores"),
        ("", "no header row"),
    ],
)
def test_reader_refusals(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        CsvItemScoresReader().read(_write(tmp_path, text))


def test_reader_accepts_bom_crlf_and_blanks(tmp_path: Path) -> None:
    text = "\ufeffsubject_id,item_id,score\r\ns1,q1,3\r\ns1,q2,\r\n\r\ns2,q1,0.5\r\n"
    data = CsvItemScoresReader().read(_write(tmp_path, text))
    assert data.blank_scores == 1
    assert data.scores == (ItemScore("s1", "q1", "3"), ItemScore("s2", "q1", "0.5"))
    assert data.subjects == ("s1", "s2")


def test_blank_only_subjects_count_as_dropped(tmp_path: Path) -> None:
    rows = ["subject_id,item_id,score"]
    rows += [f"s{i},{q},{(i * (j + 2)) % 5}" for i in range(10) for j, q in enumerate("abc")]
    rows += ["empty,a,", "empty,b,", "empty,c,"]
    data = CsvItemScoresReader().read(_write(tmp_path, "\n".join(rows) + "\n"))
    result = analyze_items(data, ItemSetup(), 0.95)
    assert (result.subjects, result.dropped_subjects, result.blank_scores) == (10, 1, 3)
    report = MarkdownItemReportWriter().render(result)
    assert "1 incomplete subject left out" in report


def test_not_utf8_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "items.csv"
    source.write_bytes("subject_id,item_id,score\né,q,1\n".encode("cp1252"))
    with pytest.raises(ValueError, match="not UTF-8"):
        CsvItemScoresReader().read(source)


def test_binary_report_and_escaping() -> None:
    rows = [
        ItemScore(f"s{i}", item, str(int((i + offset) % 4 != 0)))
        for i in range(12)
        for item, offset in (("a|b", 0), ("c", 1), ("d", 0))
    ]
    result = analyze_items(ItemScoreSet("items", tuple(rows), 0), ItemSetup(), 0.95)
    report = MarkdownItemReportWriter().render(result)
    assert "Cronbach's α (KR-20)" in report
    assert "| Item | Share scoring 1 |" in report
    assert "a\\|b" in report
    assert "equals KR-20" in report


def test_two_items_note_and_no_flags_wording() -> None:
    rows = [
        ItemScore(f"s{i}", item, str(i + shift))
        for i in range(40)
        for item, shift in (("x", 0), ("y", i % 3))
    ]
    result = analyze_items(ItemScoreSet("items", tuple(rows), 0), ItemSetup(), 0.95)
    assert result.items[0].alpha_if_deleted is None
    report = MarkdownItemReportWriter().render(result)
    assert "No item is flagged." in report
    assert "With 2 items" in report
