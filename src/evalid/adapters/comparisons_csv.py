"""Read the pairwise comparisons CSV of DR-0020: one row per head-to-head judgment."""

import csv
import io
from pathlib import Path

from evalid.domain.preference import TIE, Comparison, ComparisonSet

REQUIRED_COLUMNS = ("case_id", "system_a", "system_b", "winner")
OPTIONAL_COLUMNS = ("rater",)


class CsvComparisonsReader:
    def read(self, source: Path) -> ComparisonSet:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return _parse(text, source)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> ComparisonSet:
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
    rows: list[Comparison] = []
    for cells in reader:
        line = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(columns)}."
            )
        row = {name: cell.strip() for name, cell in zip(columns, cells, strict=True)}
        for name, value in row.items():
            if not value and name != "rater":
                raise ValueError(f"{source.name} line {line}: {name} is blank.")
        for name in ("system_a", "system_b"):
            if row[name].lower() == TIE:
                raise ValueError(
                    f"{source.name} line {line}: {name} is {row[name]!r}, which is reserved "
                    "for ties; rename the system."
                )
        if row["system_a"] == row["system_b"]:
            raise ValueError(
                f"{source.name} line {line}: system_a and system_b are both {row['system_a']!r}."
            )
        if row["winner"] not in (row["system_a"], row["system_b"], TIE):
            raise ValueError(
                f"{source.name} line {line}: winner {row['winner']!r} is neither "
                f"{row['system_a']!r}, {row['system_b']!r} nor {TIE!r}."
            )
        rows.append(
            Comparison(
                row["case_id"],
                row["system_a"],
                row["system_b"],
                row["winner"],
                row.get("rater") or None,
            )
        )
    if not rows:
        raise ValueError(f"{source.name} has no comparisons.")
    return ComparisonSet(source.stem, tuple(rows))
