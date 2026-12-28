"""DR-0019 end to end: ratings + case facts -> bias probe reports; the case-facts contract."""

from pathlib import Path

import pytest

from evalid.adapters.case_facts_csv import CsvCaseFactsReader
from evalid.cli import main

EXAMPLE = Path(__file__).parents[1] / "examples" / "bias"


def _run(tmp_path: Path, probe: str, *extra: str) -> tuple[int, str]:
    output = tmp_path / f"{probe}.md"
    code = main(["bias", probe, "--judge", "judge-x", "--output", str(output), *extra])
    return code, output.read_text(encoding="utf-8") if output.exists() else ""


def test_position_example(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, report = _run(
        tmp_path,
        "position",
        "--ratings",
        str(EXAMPLE / "position-ratings.csv"),
        "--cases",
        str(EXAMPLE / "position-cases.csv"),
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "42 of 80 pairs consistent across orders; 25 followed the first slot, 3 the" in out
    assert "89.3% [71.8%, 97.7%] favoured the first slot" in report
    assert (
        "| Leaned first (a tie in one order, the first slot won the other) | 4 | 5.0% |" in report
    )
    assert "lean towards the first slot was detected" in report


def test_verbosity_example(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, report = _run(
        tmp_path,
        "verbosity",
        "--ratings",
        str(EXAMPLE / "verbosity-ratings.csv"),
        "--cases",
        str(EXAMPLE / "verbosity-cases.csv"),
        "--original",
        "original",
        "--padded",
        "padded",
    )
    assert code == 0
    assert "shift +0.267 [+0.090, +0.444]" in capsys.readouterr().out
    assert "A length effect was detected" in report


def test_self_preference_example_detects_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, report = _run(
        tmp_path,
        "self-preference",
        "--ratings",
        str(EXAMPLE / "scores.csv"),
        "--cases",
        str(EXAMPLE / "sources.csv"),
        "--reference",
        "human",
        "--own-source",
        "model-x",
    )
    assert code == 0
    assert "self-preference +0.287 [-0.054, +0.629]" in capsys.readouterr().out
    assert "not detected at this sample size" in report
    assert "central-tendency probe" in report


def test_central_tendency_example(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, report = _run(
        tmp_path,
        "central-tendency",
        "--ratings",
        str(EXAMPLE / "scores.csv"),
        "--reference",
        "human",
        "--scale-min",
        "1",
        "--scale-max",
        "5",
        "--confidence",
        "0.9",
    )
    assert code == 0
    assert "SD ratio 0.664" in capsys.readouterr().out
    assert "Compression was detected" in report and "| 90% interval |" in report


def test_reports_never_give_a_bias_verdict(tmp_path: Path) -> None:
    _, report = _run(
        tmp_path,
        "position",
        "--ratings",
        str(EXAMPLE / "position-ratings.csv"),
        "--cases",
        str(EXAMPLE / "position-cases.csv"),
    )
    for verdict in ("is biased", "unbiased", "bias-free", "the judge is fair", "judge passes"):
        assert verdict not in report.lower()


def test_wrong_inputs_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = _run(
        tmp_path,
        "verbosity",
        "--ratings",
        str(EXAMPLE / "verbosity-ratings.csv"),
        "--cases",
        str(EXAMPLE / "sources.csv"),
        "--original",
        "original",
        "--padded",
        "padded",
    )
    assert code == 2
    assert "base_case_id" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("case_id,model\nc1,x\n", "Unknown column 'model'"),
        ("source\nx\n", "missing the required column 'case_id'"),
        ("case_id,source\nc1,x\nc1,y\n", "line 3: case 'c1' appears more than once"),
        ("case_id,source\nc1,\n", "line 2: source is blank"),
        ("case_id,source\nc1,x,y\n", "line 2 has 3 fields"),
        ("case_id,source\n", "has no cases"),
    ],
)
def test_case_facts_contract(tmp_path: Path, text: str, message: str) -> None:
    source = tmp_path / "cases.csv"
    source.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        CsvCaseFactsReader().read(source)


def test_case_facts_accept_bom_and_crlf(tmp_path: Path) -> None:
    source = tmp_path / "cases.csv"
    source.write_bytes("\ufeffcase_id,base_case_id,variant\r\nc1,b1,ab\r\n".encode())
    facts = CsvCaseFactsReader().read(source)
    assert facts.columns == ("case_id", "base_case_id", "variant")
    assert facts.cases[0].variant == "ab" and facts.cases[0].source is None


def _write(tmp_path: Path, name: str, text: str) -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_options_are_trimmed_and_same_rater_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _ = _run(
        tmp_path,
        "self-preference",
        "--ratings",
        str(EXAMPLE / "scores.csv"),
        "--cases",
        str(EXAMPLE / "sources.csv"),
        "--reference",
        " human ",
        "--own-source",
        " model-x",
    )
    assert code == 0
    code, _ = _run(
        tmp_path,
        "central-tendency",
        "--ratings",
        str(EXAMPLE / "scores.csv"),
        "--reference",
        "judge-x",
    )
    assert code == 2
    assert "different raters" in capsys.readouterr().err


def test_central_tendency_cli_refuses_one_scale_end(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _ = _run(
        tmp_path,
        "central-tendency",
        "--ratings",
        str(EXAMPLE / "scores.csv"),
        "--reference",
        "human",
        "--scale-max",
        "5",
    )
    assert code == 2
    assert "both --scale-min and --scale-max" in capsys.readouterr().err


def test_expansion_and_unestimable_slot_wording(tmp_path: Path) -> None:
    ratings = "case_id,rater,rating\n" + "".join(
        f"c{i},judge-x,{j}\nc{i},human,{h}\n"
        for i, (j, h) in enumerate(
            zip(
                [1, 5, 1, 5, 2, 4, 1, 5, 1, 5, 3, 3],
                [2, 4, 3, 4, 3, 3, 2, 4, 2, 3, 3, 2],
                strict=True,
            )
        )
    )
    _, report = _run(
        tmp_path,
        "central-tendency",
        "--ratings",
        _write(tmp_path, "scores.csv", ratings),
        "--reference",
        "human",
    )
    assert "Expansion was detected" in report
    pairs = (
        "case_id,rater,rating\np1-ab,judge-x,a\np1-ba,judge-x,a\np2-ab,judge-x,b\np2-ba,judge-x,b\n"
    )
    cases = "case_id,base_case_id,variant\np1-ab,p1,ab\np1-ba,p1,ba\np2-ab,p2,ab\np2-ba,p2,ba\n"
    _, report = _run(
        tmp_path,
        "position",
        "--ratings",
        _write(tmp_path, "pairs.csv", pairs),
        "--cases",
        _write(tmp_path, "cases.csv", cases),
    )
    assert "Slot preference:** not estimable" in report


def test_binary_verbosity_says_why_it_used_pass_rates(tmp_path: Path) -> None:
    rows = [("original", 0), ("padded", 1)] * 3 + [("original", 1), ("padded", 1)] * 3
    ratings = "case_id,rater,rating\n" + "".join(
        f"i{index // 2}-{variant},judge-x,{score}\n" for index, (variant, score) in enumerate(rows)
    )
    cases = "case_id,base_case_id,variant\n" + "".join(
        f"i{index // 2}-{variant},i{index // 2},{variant}\n"
        for index, (variant, _) in enumerate(rows)
    )
    _, report = _run(
        tmp_path,
        "verbosity",
        "--ratings",
        _write(tmp_path, "v.csv", ratings),
        "--cases",
        _write(tmp_path, "vc.csv", cases),
        "--original",
        "original",
        "--padded",
        "padded",
    )
    assert "Every rating was 0 or 1" in report and "Pass-rate change" in report
