"""Read the outcomes CSV of DR-0028: one row per independent unit."""

import csv
import io
from pathlib import Path

from evalid.domain.categorical import CategoricalData, Observation

REQUIRED = ("unit_id", "group", "outcome")
OPTIONAL = ("cluster",)


class CsvOutcomesReader:
    def read(self, source: Path) -> CategoricalData:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return CategoricalData(source.stem, _parse(text, source))
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> tuple[Observation, ...]:
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header or not any(cell.strip() for cell in header):
        raise ValueError(f"{source.name} has no header row.")
    columns = [cell.strip() for cell in header]
    allowed = (sorted(REQUIRED), sorted(REQUIRED + OPTIONAL))
    if sorted(columns) not in allowed:
        raise ValueError(
            f"{source.name} must have the columns {', '.join(REQUIRED)}, and optionally "
            f"cluster; it has {', '.join(repr(c) for c in columns)}."
        )
    observations: list[Observation] = []
    for cells in reader:
        line = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != len(columns):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(columns)}."
            )
        row = {name: cell.strip() for name, cell in zip(columns, cells, strict=True)}
        for name in columns:
            if not row[name]:
                raise ValueError(
                    f"{source.name} line {line}: {name} is blank"
                    + (
                        "; give every unit its cluster (its own id if it is alone), or drop "
                        "the column."
                        if name == "cluster"
                        else "."
                    )
                )
        observations.append(
            Observation(row["unit_id"], row["group"], row["outcome"], row.get("cluster") or None)
        )
    if not observations:
        raise ValueError(f"{source.name} has no rows.")
    return tuple(observations)
