"""Blind double labelling and adjudication over the DR-0014 ratings file (DR-0017)."""

import random
import threading
import unicodedata
from collections.abc import Sequence

from evalid.domain.labelling import (
    AdjudicationItem,
    HumanRating,
    LabelCase,
    LabellingSetup,
    RaterCase,
    RaterQueue,
    RatingRow,
)
from evalid.domain.ports import RatingsStore

FORMULA_STARTS = ("=", "+", "-", "@")


class LabellingService:
    def __init__(
        self, cases: Sequence[LabelCase], store: RatingsStore, setup: LabellingSetup
    ) -> None:
        _check_setup(setup)
        for case in cases:
            for what, text in (("case_id", case.case_id), ("case_type", case.case_type)):
                if text is not None and text.startswith(FORMULA_STARTS):
                    raise ValueError(
                        f"The cases file has {what} {text!r}, which starts with one of "
                        f"{', '.join(FORMULA_STARTS)}: a spreadsheet opening the ratings file "
                        "would run it as a formula. Rename it in the cases file (DR-0038)."
                    )
        self._cases = {case.case_id: case for case in cases}
        self._store = store
        self._setup = setup
        self._lock = threading.Lock()
        self._rows = store.load()
        self._check_existing()

    @property
    def setup(self) -> LabellingSetup:
        return self._setup

    @property
    def case_count(self) -> int:
        return len(self._cases)

    def queue(self, rater: str) -> RaterQueue:
        with self._lock:
            return self._queue(self._rater_name(rater))

    def case(self, rater: str, case_id: str) -> RaterCase:
        with self._lock:
            name = self._rater_name(rater)
            case = self._case(case_id)
            own = self._find(case_id, name)
        return RaterCase(
            case.case_id,
            case.content,
            case.case_type,
            own.rating if own and own.rating else None,
            own.notes if own else "",
        )

    def record(self, rater: str, case_id: str, label: str | None, notes: str) -> RaterQueue:
        with self._lock:
            name = self._rater_name(rater)
            self._write(name, case_id, label, notes)
            return self._queue(name)

    def adjudication(self) -> list[AdjudicationItem]:
        with self._lock:
            return self._adjudication()

    def adjudicate(self, case_id: str, label: str | None, notes: str) -> None:
        with self._lock:
            self._write(self._setup.adjudicator, case_id, label, notes)

    def adopt_agreed(self) -> int:
        """Give agreed cases with no reference yet the agreed label; never overwrite one.

        Listing and writing happen under one lock, so a reference set or a label changed
        meanwhile is seen before anything is written.
        """
        with self._lock:
            pending = [
                item for item in self._adjudication() if item.agreed and item.reference is None
            ]
            if not pending:
                return 0
            rows = list(self._rows)
            for item in pending:
                rows = _replace(
                    rows,
                    self._row(self._setup.adjudicator, item.case_id, item.ratings[0].label, ""),
                )
            self._save(tuple(rows))
        return len(pending)

    # --- internals: callers hold the lock ----------------------------------------------

    def _queue(self, name: str) -> RaterQueue:
        order = sorted(self._cases)
        random.Random(f"{self._setup.seed}:{name}").shuffle(order)  # noqa: S311 - seeded case order per rater, not security (DR-0042)
        labelled = {
            row.case_id: row.rating
            for row in self._rows
            if self._in_session(row) and row.rater == name and row.rating
        }
        new = not any(row.rater == name and self._in_session(row) for row in self._rows)
        return RaterQueue(name, tuple(order), labelled, new)

    def _adjudication(self) -> list[AdjudicationItem]:
        humans = self._human_raters()
        rows = [row for row in self._rows if self._in_session(row) and row.rating]
        items: list[AdjudicationItem] = []
        for case_id in sorted(self._cases):
            ratings = tuple(
                HumanRating(row.rater, row.rating, row.notes)
                for row in sorted(rows, key=lambda row: row.rater)
                if row.case_id == case_id and row.rater in humans
            )
            if len(ratings) < 2:
                continue
            case = self._cases[case_id]
            reference = self._find(case_id, self._setup.adjudicator)
            items.append(
                AdjudicationItem(
                    case_id,
                    case.content,
                    case.case_type,
                    ratings,
                    len({rating.label for rating in ratings}) == 1,
                    reference.rating if reference and reference.rating else None,
                    reference.notes if reference else "",
                )
            )
        return items

    def _check_existing(self) -> None:
        reserved = {self._setup.adjudicator, *self._setup.hidden_raters}
        folded = {name.casefold(): name for name in reserved}
        for row in self._rows:
            near = folded.get(row.rater.casefold())
            if near is not None and near != row.rater:
                raise ValueError(
                    f"The ratings file has rater {row.rater!r}, which differs from "
                    f"{near!r} only in letter case. Use the exact name in --adjudicator or "
                    "--hidden-rater, or correct the file, so no rating is shown or counted "
                    "by mistake."
                )
            if not self._in_session(row) or row.rater in self._setup.hidden_raters:
                continue
            if row.rating and row.rating not in self._setup.labels:
                raise ValueError(
                    f"The ratings file has label {row.rating!r} from {row.rater!r} on case "
                    f"{row.case_id!r}, which is not one of {', '.join(self._setup.labels)}."
                )
        self._check_case_types()

    def _check_case_types(self) -> None:
        """DR-0014: one case_type per case across every row, which new rows must match."""
        seen: dict[str, set[str | None]] = {}
        for row in self._rows:
            seen.setdefault(row.case_id, set()).add(row.case_type)
        for case_id, types in seen.items():
            case = self._cases.get(case_id)
            if case is not None:
                types = types | {case.case_type}
            if len(types) > 1:
                listed = ", ".join(sorted(repr(value) for value in types))
                raise ValueError(
                    f"Case {case_id!r} has more than one case_type across the ratings file "
                    f"and the cases file ({listed}); the analysis commands would refuse the "
                    "file. Make them match (a blank counts as a value) and start again."
                )

    def _in_session(self, row: RatingRow) -> bool:
        return row.dimension == self._setup.dimension

    def _human_raters(self) -> set[str]:
        raters = {row.rater for row in self._rows if self._in_session(row)}
        return raters - self._setup.hidden_raters - {self._setup.adjudicator}

    def _rater_name(self, rater: str) -> str:
        """The stored name: an existing human rater matched ignoring letter case."""
        name = rater.strip()
        reserved = {self._setup.adjudicator, *self._setup.hidden_raters}
        if not name or name.casefold() in {item.casefold() for item in reserved}:
            raise ValueError(
                "Choose another rater name: it is blank, the adjudicator's, or a hidden rater's."
            )
        check_name(name, "rater name")
        for existing in sorted(self._human_raters()):
            if existing.casefold() == name.casefold():
                return existing
        return name

    def _case(self, case_id: str) -> LabelCase:
        try:
            return self._cases[case_id]
        except KeyError:
            raise KeyError(f"No case {case_id!r} in the cases file.") from None

    def _find(self, case_id: str, rater: str) -> RatingRow | None:
        for row in self._rows:
            if row.case_id == case_id and row.rater == rater and self._in_session(row):
                return row
        return None

    def _row(self, rater: str, case_id: str, label: str, notes: str) -> RatingRow:
        case = self._case(case_id)
        return RatingRow(case_id, rater, label, self._setup.dimension, case.case_type, notes)

    def _write(self, rater: str, case_id: str, label: str | None, notes: str) -> None:
        self._case(case_id)
        if label is not None and label not in self._setup.labels:
            raise ValueError(f"Label {label!r} is not one of {', '.join(self._setup.labels)}.")
        text = safe_notes(notes)
        rows = [
            row
            for row in self._rows
            if not (row.case_id == case_id and row.rater == rater and self._in_session(row))
        ]
        if label is not None:
            rows = _replace(rows, self._row(rater, case_id, label, text))
        self._save(tuple(rows))

    def _save(self, rows: tuple[RatingRow, ...]) -> None:
        """Save first; keep the new rows only once the file holds them."""
        self._store.save(rows)
        self._rows = rows


