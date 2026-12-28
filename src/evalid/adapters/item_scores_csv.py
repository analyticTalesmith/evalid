"""Read the item scores CSV of DR-0022: one row per score of a subject on an item."""

import csv
import io
import re
from math import isfinite
from pathlib import Path

from evalid.domain.item_analysis import ItemScore, ItemScoreSet

COLUMNS = ("subject_id", "item_id", "score")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


class CsvItemScoresReader:
    def read(self, source: Path) -> ItemScoreSet:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return _parse(text, source)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> ItemScoreSet:
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header or not any(cell.strip() for cell in header):
        raise ValueError(f"{source.name} has no header row.")
    columns = [cell.strip() for cell in header]
    for name in columns:
        if columns.count(name) > 1:
            raise ValueError(f"Column {name!r} appears more than once in {source.name}.")
        if name not in COLUMNS:
            raise ValueError(
                f"Unknown column {name!r} in {source.name}; allowed columns are "
                f"{', '.join(COLUMNS)}."
            )
    for name in COLUMNS:
        if name not in columns:
            raise ValueError(f"{source.name} is missing the required column {name!r}.")
    rows: list[ItemScore] = []
    seen: dict[tuple[str, str], int] = {}
    blanks = 0
    subjects: dict[str, None] = {}
    for cells in reader:
        line = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(columns)}."
            )
        row = {name: cell.strip() for name, cell in zip(columns, cells, strict=True)}
        for name in ("subject_id", "item_id"):
            if not row[name]:
                raise ValueError(f"{source.name} line {line}: {name} is blank.")
        key = (row["subject_id"], row["item_id"])
        if key in seen:
            raise ValueError(
                f"{source.name} line {line}: subject {key[0]!r} already has a score for item "
                f"{key[1]!r} on line {seen[key]}."
            )
        seen[key] = line
        subjects.setdefault(row["subject_id"], None)
        if not row["score"]:
            blanks += 1
            continue
        if not _NUMBER.fullmatch(row["score"]) or not isfinite(float(row["score"])):
            raise ValueError(
                f"{source.name} line {line}: score {row['score']!r} is not a plain decimal number."
            )
        rows.append(ItemScore(row["subject_id"], row["item_id"], row["score"]))
    if not rows:
        raise ValueError(f"{source.name} has no scores.")
    return ItemScoreSet(source.stem, tuple(rows), blanks, tuple(subjects))
