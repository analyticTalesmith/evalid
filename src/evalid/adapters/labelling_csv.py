"""Cases file and in-place ratings store for the labelling tool (DR-0014, DR-0017)."""

import csv
import hashlib
import io
import os
from pathlib import Path

from evalid.adapters.ratings_csv import OPTIONAL_COLUMNS, REQUIRED_COLUMNS, check_columns
from evalid.domain.labelling import LabelCase, RatingRow

CASE_COLUMNS = ("case_id", "content", "case_type")


class RatingsFileChangedError(OSError):
    """The ratings file changed on disk since the tool last read or wrote it."""


class CsvCasesReader:
    def read(self, source: Path) -> tuple[LabelCase, ...]:
        header, rows = _read_csv(source)
        unknown = [name for name in header if name not in CASE_COLUMNS]
        if unknown:
            raise ValueError(
                f"{source.name}: unknown column {unknown[0]!r}; allowed columns are "
                f"{', '.join(CASE_COLUMNS)}."
            )
        for name in ("case_id", "content"):
            if name not in header:
                raise ValueError(f"{source.name}: missing required column {name!r}.")
        cases: list[LabelCase] = []
        seen: set[str] = set()
        for line, row in rows:
            case_id = row["case_id"].strip()
            if not case_id:
                raise ValueError(f"{source.name} line {line}: case_id is blank.")
            if case_id in seen:
                raise ValueError(
                    f"{source.name} line {line}: case {case_id!r} appears more than once."
                )
            seen.add(case_id)
            content = row["content"].replace("\r\n", "\n").replace("\r", "\n")
            cases.append(LabelCase(case_id, content, row.get("case_type", "").strip() or None))
        if not cases:
            raise ValueError(f"{source.name} has no cases.")
        return tuple(cases)


class CsvRatingsStore:
    """The DR-0014 ratings file, read whole and replaced whole through a staging file."""

    def __init__(self, path: Path, *, dimension: str | None) -> None:
        self._path = path
        self._dimension = dimension
        self._columns: tuple[str, ...] = ()
        self._digest: str | None = None

    def load(self) -> tuple[RatingRow, ...]:
        self._digest = self._current_digest()
        if self._digest is None:
            return ()
        header, rows = _read_csv(self._path)
        check_columns(list(header))
        if self._dimension is None and "dimension" in header:
            raise ValueError(
                f"{self._path.name} has a dimension column; pass --dimension to say which "
                "dimension this session labels."
            )
        if self._dimension is not None and "dimension" not in header and rows:
            raise ValueError(
                f"{self._path.name} has no dimension column; omit --dimension or use a new "
                "ratings file."
            )
        self._columns = header
        result: list[RatingRow] = []
        seen: set[tuple[str, str, str | None]] = set()
        for line, row in rows:
            values = {
                name: row.get(name, "").strip() for name in (*REQUIRED_COLUMNS, *OPTIONAL_COLUMNS)
            }
            for name in ("case_id", "rater"):
                if not values[name]:
                    raise ValueError(f"{self._path.name} line {line}: {name} is blank.")
            if "dimension" in header and not values["dimension"]:
                raise ValueError(f"{self._path.name} line {line}: dimension is blank.")
            item = RatingRow(
                values["case_id"],
                values["rater"],
                values["rating"],
                values["dimension"] or None,
                values["case_type"] or None,
                row.get("notes", ""),
            )
            key = (item.case_id, item.rater, item.dimension)
            if key in seen:
                raise ValueError(
                    f"{self._path.name} line {line}: rater {item.rater!r} has more than one "
                    f"rating for case {item.case_id!r}."
                )
            seen.add(key)
            result.append(item)
        return tuple(result)

    def save(self, rows: tuple[RatingRow, ...]) -> None:
        columns = self._columns_for(rows)
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            values = {
                "case_id": row.case_id,
                "rater": row.rater,
                "rating": row.rating,
                "dimension": row.dimension or "",
                "case_type": row.case_type or "",
                "notes": row.notes,
            }
            writer.writerow([values[name] for name in columns])
        if self._current_digest() != self._digest:
            raise RatingsFileChangedError(
                f"{self._path.name} changed on disk since the tool read it (another program "
                "or a second labelling tool). Nothing was written; restart the tool to load "
                "the current file"
            )
        self._path.parent.mkdir(parents=True, exist_ok=True)
        staging = self._path.with_name(f".{self._path.name}.partial")
        try:
            staging.write_bytes(buffer.getvalue().encode("utf-8"))
            os.replace(staging, self._path)
        except OSError:
            staging.unlink(missing_ok=True)
            raise
        self._columns = columns
        self._digest = self._current_digest()

    def _current_digest(self) -> str | None:
        try:
            return hashlib.sha256(self._path.read_bytes()).hexdigest()
        except FileNotFoundError:
            return None

    def _columns_for(self, rows: tuple[RatingRow, ...]) -> tuple[str, ...]:
        wanted = set(REQUIRED_COLUMNS) | set(self._columns)
        if self._dimension is not None:
            wanted.add("dimension")
        if any(row.case_type for row in rows):
            wanted.add("case_type")
        if any(row.notes for row in rows):
            wanted.add("notes")
        return tuple(name for name in (*REQUIRED_COLUMNS, *OPTIONAL_COLUMNS) if name in wanted)


def _read_csv(source: Path) -> tuple[tuple[str, ...], list[tuple[int, dict[str, str]]]]:
    try:
        text = source.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError(f"{source.name} is not UTF-8 text.") from error
    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        header = tuple(cell.strip() for cell in next(reader, list[str]()))
        if not any(header):
            raise ValueError(f"{source.name} has no header row.")
        if len(set(header)) != len(header):
            raise ValueError(f"{source.name}: a column appears more than once in the header.")
        rows: list[tuple[int, dict[str, str]]] = []
        start = reader.line_num + 1
        for cells in reader:
            if not any(cell.strip() for cell in cells):
                start = reader.line_num + 1
                continue
            if len(cells) != len(header):
                raise ValueError(
                    f"{source.name} line {start} has {len(cells)} fields; the header has "
                    f"{len(header)}."
                )
            rows.append((start, dict(zip(header, cells, strict=True))))
            start = reader.line_num + 1
    except csv.Error as error:
        raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error
    return header, rows
