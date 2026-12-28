"""Read the long-format results CSV of DR-0034: case_id, one column per declared factor,
an optional run, and an outcome."""

import csv
import io
from math import isfinite
from pathlib import Path

from evalid.domain.results_table import (
    Observation,
    OutcomeKind,
    ResultsTable,
    check_undeclared,
)

PASS = {"pass", "true", "1", "yes"}
FAIL = {"fail", "false", "0", "no"}
RESERVED = ("case_id", "run", "outcome")


class CsvResultsReader:
    def read(
        self, source: Path, factors: tuple[str, ...], outcome: OutcomeKind, metric: str
    ) -> ResultsTable:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            observations = _parse(text, source, factors, outcome)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error
        return ResultsTable(source.stem, factors, outcome, metric, observations)


def _parse(
    text: str, source: Path, factors: tuple[str, ...], outcome: OutcomeKind
) -> tuple[Observation, ...]:
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header or not any(cell.strip() for cell in header):
        raise ValueError(f"{source.name} has no header row.")
    columns = [cell.strip() for cell in header]
    repeated = sorted({name for name in columns if columns.count(name) > 1})
    if repeated:
        raise ValueError(f"{source.name} has the column {repeated[0]!r} more than once.")
    for name in ("case_id", "outcome", *factors):
        if name not in columns:
            raise ValueError(
                f"{source.name} has no {name!r} column; it has "
                f"{', '.join(repr(c) for c in columns)}. Each declared --factor must be a column."
            )
    reserved = [name for name in factors if name in RESERVED]
    if reserved:
        raise ValueError(f"{reserved[0]!r} is a reserved column and cannot be a factor.")
    undeclared = [name for name in columns if name not in RESERVED and name not in factors]
    rows: list[dict[str, str]] = []
    for cells in reader:
        line = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(columns)}."
            )
        row = {name: cell.strip() for name, cell in zip(columns, cells, strict=True)}
        for name in ("case_id", "outcome", *factors):
            if not row[name]:
                raise ValueError(f"{source.name} line {line}: {name} is blank.")
        row["__line"] = str(line)
        rows.append(row)
    if not rows:
        raise ValueError(f"{source.name} has no rows.")
    for name in undeclared:
        check_undeclared(
            name,
            [(row["case_id"], tuple(row[f] for f in factors), row[name]) for row in rows],
            source.name,
        )
    return tuple(
        Observation(
            row["case_id"],
            tuple(row[name] for name in factors),
            row.get("run") or None,
            _value(row["outcome"], outcome, source, row["__line"]),
        )
        for row in rows
    )


def _value(text: str, outcome: OutcomeKind, source: Path, line: str) -> float:
    if outcome == "pass-fail":
        lowered = text.lower()
        if lowered in PASS:
            return 1.0
        if lowered in FAIL:
            return 0.0
        raise ValueError(
            f"{source.name} line {line}: outcome {text!r} is not pass/fail "
            "(pass, fail, true, false, yes, no, 1, 0)."
        )
    try:
        value = float(text)
    except ValueError:
        value = float("nan")
    if not isfinite(value):
        raise ValueError(f"{source.name} line {line}: outcome {text!r} is not a finite number.")
    return value
