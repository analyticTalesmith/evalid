"""Read the ratings CSV contract of DR-0014: one row per rating, notes discarded."""

import csv
import io
from pathlib import Path

from evalid.domain.agreement import Rating, RatingSet

REQUIRED_COLUMNS = ("case_id", "rater", "rating")
OPTIONAL_COLUMNS = ("dimension", "case_type", "notes")


class CsvRatingsReader:
    def read(self, source: Path) -> RatingSet:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return _parse(text, source)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> RatingSet:
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header or not any(cell.strip() for cell in header):
        raise ValueError(f"{source.name} has no header row.")
    columns = [cell.strip() for cell in header]
    check_columns(columns)
    position = {name: index for index, name in enumerate(columns)}
    ratings: list[Rating] = []
    seen: set[tuple[str, str, str | None]] = set()
    case_types: dict[str, str | None] = {}
    blank = 0
    for cells in reader:
        line_number = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"{source.name} line {line_number} has {len(cells)} fields; the header "
                f"has {len(columns)}."
            )
        row = {name: cells[index].strip() for name, index in position.items()}
        rating = _rating(row, source.name, line_number)
        key = (rating.case_id, rating.rater, rating.dimension)
        if key in seen:
            raise ValueError(
                f"{source.name} line {line_number}: rater {rating.rater!r} has more than "
                f"one rating for case {rating.case_id!r}"
                + ("" if rating.dimension is None else f" on {rating.dimension!r}")
                + "."
            )
        seen.add(key)
        known = case_types.setdefault(rating.case_id, rating.case_type)
        if known != rating.case_type:
            raise ValueError(
                f"{source.name} line {line_number}: case {rating.case_id!r} has two "
                f"case_type values ({known!r} and {rating.case_type!r})."
            )
        if rating.value:
            ratings.append(rating)
        else:
            blank += 1
    if not ratings:
        raise ValueError(f"{source.name} has no ratings.")
    return RatingSet(label=source.stem, ratings=tuple(ratings), blank_ratings=blank)


def check_columns(columns: list[str]) -> None:
    for name in columns:
        if columns.count(name) > 1:
            raise ValueError(f"Column {name!r} appears more than once in the header.")
    allowed = (*REQUIRED_COLUMNS, *OPTIONAL_COLUMNS)
    unknown = [name for name in columns if name not in allowed]
    if unknown:
        raise ValueError(
            f"Unknown column {unknown[0]!r}; allowed columns are {', '.join(allowed)}."
        )
    missing = [name for name in REQUIRED_COLUMNS if name not in columns]
    if missing:
        raise ValueError(f"Missing required column {missing[0]!r}.")


def _rating(row: dict[str, str], source: str, line_number: int) -> Rating:
    for name in ("case_id", "rater"):
        if not row[name]:
            raise ValueError(f"{source} line {line_number}: {name} is blank.")
    if "dimension" in row and not row["dimension"]:
        raise ValueError(
            f"{source} line {line_number}: dimension is blank; every row must name its "
            "dimension when the column exists."
        )
    return Rating(
        case_id=row["case_id"],
        rater=row["rater"],
        value=row["rating"],
        dimension=row.get("dimension"),
        case_type=row.get("case_type") or None,
    )
