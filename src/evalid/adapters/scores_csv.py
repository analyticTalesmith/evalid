"""Read the scores CSV of DR-0021: one row per score by a rater in a run."""

import csv
import io
from pathlib import Path

from evalid.domain.generalizability import Score, ScoreSet

REQUIRED_COLUMNS = ("case_id", "rater", "score")
OPTIONAL_COLUMNS = ("run", "dimension")


class CsvScoresReader:
    def read(self, source: Path) -> ScoreSet:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return _parse(text, source)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> ScoreSet:
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header or not any(cell.strip() for cell in header):
        raise ValueError(f"{source.name} has no header row.")
    columns = [cell.strip() for cell in header]
    allowed = (*REQUIRED_COLUMNS, *OPTIONAL_COLUMNS)
    for name in columns:
        if columns.count(name) > 1:
            raise ValueError(f"Column {name!r} appears more than once in {source.name}.")
        if name not in allowed:
            raise ValueError(
                f"Unknown column {name!r} in {source.name}; allowed columns are "
                f"{', '.join(allowed)}."
            )
    for name in REQUIRED_COLUMNS:
        if name not in columns:
            raise ValueError(f"{source.name} is missing the required column {name!r}.")
    rows: list[Score] = []
    seen: dict[tuple[str, str, str | None, str | None], int] = {}
    blanks = 0
    for cells in reader:
        line = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(columns)}."
            )
        row = {name: cell.strip() for name, cell in zip(columns, cells, strict=True)}
        for name in ("case_id", "rater"):
            if not row[name]:
                raise ValueError(f"{source.name} line {line}: {name} is blank.")
        for name in ("run", "dimension"):
            if name in row and not row[name]:
                raise ValueError(f"{source.name} line {line}: {name} is blank.")
        run = row.get("run") or None
        dimension = row.get("dimension") or None
        key = (row["case_id"], row["rater"], run, dimension)
        if key in seen:
            raise ValueError(
                f"{source.name} line {line}: {row['rater']!r} already scored case "
                f"{row['case_id']!r}"
                + (f" in run {run!r}" if run else "")
                + (f" on {dimension!r}" if dimension else "")
                + f" on line {seen[key]}."
            )
        seen[key] = line
        if not row["score"]:
            blanks += 1
            continue
        try:
            float(row["score"])
        except ValueError:
            raise ValueError(
                f"{source.name} line {line}: score {row['score']!r} is not a number."
            ) from None
        rows.append(Score(row["case_id"], row["rater"], run, row["score"], dimension))
    if not rows:
        raise ValueError(f"{source.name} has no scores.")
    return ScoreSet(source.stem, tuple(rows), blanks)
