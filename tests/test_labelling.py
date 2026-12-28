"""Local labelling and double review (DR-0017): service, cases file and ratings store."""

from pathlib import Path

import pytest

from evalid.adapters.labelling_csv import (
    CsvCasesReader,
    CsvRatingsStore,
    RatingsFileChangedError,
)
from evalid.adapters.ratings_csv import CsvRatingsReader
from evalid.application.labelling import LabellingService
from evalid.domain.labelling import (
    AdjudicationItem,
    LabelCase,
    LabellingSetup,
    RatingRow,
)

CASES = tuple(
    LabelCase(f"c{i:02d}", f"plan {i}\nline two", "dairy" if i % 2 else None) for i in range(12)
)
SETUP = LabellingSetup(
    labels=("fail", "pass"),
    dimension=None,
    adjudicator="adjudicated",
    hidden_raters=frozenset({"judge-v1"}),
    seed=7,
)


class MemoryStore:
    def __init__(self, rows: tuple[RatingRow, ...] = (), *, fail: bool = False) -> None:
        self.rows = rows
        self.saves = 0
        self.fail = fail

    def load(self) -> tuple[RatingRow, ...]:
        return self.rows

    def save(self, rows: tuple[RatingRow, ...]) -> None:
        if self.fail:
            raise PermissionError("the file is open in another program")
        self.rows = rows
        self.saves += 1


def _type(case_id: str) -> str | None:
    return next((case.case_type for case in CASES if case.case_id == case_id), None)


def _row(case_id: str, rater: str, rating: str, notes: str = "") -> RatingRow:
    return RatingRow(case_id, rater, rating, None, _type(case_id), notes)


def _service(store: MemoryStore | None = None, setup: LabellingSetup = SETUP) -> LabellingService:
    return LabellingService(CASES, store or MemoryStore(), setup)


def test_each_rater_gets_every_case_in_their_own_reproducible_order() -> None:
    service = _service()
    ann = service.queue("Ann").order
    bob = service.queue("Bob").order
    assert sorted(ann) == sorted(case.case_id for case in CASES)
    assert ann != bob
    assert _service().queue("Ann").order == ann
    other_seed = LabellingSetup(SETUP.labels, None, "adjudicated", frozenset(), seed=8)
    assert _service(setup=other_seed).queue("Ann").order != ann


def test_a_rater_sees_only_the_case_and_their_own_label() -> None:
    store = MemoryStore((_row("c01", "Bob", "fail", "bob note"), _row("c01", "judge-v1", "fail")))
    service = _service(store)
    view = service.case("Ann", "c01")
    assert (view.content, view.case_type, view.label, view.notes) == (
        "plan 1\nline two",
        "dairy",
        None,
        "",
    )
    assert "bob note" not in repr(view) and "Bob" not in repr(view)
    assert service.queue("Ann").labelled == {}


def test_labels_are_recorded_changed_and_cleared() -> None:
    store = MemoryStore()
    service = _service(store)
    service.record("Ann", "c03", "fail", "missed the cheese")
    assert store.rows == (RatingRow("c03", "Ann", "fail", None, "dairy", "missed the cheese"),)
    service.record("Ann", "c03", "pass", "")
    assert store.rows == (RatingRow("c03", "Ann", "pass", None, "dairy", ""),)
    assert service.queue("Ann").labelled == {"c03": "pass"}
    service.record("Ann", "c03", None, "")
    assert store.rows == ()


def test_unknown_labels_cases_and_reserved_names_are_refused() -> None:
    service = _service()
    with pytest.raises(ValueError, match="'maybe'"):
        service.record("Ann", "c01", "maybe", "")
    with pytest.raises(KeyError):
        service.record("Ann", "nope", "fail", "")
    for name in ("adjudicated", "ADJUDICATED", "judge-v1", "  "):
        with pytest.raises(ValueError, match="rater name"):
            service.queue(name)


def test_notes_are_one_line_and_formula_starts_are_kept_as_text() -> None:
    store = MemoryStore()
    service = _service(store)
    service.record("Ann", "c01", "fail", "- missing allergen")
    assert store.rows[0].notes == "'- missing allergen"
    service.record("Ann", "c01", "fail", "  =HYPERLINK(1)")
    assert store.rows[0].notes == "'=HYPERLINK(1)"
    service.record("Ann", "c01", "fail", "first\r\nsecond")
    assert store.rows[0].notes == "first second"


