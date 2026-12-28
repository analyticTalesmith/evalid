"""Read the subject groups CSV of DR-0024: one group per subject."""

import csv
import io
from pathlib import Path

COLUMNS = ("subject_id", "group")


class CsvSubjectGroupsReader:
    def read(self, source: Path) -> dict[str, str]:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return _parse(text, source)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> dict[str, str]:
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header or not any(cell.strip() for cell in header):
        raise ValueError(f"{source.name} has no header row.")
    columns = [cell.strip() for cell in header]
    if sorted(columns) != sorted(COLUMNS):
        raise ValueError(
            f"{source.name} must have exactly the columns {', '.join(COLUMNS)}; it has "
            f"{', '.join(repr(c) for c in columns)}."
        )
    groups: dict[str, str] = {}
    lines: dict[str, int] = {}
    for cells in reader:
        line = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(columns)}."
            )
        row = {name: cell.strip() for name, cell in zip(columns, cells, strict=True)}
        for name in COLUMNS:
            if not row[name]:
                raise ValueError(f"{source.name} line {line}: {name} is blank.")
        subject = row["subject_id"]
        if subject in groups:
            raise ValueError(
                f"{source.name} line {line}: subject {subject!r} already has a group on line "
                f"{lines[subject]}."
            )
        groups[subject] = row["group"]
        lines[subject] = line
    if not groups:
        raise ValueError(f"{source.name} has no subjects.")
    return groups