def _replace(rows: list[RatingRow], new: RatingRow) -> list[RatingRow]:
    kept = [
        row
        for row in rows
        if (row.case_id, row.rater, row.dimension) != (new.case_id, new.rater, new.dimension)
    ]
    return [*kept, new]


def _check_setup(setup: LabellingSetup) -> None:
    if len(setup.labels) < 2:
        raise ValueError("Give at least two labels.")
    for label in setup.labels:
        if _has_control(label) or label != label.strip() or not label:
            raise ValueError(f"Label {label!r} is blank or has spaces or control characters.")
    check_name(setup.adjudicator, "adjudicator name")
    for name in setup.hidden_raters:
        check_name(name, "hidden rater name")
    if setup.dimension is not None:
        check_name(setup.dimension, "dimension")


def check_name(text: str, what: str) -> None:
    """Names go into the ratings file: no blanks, line breaks or spreadsheet formulas."""
    if not text.strip() or text != text.strip():
        raise ValueError(f"The {what} {text!r} is blank or starts or ends with a space.")
    if _has_control(text):
        raise ValueError(f"The {what} {text!r} contains a line break or control character.")
    if text.startswith(FORMULA_STARTS):
        raise ValueError(
            f"The {what} may not start with {', '.join(FORMULA_STARTS)}: a spreadsheet "
            "opening the ratings file would run it as a formula."
        )


def safe_notes(notes: str) -> str:
    """One line; a leading formula character is kept as text with an apostrophe."""
    text = " ".join(notes.split())
    return f"'{text}" if text.startswith(FORMULA_STARTS) else text


def _has_control(text: str) -> bool:
    return any(unicodedata.category(char).startswith("C") for char in text)