def test_rater_names_cannot_be_formulas_or_hold_line_breaks() -> None:
    service = _service()
    for name in ("=cmd", "-x", "Ann\nBob", "Ann\tB"):
        with pytest.raises(ValueError, match="rater name"):
            service.queue(name)


def test_rater_names_match_existing_raters_ignoring_case() -> None:
    store = MemoryStore()
    service = _service(store)
    first = service.queue("Ann")
    assert first.new and first.rater == "Ann"
    service.record("Ann", "c01", "fail", "")
    again = service.queue("ann ")
    assert again.rater == "Ann" and not again.new and again.order == first.order
    service.record("ANN", "c02", "pass", "")
    assert {row.rater for row in store.rows} == {"Ann"}


def test_setup_names_must_be_usable_in_the_file() -> None:
    for bad in (
        LabellingSetup(("fail", "pass"), None, "", frozenset(), 1),
        LabellingSetup(("fail", "pass"), None, " adjudicated", frozenset(), 1),
        LabellingSetup(("fail", "pass"), None, "=HYPERLINK(1)", frozenset(), 1),
        LabellingSetup(("fail", "pass"), "", "adjudicated", frozenset(), 1),
        LabellingSetup(("fail", "pass"), None, "adjudicated", frozenset({""}), 1),
        LabellingSetup(("fail", "fail\n"), None, "adjudicated", frozenset(), 1),
    ):
        with pytest.raises(ValueError):
            _service(setup=bad)


def test_reserved_names_differing_only_in_case_are_refused_at_start() -> None:
    for rater in ("Judge-V1", "Adjudicated"):
        with pytest.raises(ValueError, match="letter case"):
            _service(MemoryStore((_row("c01", rater, "fail"),)))


def test_concurrent_adoption_never_overwrites_a_reference_set_meanwhile() -> None:
    store = MemoryStore((_row("c01", "Ann", "pass"), _row("c01", "Bob", "pass")))
    service = _service(store)
    original = service._adjudication  # pyright: ignore[reportPrivateUsage]

    def listing_then_adjudicator_acts() -> list[AdjudicationItem]:
        items = original()
        # Another request tries to set a reference while adoption is listing. With
        # one lock for list-and-write it must wait, so it cannot slip in between.
        acquired = service._lock.acquire(blocking=False)  # pyright: ignore[reportPrivateUsage]
        assert not acquired
        return items

    service._adjudication = listing_then_adjudicator_acts  # type: ignore[method-assign]
    assert service.adopt_agreed() == 1
    service._adjudication = original  # type: ignore[method-assign]
    service.adjudicate("c01", "fail", "on reflection")
    assert service.adopt_agreed() == 0
    assert [r.rating for r in store.rows if r.rater == "adjudicated"] == ["fail"]


def test_a_failed_save_changes_nothing() -> None:
    store = MemoryStore(fail=True)
    service = _service(store)
    with pytest.raises(OSError):
        service.record("Ann", "c01", "fail", "")
    assert service.queue("Ann").labelled == {}


def test_rows_outside_the_session_are_kept() -> None:
    kept = (
        _row("c01", "judge-v1", "fail"),
        RatingRow("c01", "Ann", "pass", None, "dairy", "old"),
        _row("zz", "Ann", "pass"),
        _row("c02", "Cat", ""),
    )
    store = MemoryStore(kept)
    _service(store).record("Ann", "c05", "pass", "")
    assert store.rows[:4] == kept
    assert store.rows[4] == RatingRow("c05", "Ann", "pass", None, "dairy", "")


def test_existing_session_labels_outside_the_label_list_are_refused_at_start() -> None:
    with pytest.raises(ValueError, match="'unsure'"):
        _service(MemoryStore((_row("c01", "Ann", "unsure"),)))
    # A hidden rater's own scale (scores, abstentions) is not checked or shown.
    _service(MemoryStore((_row("c01", "judge-v1", "0.93"),)))


