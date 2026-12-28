"""Read the case-facts CSV of DR-0019: one row per case, saying how cases relate."""

import csv
import io
from pathlib import Path

from evalid.domain.bias import CaseFacts, CaseFactsSet

REQUIRED_COLUMNS = ("case_id",)
OPTIONAL_COLUMNS = ("base_case_id", "variant", "source")


class CsvCaseFactsReader:
    def read(self, source: Path) -> CaseFactsSet:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return _parse(text, source)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> CaseFactsSet:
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
    if "case_id" not in columns:
        raise ValueError(f"{source.name} is missing the required column 'case_id'.")
    cases: list[CaseFacts] = []
    seen: set[str] = set()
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
            if not value:
                raise ValueError(f"{source.name} line {line}: {name} is blank.")
        if row["case_id"] in seen:
            raise ValueError(
                f"{source.name} line {line}: case {row['case_id']!r} appears more than once."
            )
        seen.add(row["case_id"])
        cases.append(
            CaseFacts(
                row["case_id"], row.get("base_case_id"), row.get("variant"), row.get("source")
            )
        )
    if not cases:
        raise ValueError(f"{source.name} has no cases.")
    return CaseFactsSet(source.stem, tuple(columns), tuple(cases))
