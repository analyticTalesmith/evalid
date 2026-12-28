"""DR-0018 end to end: a ratings CSV of numeric scores -> reliability report."""

from pathlib import Path

import pytest

from evalid.cli import main

EXAMPLE = Path(__file__).parents[1] / "examples" / "reliability" / "scores.csv"


def _run(tmp_path: Path, *extra: str) -> tuple[int, Path]:
    output = tmp_path / "reliability.md"
    code = main(["reliability", "--ratings", str(EXAMPLE), "--output", str(output), *extra])
    return code, output


def test_example_reproduces_its_readme_figures(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, output = _run(tmp_path, "--raters", "random", "--agreement", "absolute")
    assert code == 0
    out = capsys.readouterr().out
    assert "one rater: ICC(A,1) 0.498 [0.286, 0.665], SEM 0.711" in out
    assert "mean of 3 raters: ICC(A,k) 0.748 [0.546, 0.856], SEM 0.411" in out
    assert "60 complete cases, 1 dropped." in out
    report = output.read_text(encoding="utf-8")
    assert "# Score reliability across raters" in report
    assert "declared **random**" in report and "declared **absolute**" in report
    assert "| judge-b | 60 | 3.517 | 0.965 |" in report
    assert "No reliability cutoff" in report
    for verdict in ("excellent", "good reliability", "poor", "acceptable"):
        assert verdict not in report.lower()


def test_consistency_for_fixed_raters(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, output = _run(tmp_path, "--raters", "fixed", "--agreement", "consistency")
    assert code == 0
    assert "ICC(C,1) 0.578 [0.437, 0.703], SEM 0.605" in capsys.readouterr().out
    assert "declared **fixed**" in output.read_text(encoding="utf-8")


def test_the_declared_use_is_required(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["reliability", "--ratings", str(EXAMPLE), "--raters", "random"])
    assert "--agreement" in capsys.readouterr().err


def test_bad_inputs_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code, _ = _run(
        tmp_path, "--raters", "random", "--agreement", "absolute", "--exclude-rater", "judge-z"
    )
    assert code == 2
    assert "'judge-z'" in capsys.readouterr().err


def _report(tmp_path: Path, rows: list[str], *extra: str) -> str:
    source = tmp_path / "scores.csv"
    source.write_text("case_id,rater,rating\n" + "\n".join(rows) + "\n", encoding="utf-8")
    output = tmp_path / "r.md"
    assert main(["reliability", "--ratings", str(source), "--output", str(output), *extra]) == 0
    return output.read_text(encoding="utf-8")


def test_variance_shares_never_exceed_the_total(tmp_path: Path) -> None:
    matrix = [[1, 5, 3], [5, 1, 3], [3, 3, 4], [2, 4, 3]]
    rows = [f"c{i},{'ABC'[j]},{v}" for i, r in enumerate(matrix) for j, v in enumerate(r)]
    report = _report(tmp_path, rows, "--raters", "random", "--agreement", "absolute")
    shares = [
        float(line.rsplit("|", 2)[1].strip().rstrip("%"))
        for line in report.splitlines()
        if line.startswith("| Cases (")
        or line.startswith("| Raters (")
        or line.startswith("| Residual")
    ]
    assert len(shares) == 3 and sum(shares) == pytest.approx(100, abs=0.2)


def test_fixed_raters_are_described_as_these_raters(tmp_path: Path) -> None:
    rows = [f"c{i},{r},{(i * 7 + j) % 5 + 1}" for i in range(8) for j, r in enumerate("AB")]
    report = _report(tmp_path, rows, "--raters", "fixed", "--agreement", "absolute")
    assert "mean over these raters" in report and "comparable raters" not in report
    assert "0 cases not scored" in report


def test_confidence_level_reaches_the_report(tmp_path: Path) -> None:
    rows = [f"c{i},{r},{(i * 7 + j) % 5 + 1}" for i in range(8) for j, r in enumerate("AB")]
    report = _report(
        tmp_path, rows, "--raters", "random", "--agreement", "absolute", "--confidence", "0.9"
    )
    assert "| 90% interval |" in report
