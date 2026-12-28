"""Read repeated runs of each case, from a run file or a CSV (US-45, DR-0048).

A run file is any format DR-0047 reads: a Promptfoo export made with --repeat, a JSONL file
that repeats each case_id, or an Inspect log with several epochs. A CSV has the columns
case_id and value, one row per run.
"""

import csv
import io
from math import isfinite
from pathlib import Path
from typing import cast

from evalid.adapters.run_formats import METRIC_NAMES, AnyMetricReader, AnyRunReader
from evalid.domain.labels import MAX_LABEL, label_shaped
from evalid.domain.means import PromptfooMetric
from evalid.domain.repeatability import CaseRuns, RepeatedRuns, Scale

COLUMNS = ("case_id", "value")


class RepeatedRunsFileReader:
    def read_run(self, source: Path, metric: str, scorer: str | None) -> RepeatedRuns:
        if metric == "outcome":
            run = AnyRunReader(scorer).read(source)
            by_case: dict[str, list[str]] = {}
            for case in run.cases:
                by_case.setdefault(case.case_id, []).append(case.status)
            cases = tuple(CaseRuns(case, labels=tuple(runs)) for case, runs in by_case.items())
            return RepeatedRuns(source.stem, "outcome", "nominal", cases, ())
        values, left_out = AnyMetricReader(scorer).read_one(
            source, "runs", cast(PromptfooMetric, metric)
        )
        if not values:
            raise ValueError(
                f"{source.name} has no usable {METRIC_NAMES[metric]} values: no case records "
                "one. Choose another --metric, or --metric outcome for pass or fail."
            )
        by_value: dict[str, list[float]] = {}
        for measurement in values:
            by_value.setdefault(measurement.unit_id, []).append(measurement.value)
        cases = tuple(CaseRuns(case, values=tuple(runs)) for case, runs in by_value.items())
        return RepeatedRuns(
            source.stem, METRIC_NAMES[metric], "numeric", cases, tuple(left_out.items())
        )

    def read_csv(self, source: Path, scale: Scale, metric: str) -> RepeatedRuns:
        try:
            text = source.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as error:
            raise ValueError(f"Cannot read {source.name} as UTF-8 text: {error}.") from None
        try:
            rows = _rows(text, source)
        except csv.Error as error:
            raise ValueError(f"{source.name} is not a readable CSV file: {error}.") from None
        labels: dict[str, list[str]] = {}
        values: dict[str, list[float]] = {}
        for line, case_id, cell in rows:
            if scale == "nominal":
                label = label_shaped(cell)
                if label is None:
                    raise ValueError(
                        f"{source.name} line {line}: a nominal value must be one line of at "
                        f"most {MAX_LABEL} printable characters."
                    )
                labels.setdefault(case_id, []).append(label)
                continue
            try:
                number = float(cell)
            except ValueError:
                number = float("nan")
            if not isfinite(number):
                raise ValueError(f"{source.name} line {line}: the value is not a finite number.")
            values.setdefault(case_id, []).append(number)
        if scale == "nominal":
            cases = tuple(CaseRuns(case, labels=tuple(runs)) for case, runs in labels.items())
        else:
            cases = tuple(CaseRuns(case, values=tuple(runs)) for case, runs in values.items())
        return RepeatedRuns(source.stem, metric, scale, cases, ())


def _rows(text: str, source: Path) -> list[tuple[int, str, str]]:
    reader = csv.reader(io.StringIO(text, newline=""))
    first = next(reader, None)
    header = [] if first is None else [cell.strip() for cell in first]
    if sorted(header) != sorted(COLUMNS):
        raise ValueError(
            f"{source.name} must have exactly the columns case_id and value (one row per run)."
        )
    at = {name: header.index(name) for name in COLUMNS}
    rows: list[tuple[int, str, str]] = []
    for cells in reader:
        if not any(cell.strip() for cell in cells):
            continue
        line = reader.line_num
        if len(cells) != len(header):
            raise ValueError(
                f"{source.name} line {line} has {len(cells)} fields; the header has {len(header)}."
            )
        case_id = label_shaped(cells[at["case_id"]])
        if case_id is None:
            raise ValueError(
                f"{source.name} line {line}: case_id must be one line of 1 to {MAX_LABEL} "
                "printable characters."
            )
        rows.append((line, case_id, cells[at["value"]].strip()))
    if not rows:
        raise ValueError(f"{source.name} has no rows.")
    return rows
