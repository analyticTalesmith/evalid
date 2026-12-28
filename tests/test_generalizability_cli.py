"""DR-0021 end to end: scores CSV -> generalizability report; the scores contract."""

from pathlib import Path

import pytest

from evalid.adapters.markdown_generalizability_report import (
    MarkdownGeneralizabilityReportWriter,
)
from evalid.adapters.scores_csv import CsvScoresReader
from evalid.cli import main
from evalid.domain.generalizability import GSetup, Score, ScoreSet
from evalid.statistics.generalizability import analyze_generalizability

EXAMPLE = Path(__file__).parents[1] / "examples" / "generalizability" / "scores.csv"


def _run(tmp_path: Path, *extra: str) -> tuple[int, str]:
    output = tmp_path / "generalizability.md"
    code = main(["generalizability", "--output", str(output), *extra])
    return code, output.read_text(encoding="utf-8") if output.exists() else ""


def test_example_reproduces_its_readme(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, report = _run(
        tmp_path, "--scores", str(EXAMPLE), "--d-raters", "1,2,3", "--d-runs", "1,3,5"
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "50 complete cases, 2 raters, 3 runs" in out
    assert "0.764 [0.609, 0.850]" in out
    assert "| Case × run | A case's score moves from run to run. | 0.801 | 22.1% |" in report
    assert "| Runs | Some runs score higher across the board. | -0.007619 | 0.0% | — |" in report
    assert "| 1 | 3 | 0.686 | [0.518, 0.792] | 0.624 | [0.377, 0.772] |" in report
    assert "| 3 | 1 | 0.605 | [0.421, 0.734] | 0.587 | [0.394, 0.715] |" in report
    assert "| 2 * | 3 * | 0.764 | [0.609, 0.850] | 0.724 | [0.496, 0.834] |" in report
    assert "Some variance estimates are negative (Runs)" in report
    assert "Only 2 raters and 3 runs" in report
    assert "seed 20261221" in report


def test_seed_changes_only_the_intervals(tmp_path: Path) -> None:
    _, first = _run(tmp_path, "--scores", str(EXAMPLE), "--seed", "1", "--resamples", "200")
    _, second = _run(tmp_path, "--scores", str(EXAMPLE), "--seed", "2", "--resamples", "200")
    assert first != second
    assert (
        "| Cases (real differences) | How much cases truly differ: the signal. | 1.678 |" in second
    )


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (("--d-raters", "1,x"), "comma-separated"),
        (("--d-runs", "0"), "at least 1"),
        (("--resamples", "0"), "at least 1"),
    ],
)
def test_bad_options_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra: tuple[str, ...], message: str
) -> None:
    with pytest.raises(SystemExit):
        _run(tmp_path, "--scores", str(EXAMPLE), *extra)
    assert message in capsys.readouterr().err


def test_analysis_errors_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = _run(tmp_path, "--scores", str(EXAMPLE), "--exclude-rater", "judge-z")
    assert code == 2
    assert "'judge-z'" in capsys.readouterr().err


def _write(tmp_path: Path, text: str) -> Path:
    source = tmp_path / "scores.csv"
    source.write_bytes(text.encode("utf-8"))
    return source


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("case_id,rater\nc1,a\n", "missing the required column 'score'"),
        ("case_id,rater,score,label\nc1,a,1,x\n", "Unknown column 'label'"),
        ("case_id,rater,score,score\nc1,a,1,1\n", "appears more than once"),
        ("case_id,rater,score\nc1,a,1,2\n", "line 2 has 4 fields"),
        ("case_id,rater,score\n,a,1\n", "line 2: case_id is blank"),
        ("case_id,rater,run,score\nc1,a,,1\n", "line 2: run is blank"),
        ("case_id,rater,score,dimension\nc1,a,1,tone\nc2,a,1,\n", "line 3: dimension is blank"),
        ("case_id,rater,score\nc1,a,good\n", "line 2: score 'good' is not a number"),
        ("case_id,rater,run,score\nc1,a,1,1\nc1,a,1,2\n", "line 3: 'a' already scored case"),
        ("case_id,rater,score\nc1,a,\n", "has no scores"),
        ("", "no header row"),
    ],
)
def test_reader_refusals(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        CsvScoresReader().read(_write(tmp_path, text))


def test_reader_accepts_bom_crlf_blanks_and_dimensions(tmp_path: Path) -> None:
    text = (
        "\ufeffcase_id,rater,run,score,dimension\r\n"
        "c1,a,1,3,tone\r\nc1,a,1,,clarity\r\nc1,a,2,4.5,tone\r\n\r\n"
    )
    data = CsvScoresReader().read(_write(tmp_path, text))
    assert data.blank_scores == 1
    assert data.scores == (Score("c1", "a", "1", "3", "tone"), Score("c1", "a", "2", "4.5", "tone"))


def test_not_utf8_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "scores.csv"
    source.write_bytes("case_id,rater,score\nc1,é,1\n".encode("cp1252"))
    with pytest.raises(ValueError, match="not UTF-8"):
        CsvScoresReader().read(source)


def _two_dimensions() -> ScoreSet:
    rows = [
        Score(f"c{i}", rater, None, str((i * 3 + len(rater) + j) % 7), dimension)
        for i in range(6)
        for j, rater in enumerate(("a|b", "c"))
        for dimension in ("tone", "clarity")
    ]
    return ScoreSet("scores", tuple(rows), 0)


def test_dimension_choice_and_report_escaping() -> None:
    with pytest.raises(ValueError, match="--dimension"):
        analyze_generalizability(_two_dimensions(), GSetup(resamples=20), 0.95)
    with pytest.raises(ValueError, match="'speed'"):
        analyze_generalizability(_two_dimensions(), GSetup(dimension="speed", resamples=20), 0.95)
    result = analyze_generalizability(
        _two_dimensions(), GSetup(dimension="tone", resamples=20), 0.95
    )
    assert result.design == "cases × raters"
    report = MarkdownGeneralizabilityReportWriter().render(result)
    assert "dimension tone" in report
    assert "a\\|b" in report
    assert "| Case × rater, with residual | Raters rank the cases differently. Also holds" in report
    assert "Only 2 raters" in report
    assert "one score per rater and case (no run column)" in report
    assert "runs" not in report.split("## Summary")[1].split("\n\n")[1]


def test_d_study_sizes_need_the_facet() -> None:
    with pytest.raises(ValueError, match="--d-runs needs"):
        analyze_generalizability(
            _two_dimensions(), GSetup(dimension="tone", d_runs=(2,), resamples=20), 0.95
        )
