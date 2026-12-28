"""A series of scheduled runs as CSV: run_at and value written by hand (US-46, DR-0049), or
the wider rows that `--add-run` records (US-76, DR-0058)."""

import csv
import io
from collections.abc import Sequence
from datetime import datetime
from math import isfinite
from pathlib import Path

from evalid.adapters.gate_outputs import AtomicFileStore
from evalid.domain.drift import DriftSeries, RunPoint
from evalid.domain.drift_series import SERIES_METRICS, RecordedRun, SeriesMetric

COLUMNS = ("run_at", "value")
RECORDED_COLUMNS = (*COLUMNS, "metric", "suite", "cases", "unmeasured")


class CsvDriftSeriesStore:
    def read(self, source: Path, metric: str | None) -> DriftSeries:
        columns, rows = _rows(source)
        if not rows:
            raise ValueError(f"{source.name} has no rows.")
        if columns == RECORDED_COLUMNS:
            recorded = _recorded(rows, source)
            names = sorted({run.metric for run in recorded})
            if len(names) > 1 or metric not in (None, names[0]):
                raise ValueError(
                    f"{source.name} holds {' and '.join(names)}, not {metric or 'one metric'}."
                )
            if len({run.suite for run in recorded}) > 1:
                raise ValueError(
                    f"{source.name} mixes runs of different suites or models; keep one file each."
                )
            points = [RunPoint(run.run_at, run.value, run.unmeasured) for run in recorded]
            one_case = 1 / recorded[0].cases if recorded[0].metric == "pass_rate" else 0
            return _in_order(source, SERIES_METRICS[recorded[0].metric], points, one_case)
        points = [
            RunPoint(_time(cells["run_at"], source, line), _value(cells["value"], source, line))
            for line, cells in rows
        ]
        return _in_order(source, metric or "value", points)

    def read_recorded(self, source: Path) -> tuple[RecordedRun, ...]:
        """The recorded runs, or none if there is no file yet."""
        if not source.exists():
            return ()
        columns, rows = _rows(source)
        if columns != RECORDED_COLUMNS:
            raise ValueError(
                f"{source.name} wasn't started with --add-run, so nothing says which suite and "
                "metric its rows are. Give --data a new path to start a series."
            )
        return tuple(_recorded(rows, source))

    def write(self, destination: Path, runs: Sequence[RecordedRun]) -> None:
        text = io.StringIO(newline="")
        writer = csv.writer(text, lineterminator="\n")
        writer.writerow(RECORDED_COLUMNS)
        writer.writerows(
            (r.run_at.isoformat(), repr(r.value), r.metric, r.suite, r.cases, r.unmeasured)
            for r in runs
        )
        AtomicFileStore().replace_all(((destination, text.getvalue()),))


def _in_order(
    source: Path, metric: str, points: list[RunPoint], smallest_sigma: float = 0
) -> DriftSeries:
    points.sort(key=lambda point: point.run_at)
    for earlier, later in zip(points, points[1:], strict=False):
        if earlier.run_at == later.run_at:
            raise ValueError(
                f"{source.name} has a run at {later.run_at.isoformat()} more than once; "
                "each scheduled run is one row."
            )
    return DriftSeries(source.stem, metric, tuple(points), smallest_sigma)


def _rows(source: Path) -> tuple[tuple[str, ...], list[tuple[int, dict[str, str]]]]:
    """Which set of columns the file has, and each row's cells by name with its line number."""
    try:
        text = source.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise ValueError(f"Cannot read {source.name} as UTF-8 text: {error}.") from None
    try:
        return _parse(text, source)
    except csv.Error as error:
        raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from None


def _parse(text: str, source: Path) -> tuple[tuple[str, ...], list[tuple[int, dict[str, str]]]]:
    reader = csv.reader(io.StringIO(text, newline=""))
    first = next(reader, None)
    header = [] if first is None else [cell.strip() for cell in first]
    columns = next((c for c in (COLUMNS, RECORDED_COLUMNS) if sorted(header) == sorted(c)), None)
    if columns is None:
        raise ValueError(
            f"{source.name} must have exactly the columns run_at and value (one row per run), "
            "or be a series started with --add-run."
        )
    rows: list[tuple[int, dict[str, str]]] = []
    for cells in reader:
        if not any(cell.strip() for cell in cells):
            continue
        line = reader.line_num
        if len(cells) != len(header):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(header)}."
            )
        rows.append((line, dict(zip(header, (c.strip() for c in cells), strict=True))))
    return columns, rows


def _recorded(rows: list[tuple[int, dict[str, str]]], source: Path) -> list[RecordedRun]:
    names: dict[str, SeriesMetric] = {name: name for name in SERIES_METRICS}
    runs: list[RecordedRun] = []
    for line, cells in rows:
        metric = names.get(cells["metric"])
        counts = (cells["cases"], cells["unmeasured"])
        if (
            metric is None
            or not all(c.isascii() and c.isdigit() for c in counts)
            or int(counts[0]) == 0
        ):
            raise ValueError(f"{source.name} line {line} isn't a row that --add-run wrote.")
        runs.append(
            RecordedRun(
                _time(cells["run_at"], source, line),
                _value(cells["value"], source, line),
                metric,
                cells["suite"],
                int(counts[0]),
                int(counts[1]),
            )
        )
    return runs


def _time(text: str, source: Path, line: int) -> datetime:
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(
            f"{source.name} line {line}: run_at must be an ISO 8601 time such as "
            "2026-11-30T06:00:00Z."
        ) from None
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError(
            f"{source.name} line {line}: run_at has no time zone. Add Z or an offset such as "
            "+00:00, so runs compare correctly across machines and clock changes."
        )
    return moment


def _value(text: str, source: Path, line: int) -> float:
    try:
        number = float("nan") if "_" in text else float(text)  # float() accepts 1_0
    except ValueError:
        number = float("nan")
    if not isfinite(number):
        raise ValueError(f"{source.name} line {line}: value is not a finite number.")
    return number
