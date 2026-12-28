"""US-12 end to end: ratings CSV -> agreement report (DR-0014)."""

from pathlib import Path

import pytest

from evalid.adapters.ratings_csv import CsvRatingsReader
from evalid.cli import main

SECRET_NOTE = "private reviewer note: allergy history of a named person"  # noqa: S105 - canary, not a credential


def _write(path: Path, text: str, *, encoding: str = "utf-8", newline: str = "\n") -> Path:
    path.write_bytes(text.replace("\n", newline).encode(encoding))
    return path


def _ratings(path: Path) -> Path:
    rows = ["case_id,rater,rating,dimension,case_type,notes"]
    for index in range(20):
        first = "pass" if index % 2 == 0 else "fail"
        second = first if index not in (3, 8, 15) else ("fail" if first == "pass" else "pass")
        case_type = "simple" if index < 10 else "multi-day"
        for rater, value in (("r1", first), ("r2", second)):
            rows.append(f"case-{index:02d},{rater},{value},safety,{case_type},{SECRET_NOTE}")
    rows.append("case-20,r1,,safety,simple,")
    return _write(path, "\n".join(rows) + "\n")


# --- Reader -------------------------------------------------------------------------------


def test_reader_accepts_bom_and_crlf_and_trims_cells(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "r.csv",
        "case_id, rater ,rating\n c1 ,r1, pass \nc1,r2,fail\n",
        encoding="utf-8-sig",
        newline="\r\n",
    )
    ratings = CsvRatingsReader().read(path)
    assert ratings.label == "r"
    assert [(r.case_id, r.rater, r.value, r.dimension, r.case_type) for r in ratings.ratings] == [
        ("c1", "r1", "pass", None, None),
        ("c1", "r2", "fail", None, None),
    ]


