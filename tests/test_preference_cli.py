"""DR-0020 end to end: comparisons CSV -> preference report; the comparisons contract."""

from pathlib import Path

import pytest

from evalid.adapters.comparisons_csv import CsvComparisonsReader
from evalid.cli import main

EXAMPLE = Path(__file__).parents[1] / "examples" / "preference" / "comparisons.csv"


def _run(tmp_path: Path, *extra: str) -> tuple[int, str]:
    output = tmp_path / "preference.md"
    code = main(["preference", "--output", str(output), *extra])
    return code, output.read_text(encoding="utf-8") if output.exists() else ""


def test_example_reproduces_its_readme(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, report = _run(tmp_path, "--comparisons", str(EXAMPLE), "--reference", " prompt-v1 ")
    assert code == 0
    out = capsys.readouterr().out
    assert "prompt-v3: +0.419 [+0.053, +0.785]" in out
    assert "No single best system at this sample size" in out
    assert (
        "| prompt-v3 vs prompt-v1 | 29–18–13 | +0.419 | [+0.053, +0.785] | 0.02474 | 0.09897 |"
        in (report)
    )
    assert "Deviance 1.856 on 3 degrees of freedom" in report
    assert "reviewer-1 (180), reviewer-2 (180)" in report
    assert "Expected share vs prompt-v1 (ties count half)" in report
    assert "involving the same system" in out


def test_unknown_reference_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = _run(tmp_path, "--comparisons", str(EXAMPLE), "--reference", "prompt-v9")
    assert code == 2
    assert "'prompt-v9'" in capsys.readouterr().err


def test_poor_fit_is_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rows = ["case_id,system_a,system_b,winner"]
    for index in range(40):
        for a, b in (("x", "y"), ("y", "z"), ("z", "x")):
            winner = a if index % 10 else b  # x > y > z > x, 90% each
            rows.append(f"c{index},{a},{b},{winner}")
    source = tmp_path / "cycle.csv"
    source.write_text("\n".join(rows) + "\n", encoding="utf-8")
    _, report = _run(tmp_path, "--comparisons", str(source), "--reference", "x")
    assert "do not fit one ranking well" in report
    assert "Poor fit to one ranking" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("case_id,system_a,system_b\nc1,x,y\n", "missing the required column 'winner'"),
        ("case_id,system_a,system_b,winner,score\nc1,x,y,x,1\n", "Unknown column 'score'"),
        ("case_id,system_a,system_b,winner\nc1,x,x,x\n", "line 2: system_a and system_b"),
        ("case_id,system_a,system_b,winner\nc1,x,y,z\n", "line 2: winner 'z' is neither"),
        ("case_id,system_a,system_b,winner\nc1,x,,x\n", "line 2: system_b is blank"),
        ("case_id,system_a,system_b,winner\n", "has no comparisons"),
        (
            "case_id,system_a,system_b,winner\nc1,Tie,x,x\n",
            "line 2: system_a is 'Tie', which is reserved",
        ),
    ],
)
def test_comparisons_contract(tmp_path: Path, text: str, message: str) -> None:
    source = tmp_path / "c.csv"
    source.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        CsvComparisonsReader().read(source)


def test_comparisons_accept_bom_crlf_and_ties(tmp_path: Path) -> None:
    source = tmp_path / "c.csv"
    source.write_bytes("\ufeffcase_id,system_a,system_b,winner,rater\r\nc1,x,y,tie,r\r\n".encode())
    data = CsvComparisonsReader().read(source)
    assert data.comparisons[0].winner == "tie" and data.comparisons[0].rater == "r"


def test_a_blank_rater_means_unknown(tmp_path: Path) -> None:
    source = tmp_path / "c.csv"
    source.write_text("case_id,system_a,system_b,winner,rater\nc1,x,y,x,\n", encoding="utf-8")
    assert CsvComparisonsReader().read(source).comparisons[0].rater is None


def test_a_named_best_system_reaches_report_and_terminal(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = ["case_id,system_a,system_b,winner"]
    for index in range(50):
        rows.append(f"ab{index},a,b,{'a' if index < 45 else 'b'}")
        rows.append(f"ac{index},a,c,{'a' if index < 46 else 'c'}")
        rows.append(f"bc{index},b,c,{'b' if index % 2 else 'c'}")
    source = tmp_path / "clear.csv"
    source.write_text("\n".join(rows) + "\n", encoding="utf-8")
    code, report = _run(tmp_path, "--comparisons", str(source), "--reference", "b")
    assert code == 0
    assert "Preferred to every other system: a." in capsys.readouterr().out
    assert "**a** is preferred to every other system" in report
