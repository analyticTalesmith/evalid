"""DR-0023 validity evidence record: reading, review rules, report and CLI."""

from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from evalid.adapters.markdown_validity_report import MarkdownValidityReportWriter
from evalid.adapters.validity_toml import TomlValidityRecordReader
from evalid.application.validity import review_record
from evalid.cli import main
from evalid.domain.validity import SOURCES, EvidenceEntry, ValidityRecord

EXAMPLE = Path(__file__).parents[1] / "examples" / "validity" / "record.toml"
TODAY = date(2026, 12, 14)
HEADER = """version = 1
instrument = "Helpfulness judge v3"
interpretation = "Higher scores mean answers that resolve the problem"
use = "Block prompt changes that lower mean helpfulness"
population = "English billing questions"
updated = 2026-12-14
"""


def _write(tmp_path: Path, text: str, name: str = "record.toml") -> Path:
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8"))
    return path


def _read(tmp_path: Path, evidence: str = "") -> ValidityRecord:
    return TomlValidityRecordReader().read(_write(tmp_path, HEADER + evidence))


def _entry(
    source: str,
    status: str,
    *,
    summary: str | None = "text",
    reason: str | None = None,
    artifact: str | None = None,
    artifact_exists: bool | None = None,
    date: date | None = None,
    due: date | None = None,
) -> EvidenceEntry:
    return EvidenceEntry(1, source, status, summary, reason, artifact, artifact_exists, date, due)


def _record(*entries: EvidenceEntry) -> ValidityRecord:
    return ValidityRecord(
        label="record",
        instrument="judge",
        interpretation="i",
        use="u",
        population="p",
        updated=TODAY,
        evidence=tuple(replace(e, index=i) for i, e in enumerate(entries, start=1)),
        directory=Path("records"),
    )


# --- reading ---------------------------------------------------------------------------------


def test_reads_a_full_record(tmp_path: Path) -> None:
    (tmp_path / "review.md").write_text("ok", encoding="utf-8")
    record = _read(
        tmp_path,
        """
[[evidence]]
source = "content"
status = "collected"
summary = "Rubric reviewed by two leads"
artifact = "review.md"
date = 2026-12-01

[[evidence]]
source = "consequences"
status = "planned"
summary = "Track blocked changes for a month"
due = 2027-01-15

[[evidence]]
source = "relations-to-other-variables"
status = "not-applicable"
reason = "No external criterion exists yet"

[[evidence]]
source = "internal-structure"
status = "collected"
summary = "Item analysis"
artifact = "https://example.org/report"
date = 2026-12-02
""",
    )
    assert record.instrument == "Helpfulness judge v3"
    assert record.updated == TODAY
    first, second, third, fourth = record.evidence
    assert (first.source, first.status, first.artifact_exists) == ("content", "collected", True)
    assert first.date == date(2026, 12, 1) and first.index == 1
    assert second.due == date(2027, 1, 15)
    assert third.reason == "No external criterion exists yet" and third.summary is None
    assert fourth.artifact_exists is None  # URLs are not checked


def _ev(**fields: str) -> str:
    body = "".join(f"{key} = {value}\n" for key, value in fields.items())
    return HEADER + "[[evidence]]\n" + body