def test_conflicting_case_types_are_refused_at_start() -> None:
    with pytest.raises(ValueError, match="case_type"):
        _service(MemoryStore((RatingRow("c01", "Ann", "fail", None, "gluten", ""),)))
    # A hidden judge's rows without the case_type would make the file unreadable later.
    with pytest.raises(ValueError, match="case_type"):
        _service(MemoryStore((RatingRow("c01", "judge-v1", "fail", None, None, ""),)))
    # So would a row in another dimension.
    with pytest.raises(ValueError, match="case_type"):
        _service(MemoryStore((RatingRow("c01", "Ann", "warm", "tone", None, ""),)))


def test_adjudication_lists_double_rated_cases_and_hides_hidden_raters() -> None:
    store = MemoryStore(
        (
            _row("c01", "Ann", "fail", "cheese"),
            _row("c01", "Bob", "pass"),
            _row("c01", "judge-v1", "fail"),
            _row("c02", "Ann", "pass"),
            _row("c02", "Bob", "pass"),
            _row("c03", "Ann", "pass"),
        )
    )
    items = _service(store).adjudication()
    assert [item.case_id for item in items] == ["c01", "c02"]
    first = items[0]
    assert not first.agreed and first.reference is None
    assert [(r.rater, r.label, r.notes) for r in first.ratings] == [
        ("Ann", "fail", "cheese"),
        ("Bob", "pass", ""),
    ]
    assert "judge-v1" not in repr(items)
    assert items[1].agreed


def test_reference_labels_and_adopting_agreed_labels() -> None:
    store = MemoryStore(
        (
            _row("c01", "Ann", "fail"),
            _row("c01", "Bob", "pass"),
            _row("c02", "Ann", "pass"),
            _row("c02", "Bob", "pass"),
            _row("c04", "Ann", "fail"),
            _row("c04", "Bob", "fail"),
            _row("c04", "adjudicated", "pass", "Bob and Ann missed the swap"),
        )
    )
    service = _service(store)
    service.adjudicate("c01", "fail", "cheese in the sauce")
    assert service.adopt_agreed() == 1  # c02 only: c04 already has a reference
    references = {row.case_id: row.rating for row in store.rows if row.rater == "adjudicated"}
    assert references == {"c01": "fail", "c02": "pass", "c04": "pass"}
    assert service.adopt_agreed() == 0
    with pytest.raises(ValueError, match="'maybe'"):
        service.adjudicate("c01", "maybe", "")


def test_dimension_is_written_on_every_session_row_and_other_dimensions_are_kept() -> None:
    setup = LabellingSetup(("fail", "pass"), "allergen", "adjudicated", frozenset(), 7)
    tone = RatingRow("c01", "Ann", "warm", "tone", "dairy", "")
    store = MemoryStore((tone,))
    service = _service(store, setup)
    service.record("Ann", "c01", "fail", "")
    assert store.rows == (tone, RatingRow("c01", "Ann", "fail", "allergen", "dairy", ""))
    assert service.queue("Ann").labelled == {"c01": "fail"}


def test_a_file_written_after_labelling_reads_back_for_the_analysis_commands(
    tmp_path: Path,
) -> None:
    path = tmp_path / "ratings.csv"
    path.write_text("case_id,rater,rating,case_type\nc01,judge-v1,fail,dairy\n", "utf-8")
    service = LabellingService(CASES, CsvRatingsStore(path, dimension=None), SETUP)
    for rater, label in (("Ann", "fail"), ("Bob", "pass")):
        service.record(rater, "c01", label, "=note")
        service.record(rater, "c02", "pass", "")
    service.adjudicate("c01", "fail", "")
    service.adopt_agreed()
    read = CsvRatingsReader().read(path)
    assert {r.rater for r in read.ratings} == {"judge-v1", "Ann", "Bob", "adjudicated"}
    assert len(read.ratings) == 7


def test_a_second_tool_or_program_changing_the_file_stops_saving(tmp_path: Path) -> None:
    path = tmp_path / "ratings.csv"
    first = LabellingService(CASES, CsvRatingsStore(path, dimension=None), SETUP)
    second = LabellingService(CASES, CsvRatingsStore(path, dimension=None), SETUP)
    first.record("Ann", "c02", "pass", "")
    with pytest.raises(RatingsFileChangedError, match="changed on disk"):
        second.record("Bob", "c02", "fail", "")
    assert "Bob" not in path.read_text(encoding="utf-8")
    first.record("Ann", "c04", "pass", "")  # its own writes do not count as changes