def test_reader_counts_blank_ratings_and_discards_notes(tmp_path: Path) -> None:
    ratings = CsvRatingsReader().read(_ratings(tmp_path / "ratings.csv"))
    assert ratings.blank_ratings == 1
    assert len(ratings.ratings) == 40
    assert all(SECRET_NOTE not in repr(rating) for rating in ratings.ratings)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "header"),
        ("case_id,rater,rating\n", "no ratings"),
        ("case_id,rater\nc1,r1\n", "rating"),
        ("case_id,rater,rating,score\nc1,r1,1,2\n", "score"),
        ("case_id,rater,rating,rating\nc1,r1,1,1\n", "more than once"),
        ("case_id,rater,rating\nc1,r1,1,extra\n", "line 2"),
        ("case_id,rater,rating\nc1,r1\n", "line 2"),
        ("case_id,rater,rating\n,r1,1\n", "case_id"),
        ("case_id,rater,rating\nc1, ,1\n", "rater"),
        ("case_id,rater,rating\nc1,r1,1\nc1,r1,2\n", "more than one rating"),
        ("case_id,rater,rating,dimension\nc1,r1,1,\n", "dimension"),
        (
            "case_id,rater,rating,case_type\nc1,r1,1,simple\nc1,r2,1,hard\n",
            "case_type",
        ),
    ],
)
def test_reader_refuses_malformed_files(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        CsvRatingsReader().read(_write(tmp_path / "bad.csv", text))


def test_reader_refuses_files_that_are_not_utf8(tmp_path: Path) -> None:
    path = tmp_path / "latin.csv"
    path.write_bytes("case_id,rater,rating\ncafé,r1,1\n".encode("latin-1"))
    with pytest.raises(ValueError, match="UTF-8"):
        CsvRatingsReader().read(path)


def test_same_rater_may_rate_one_case_on_several_dimensions(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "dims.csv",
        "case_id,rater,rating,dimension\nc1,r1,1,safety\nc1,r1,1,tone\n",
    )
    assert len(CsvRatingsReader().read(path).ratings) == 2


# --- Command ------------------------------------------------------------------------------


def test_agreement_command_writes_a_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "agreement.md"
    exit_code = main(
        [
            "agreement",
            "--ratings",
            str(_ratings(tmp_path / "ratings.csv")),
            "--scale",
            "nominal",
            "--adjudication",
            "A third reviewer settles each disagreement; the original ratings are kept.",
            "--output",
            str(output),
        ]
    )
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "safety: raw agreement 85.0%" in out
    assert "Cohen's kappa 0.700" in out
    report = output.read_text(encoding="utf-8")
    assert "# Rater agreement" in report
    assert "Scale: nominal" in report
    assert "20 cases rated by two or more raters" in report
    assert "1 blank rating" in report
    assert "| Raw agreement |" in report and "85.0%" in report
    assert "| Cohen's kappa |" in report and "0.700" in report
    assert "Krippendorff's alpha" in report
    assert "| r1 |" in report and "| r2 |" in report
    assert "| simple | 10 | 2 |" in report
    assert "| multi-day | 10 | 1 |" in report
    assert "case-03" in report and "case-08" in report and "case-15" in report
    assert "A third reviewer settles each disagreement" in report
    assert "not validity" in report
    assert "independently" in report
    assert "seed 0" in report
    assert SECRET_NOTE not in report
    assert "private reviewer" not in out


def test_missing_adjudication_protocol_is_flagged(tmp_path: Path) -> None:
    output = tmp_path / "agreement.md"
    main(
        [
            "agreement",
            "--ratings",
            str(_ratings(tmp_path / "ratings.csv")),
            "--scale",
            "nominal",
            "--output",
            str(output),
        ]
    )
    assert "No adjudication protocol was declared" in output.read_text(encoding="utf-8")


def test_scale_must_be_declared(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["agreement", "--ratings", str(_ratings(tmp_path / "ratings.csv"))])


def test_bad_input_exits_2_with_a_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = _write(tmp_path / "bad.csv", "case_id,rater,rating\nc1,r1,good\nc1,r2,bad\n")
    exit_code = main(
        [
            "agreement",
            "--ratings",
            str(path),
            "--scale",
            "interval",
            "--output",
            str(tmp_path / "x.md"),
        ]
    )
    assert exit_code == 2
    assert "numeric" in capsys.readouterr().err


def test_published_example_reproduces_krippendorff_2011(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = Path(__file__).parents[1] / "examples" / "agreement" / "krippendorff-2011.csv"
    for scale, expected in (("nominal", "0.743"), ("ordinal", "0.815"), ("interval", "0.849")):
        assert (
            main(
                [
                    "agreement",
                    "--ratings",
                    str(source),
                    "--scale",
                    scale,
                    "--output",
                    str(tmp_path / f"{scale}.md"),
                ]
            )
            == 0
        )
        assert f"Krippendorff's alpha {expected}" in capsys.readouterr().out


def test_reader_handles_quoted_multiline_notes_and_keeps_line_numbers(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "notes.csv",
        'case_id,rater,rating,notes\nc1,r1,pass,"first line\nsecond line, with comma"\n'
        "c1,r1,fail,\n",
    )
    with pytest.raises(ValueError, match="line 4"):
        CsvRatingsReader().read(path)


def test_report_shows_withheld_and_undefined_results_on_an_ordinal_scale(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rows = ["case_id,rater,rating,dimension"]
    rows += [f"c{index},r{rater},3,clarity" for index in range(6) for rater in (1, 2)]
    rows += [f"c{index},r{rater},{index % 5 + 1},detail" for index in range(6) for rater in (1, 2)]
    rows += ["c0,r1,2,tone", "c0,r2,2,tone", "c1,r1,4,tone"]
    output = tmp_path / "ordinal.md"
    assert (
        main(
            [
                "agreement",
                "--ratings",
                str(_write(tmp_path / "o.csv", "\n".join(rows) + "\n")),
                "--scale",
                "ordinal",
                "--output",
                str(output),
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "clarity: raw agreement 100.0%; Krippendorff's alpha undefined" in out
    assert "tone: not analysed; 1 case(s)" in out
    report = output.read_text(encoding="utf-8")
    assert "Krippendorff's alpha is undefined" in report
    assert "none (see note)" in report  # detail: perfect agreement, every resample alpha 1
    assert "Cohen's kappa is shown only for nominal scales" in report
    assert "## Dimensions not analysed" in report
    assert "The kappa interval is a large-sample approximation" not in report
    assert "**Warning:** Only 6 cases" in report


def test_report_escapes_rater_and_rating_text(tmp_path: Path) -> None:
    rows = ["case_id,rater,rating"]
    rows += [f"c{index},=cmd|x,{'a|b' if index % 2 else 'c'}" for index in range(4)]
    rows += [f"c{index},r2,{'a|b' if index % 3 else 'c'}" for index in range(4)]
    output = tmp_path / "escaped.md"
    main(
        [
            "agreement",
            "--ratings",
            str(_write(tmp_path / "e.csv", "\n".join(rows) + "\n")),
            "--scale",
            "nominal",
            "--output",
            str(output),
        ]
    )
    report = output.read_text(encoding="utf-8")
    assert "=cmd\\|x" in report and "a\\|b" in report
    assert "=cmd|x" not in report


def test_meal_plan_example_matches_its_readme(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = Path(__file__).parents[1] / "examples" / "agreement" / "meal-plan-reviews.csv"
    output = tmp_path / "meal.md"
    assert (
        main(["agreement", "--ratings", str(source), "--scale", "nominal", "--output", str(output)])
        == 0
    )
    out = capsys.readouterr().out
    assert "allergen: raw agreement 91.3%; Cohen's kappa 0.765; Krippendorff's alpha 0.765" in out
    assert "tone: raw agreement 70.7%; Cohen's kappa 0.413; Krippendorff's alpha 0.415" in out
    assert "13 to adjudicate" in out and "43 to adjudicate" in out
    report = output.read_text(encoding="utf-8")
    assert "3 blank ratings" in report
    assert "[0.644, 0.886]" in report and "[0.633, 0.873]" in report


def test_excluded_raters_are_left_out_and_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # A labelling-tool file (DR-0017): two people, the adjudicated reference and a judge.
    ratings = tmp_path / "labels.csv"
    rows = ["case_id,rater,rating"]
    for case, (ann, bob) in enumerate([("fail", "fail"), ("pass", "pass"), ("fail", "pass")]):
        rows += [f"c{case},Ann,{ann}", f"c{case},Bob,{bob}", f"c{case},adjudicated,{ann}"]
        rows.append(f"c{case},judge-v1,fail")
    ratings.write_text("\n".join(rows) + "\n", encoding="utf-8")
    output = tmp_path / "agreement.md"
    args = ["agreement", "--ratings", str(ratings), "--scale", "nominal", "--output", str(output)]
    assert main([*args, "--exclude-rater", "adjudicated", "--exclude-rater", "judge-v1"]) == 0
    assert "Cohen's kappa" in capsys.readouterr().out  # exactly two raters remain
    report = output.read_text(encoding="utf-8")
    assert (
        "Raters left out (`--exclude-rater`): adjudicated, judge-v1; 6 ratings not analysed"
        in report
    )
    assert main([*args, "--exclude-rater", "adjudicatd"]) == 2
    assert "'adjudicatd'" in capsys.readouterr().err
