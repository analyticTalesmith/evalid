"""Read the measurements CSV of DR-0029: one value of a metric per unit and group."""

import csv
import io
from math import isfinite
from pathlib import Path

from evalid.domain.means import Measurement, MeasurementData

REQUIRED = ("unit_id", "group", "value")
OPTIONAL = ("cluster",)


class CsvMeasurementsReader:
    def read(self, source: Path, metric: str) -> MeasurementData:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            return MeasurementData(source.stem, metric, _parse(text, source))
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from error


def _parse(text: str, source: Path) -> tuple[Measurement, ...]:
    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if not header or not any(cell.strip() for cell in header):
        raise ValueError(f"{source.name} has no header row.")
    columns = [cell.strip() for cell in header]
    if sorted(columns) not in (sorted(REQUIRED), sorted(REQUIRED + OPTIONAL)):
        raise ValueError(
            f"{source.name} must have the columns {', '.join(REQUIRED)}, and optionally "
            f"cluster; it has {', '.join(repr(c) for c in columns)}."
        )
    measurements: list[Measurement] = []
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
                hint = (
                    "; give every unit its cluster (its own id if it is alone), or drop the column."
                    if name == "cluster"
                    else "."
                )
                raise ValueError(f"{source.name} line {line}: {name} is blank{hint}")
        try:
            value = float(row["value"])
        except ValueError:
            value = float("nan")
        if not isfinite(value):
            raise ValueError(
                f"{source.name} line {line}: value {row['value']!r} is not a finite number."
            )
        measurements.append(
            Measurement(row["unit_id"], row["group"], value, row.get("cluster") or None)
        )
    if not measurements:
        raise ValueError(f"{source.name} has no rows.")
    return tuple(measurements)