# --- files ---------------------------------------------------------------------------------


def test_cases_file_keeps_multiline_content_and_refuses_bad_files(tmp_path: Path) -> None:
    good = tmp_path / "cases.csv"
    good.write_bytes(
        '﻿case_id,content,case_type\r\nc1,"line one\r\nline two",dairy\r\nc2,plain,\r\n'.encode()
    )
    cases = CsvCasesReader().read(good)
    assert cases == (
        LabelCase("c1", "line one\nline two", "dairy"),
        LabelCase("c2", "plain", None),
    )
    for text, message in (
        ("case_id,content\nc1,a\nc1,b\n", "more than once"),
        ("case_id,text\nc1,a\n", "content"),
        ("case_id,content\n,a\n", "blank"),
        ("case_id,content\n", "no cases"),
    ):
        bad = tmp_path / "bad.csv"
        bad.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match=message):
            CsvCasesReader().read(bad)


def test_ratings_store_round_trips_and_writes_a_file_the_analysis_reader_accepts(
    tmp_path: Path,
) -> None:
    path = tmp_path / "labels" / "ratings.csv"
    store = CsvRatingsStore(path, dimension=None)
    assert store.load() == ()
    rows = (
        RatingRow("c1", "Ann", "fail", None, "dairy", 'said "no", then yes'),
        RatingRow("c1", "Bob", "pass", None, "dairy", ""),
        RatingRow("c2", "Ann", "pass", None, None, ""),
    )
    store.save(rows)
    assert CsvRatingsStore(path, dimension=None).load() == rows
    read = CsvRatingsReader().read(path)
    assert {(r.case_id, r.rater, r.value, r.case_type) for r in read.ratings} == {
        ("c1", "Ann", "fail", "dairy"),
        ("c1", "Bob", "pass", "dairy"),
        ("c2", "Ann", "pass", None),
    }
    assert not list(path.parent.glob("*.partial"))


def test_ratings_store_keeps_blank_ratings_and_dimension_column(tmp_path: Path) -> None:
    path = tmp_path / "ratings.csv"
    path.write_text(
        "case_id,rater,rating,dimension,notes\nc1,Ann,,allergen,unsure\nc1,Bob,warm,tone,\n",
        encoding="utf-8",
    )
    store = CsvRatingsStore(path, dimension="allergen")
    rows = store.load()
    assert rows == (
        RatingRow("c1", "Ann", "", "allergen", None, "unsure"),
        RatingRow("c1", "Bob", "warm", "tone", None, ""),
    )
    store.save(rows)
    assert (
        path.read_text(encoding="utf-8").splitlines()[0] == "case_id,rater,rating,dimension,notes"
    )


def test_ratings_store_refuses_a_dimension_mismatch(tmp_path: Path) -> None:
    with_dimension = tmp_path / "with.csv"
    with_dimension.write_text("case_id,rater,rating,dimension\nc1,Ann,fail,allergen\n", "utf-8")
    with pytest.raises(ValueError, match="--dimension"):
        CsvRatingsStore(with_dimension, dimension=None).load()
    without = tmp_path / "without.csv"
    without.write_text("case_id,rater,rating\nc1,Ann,fail\n", "utf-8")
    with pytest.raises(ValueError, match="no dimension column"):
        CsvRatingsStore(without, dimension="allergen").load()


def test_ratings_store_leaves_the_file_whole_when_the_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "ratings.csv"
    store = CsvRatingsStore(path, dimension=None)
    store.save((RatingRow("c1", "Ann", "fail", None, None, ""),))
    before = path.read_bytes()

    def refuse(_source: object, _target: object) -> None:
        raise PermissionError("locked")

    monkeypatch.setattr("evalid.adapters.labelling_csv.os.replace", refuse)
    with pytest.raises(PermissionError):
        store.save((RatingRow("c1", "Ann", "pass", None, None, ""),))
    assert path.read_bytes() == before
    assert not list(tmp_path.glob("*.partial"))