C, P = '"content"', '"planned"'


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("version = 1\n", "missing 'instrument'"),
        (HEADER.replace("version = 1", "version = 2"), "version 2"),
        (
            HEADER.replace('"Block prompt changes that lower mean helpfulness"', '"  "'),
            "'use' is blank",
        ),
        (HEADER.replace("= 2026-12-14", '= "2026-12-14"'), "'updated' must be a date"),
        (HEADER + 'verdict = "valid"\n', "Unknown key 'verdict'"),
        (_ev(source='"face"', status='"collected"'), "evidence 1: source 'face'"),
        (_ev(source=C, status='"done"'), "evidence 1: status 'done'"),
        (_ev(source=C, status='"collected"'), "collected evidence needs 'summary'"),
        (_ev(source=C, status='"collected"', summary='"s"'), "collected evidence needs 'date'"),
        (_ev(source=C, status='"not-applicable"'), "needs 'reason'"),
        (_ev(source=C, status='"missing"'), "missing evidence needs 'summary'"),
        (_ev(source=C, status=P, summary='"s"', score="3"), "evidence 1: unknown key 'score'"),
        (_ev(source=C, status=P, summary='"s"', due='"soon"'), "evidence 1: 'due' must be a date"),
        (_ev(source=C, status=P, summary="3"), "'summary' must be text"),
        (HEADER + "evidence = 3\n", "'evidence' must be"),
        (HEADER + "[[evidence]]\n", "evidence 1 is missing 'source'"),
        (HEADER + '[evidence]\nsource = "content"\n', "'evidence' must be"),
        (HEADER.replace("version = 1", "version = true"), "version True"),
        (HEADER.replace("version = 1", "version = 1.0"), "version 1.0"),
        (HEADER.replace("= 2026-12-14", "= 2026-12-14T10:00:00Z"), "'updated' must be a date"),
        (HEADER.replace("= 2026-12-14", "= 2026-12-14T10:00:00"), "'updated' must be a date"),
        (HEADER.replace("= 2026-12-14", "= 10:00:00"), "'updated' must be a date"),
        (HEADER.replace('"English billing questions"', "[1, 2]"), "'population' must be text"),
        (HEADER.replace('"English billing questions"', "{ a = 1 }"), "'population' must be text"),
        (
            _ev(source=C, status=P, summary='"s"', date="2026-12-01"),
            "'date' belongs only to collected evidence",
        ),
        (
            _ev(source=C, status='"collected"', summary='"s"', date="2026-12-01", due="2027-01-01"),
            "'due' belongs only to planned evidence",
        ),
        (_ev(source=C, status='"missing"', summary='"s"', reason='"r"'), "'reason' belongs only"),
        ("version = 1\ninstrument = \n", "not valid TOML"),
    ],
)
def test_reader_refusals(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        TomlValidityRecordReader().read(_write(tmp_path, text))


def test_reader_accepts_bom_and_crlf(tmp_path: Path) -> None:
    text = "﻿" + HEADER.replace("\n", "\r\n")
    record = TomlValidityRecordReader().read(_write(tmp_path, text))
    assert record.population == "English billing questions" and record.evidence == ()


def test_reader_refuses_non_utf8(tmp_path: Path) -> None:
    path = tmp_path / "record.toml"
    path.write_bytes(HEADER.replace("English", "Français").encode("cp1252"))
    with pytest.raises(ValueError, match="not UTF-8"):
        TomlValidityRecordReader().read(path)


# --- review rules ----------------------------------------------------------------------------


def test_coverage_states_by_precedence() -> None:
    review = review_record(
        _record(
            _entry("content", "collected", date=TODAY, artifact="a.md", artifact_exists=True),
            _entry("content", "missing"),
            _entry("response-processes", "planned"),
            _entry("response-processes", "missing"),
            _entry("internal-structure", "missing"),
            _entry("relations-to-other-variables", "not-applicable", summary=None, reason="r"),
        ),
        TODAY,
    )
    states = {c.source: c.state for c in review.coverage}
    assert states == {
        "content": "evidence collected",
        "response-processes": "planned",
        "internal-structure": "known gap",
        "relations-to-other-variables": "not applicable",
        "consequences": "unexamined",
    }
    assert [c.source for c in review.coverage] == list(SOURCES)
    content = review.coverage[0]
    assert (content.collected, content.planned, content.missing, content.not_applicable) == (
        1,
        0,
        1,
        0,
    )
    assert any("consequences" in w and "no entry" in w for w in review.warnings)


def test_warnings() -> None:
    review = review_record(
        _record(
            _entry("content", "collected", date=TODAY),
            _entry("content", "collected", date=TODAY, artifact="gone.md", artifact_exists=False),
            _entry("consequences", "planned", due=date(2026, 12, 1)),
            _entry("consequences", "planned", due=TODAY),
            _entry(
                "internal-structure",
                "collected",
                date=date(2026, 12, 20),
                artifact="https://x",
                artifact_exists=None,
            ),
        ),
        TODAY,
    )
    text = "\n".join(review.warnings)
    assert "Evidence 1 (content) is collected but names no artifact" in text
    assert "Evidence 2 (content): artifact 'gone.md' does not exist" in text
    assert "Evidence 3 (consequences) was due 2026-12-01" in text
    assert "Evidence 4" not in text  # due today is not overdue
    assert "Evidence 5 (internal-structure) is dated 2026-12-20, after the record's" in text


@pytest.mark.parametrize(
    "phrase",
    [
        "The judge is valid.",
        "A validated rubric",
        "This proves validity",
        "Scores are VALID here",
        "proves the instrument valid",
    ],
)
def test_valid_wording_is_flagged(phrase: str) -> None:
    entry = _entry(
        "content", "collected", summary=phrase, date=TODAY, artifact="a", artifact_exists=True
    )
    review = review_record(_record(entry), TODAY)
    assert any("Evidence 1 (content) calls something valid" in w for w in review.warnings)


@pytest.mark.parametrize(
    "phrase",
    ["validity evidence for the use", "a valid JSON file?", "Invalid answers were removed"],
)
def test_ordinary_wording_is_not_flagged(phrase: str) -> None:
    entry = _entry(
        "content", "collected", summary=phrase, date=TODAY, artifact="a", artifact_exists=True
    )
    review = review_record(_record(entry), TODAY)
    assert not any("calls something valid" in w for w in review.warnings)


def test_valid_wording_in_the_claim_is_flagged() -> None:
    record = _record()
    flagged = ValidityRecord(
        label=record.label,
        instrument="A validated judge",
        interpretation=record.interpretation,
        use=record.use,
        population=record.population,
        updated=record.updated,
        evidence=(),
        directory=record.directory,
    )
    review = review_record(flagged, TODAY)
    assert any("The instrument calls something valid" in w for w in review.warnings)


# --- report ----------------------------------------------------------------------------------


def test_report_never_gives_a_verdict_and_escapes_text() -> None:
    review = review_record(
        _record(
            _entry(
                "content",
                "collected",
                summary="Rubric | table <b>",
                date=TODAY,
                artifact="reviews/a b.md",
                artifact_exists=True,
            ),
            _entry("consequences", "planned", summary="Watch", due=date(2027, 1, 1)),
            _entry(
                "relations-to-other-variables",
                "not-applicable",
                summary=None,
                reason="No criterion",
            ),
        ),
        TODAY,
    )
    report = MarkdownValidityReportWriter().render(review, Path("records"))
    assert "| Content | evidence collected | 1 | 0 | 0 | 0 |" in report
    assert "| Internal structure | unexamined | 0 | 0 | 0 | 0 |" in report
    assert "Rubric \\| table &lt;b&gt;" in report
    assert "[reviews/a b.md](reviews/a%20b.md)" in report
    assert "due 2027-01-01" in report
    assert "No criterion" in report
    lowered = report.lower()
    assert lowered.count("the instrument is valid") == 1  # only in "does not say ..."
    assert "does not say the instrument is valid" in lowered


# --- CLI -------------------------------------------------------------------------------------


def test_example_matches_its_readme_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "validity.md"
    code = main(["validity", "--record", str(EXAMPLE), "--output", str(output)])
    assert code == 0
    out = capsys.readouterr().out
    assert "content: evidence collected (+1 missing)" in out
    assert "response-processes: evidence collected (+1 planned)" in out
    assert "consequences: planned" in out
    assert "Evidence 4 (response-processes) was due 2026-11-30" in out
    report = output.read_text(encoding="utf-8")
    assert "| Content | evidence collected | 1 | 0 | 1 | 0 |" in report
    assert "| Relations to other variables | evidence collected | 1 | 0 | 1 | 0 |" in report
    assert "| Consequences | planned | 0 | 1 | 0 | 0 |" in report


def test_refused_record_exits_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _write(tmp_path, HEADER + 'verdict = "valid"\n')
    code = main(["validity", "--record", str(path), "--output", str(tmp_path / "v.md")])
    assert code == 2
    assert "verdict" in capsys.readouterr().err
    assert not (tmp_path / "v.md").exists()


def test_artifact_links_are_relative_to_the_report() -> None:
    review = review_record(
        _record(
            _entry(
                "content", "collected", date=TODAY, artifact="reviews/a.md", artifact_exists=True
            ),
            _entry(
                "content", "collected", date=TODAY, artifact="https://x.org/r", artifact_exists=None
            ),
        ),
        TODAY,
    )
    report = MarkdownValidityReportWriter().render(review, Path("reports"))
    assert "[reviews/a.md](../records/reviews/a.md)" in report
    # The link text is escaped so it cannot autolink; the target is the real URL (DR-0038).
    assert "[https&#58;//x.org/r](https://x.org/r)" in report


def test_links_outside_the_working_directory_stay_as_written(tmp_path: Path) -> None:
    review = review_record(
        _record(
            _entry(
                "content", "collected", date=TODAY, artifact="reviews/a.md", artifact_exists=True
            )
        ),
        TODAY,
    )
    outside = tmp_path.parent / "elsewhere"
    report = MarkdownValidityReportWriter().render(review, outside)
    assert "[reviews/a.md](reviews/a.md)" in report


@pytest.mark.parametrize(
    ("artifact", "message"),
    [
        ('"C:/Users/someone/notes.md"', "not an absolute path"),
        ("'C:\\Users\\someone\\notes.md'", "backslashes"),
        ("'\\\\server\\share\\x.md'", "backslashes"),
        ('"//server/share/x.md"', "not an absolute path"),
        ('"/home/someone/notes.md"', "not an absolute path"),
        ('"C:notes.md"', "not an absolute path"),
        ("'..\\bias\\README.md'", "backslashes"),
        ('"https://x.org/a\\n[e](javascript:alert(1))"', "line break or control character"),
    ],
)
def test_artifact_refusals(tmp_path: Path, artifact: str, message: str) -> None:
    text = _ev(source=C, status=P, summary='"s"', artifact=artifact)
    with pytest.raises(ValueError, match=message):
        TomlValidityRecordReader().read(_write(tmp_path, text))


def test_relative_artifacts_with_parent_steps_are_read(tmp_path: Path) -> None:
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared" / "r.md").write_text("ok", encoding="utf-8")
    (tmp_path / "records").mkdir()
    text = _ev(source=C, status=P, summary='"s"', artifact='"../shared/r.md"')
    record = TomlValidityRecordReader().read(_write(tmp_path / "records", text))
    assert record.evidence[0].artifact_exists is True
    upper = _ev(source=C, status=P, summary='"s"', artifact='"HTTPS://x.org/r"')
    assert (
        TomlValidityRecordReader().read(_write(tmp_path, upper)).evidence[0].artifact_exists is None
    )


def test_urls_are_percent_encoded_in_links() -> None:
    review = review_record(
        _record(
            _entry(
                "content",
                "collected",
                date=TODAY,
                artifact="https://x.org/a(b) c<d>",
                artifact_exists=None,
            )
        ),
        TODAY,
    )
    report = MarkdownValidityReportWriter().render(review, Path("records"))
    assert "(https://x.org/a%28b%29%20c%3Cd%3E)" in report


def test_reason_renders_for_not_applicable() -> None:
    review = review_record(
        _record(_entry("consequences", "not-applicable", summary="Gate only", reason="No users")),
        TODAY,
    )
    report = MarkdownValidityReportWriter().render(review, Path("records"))
    assert "Gate only. Reason: No users." in report
