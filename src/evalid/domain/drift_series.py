"""A drift series built from the suite's own runs, one row per run (US-76, DR-0058)."""

import hashlib
import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from math import exp, log
from statistics import fmean
from typing import Literal

from evalid.domain.evaluation import CaseResult, EvaluationRun
from evalid.domain.suite_changes import require_whole_run

SeriesMetric = Literal["pass_rate", "score", "latency", "cost"]
SERIES_METRICS: dict[SeriesMetric, str] = {
    "pass_rate": "pass rate",
    "score": "mean score",
    "latency": "typical latency (ms)",
    "cost": "mean cost",
}
MAX_UNMEASURED = 0.05


@dataclass(frozen=True, slots=True)
class RecordedRun:
    run_at: datetime
    """Timezone-aware."""
    value: float
    metric: SeriesMetric
    suite: str
    """A hash of the cases, their definitions and repeats, and the run's setup."""
    cases: int
    unmeasured: int
    """Cases with no usable value, which the value leaves out."""


def summarize_run(run: EvaluationRun, metric: SeriesMetric, run_at: datetime) -> RecordedRun:
    """One run's value, averaging each case's repeats first. Raises ValueError for a run that
    would mislead the chart."""
    require_whole_run(run, run.label)
    cached = sum(case.cached for case in run.cases)
    if cached:
        raise ValueError(
            f"{run.label}: {cached} responses came from a cache, which would hide drift. Run "
            "the suite without it (promptfoo eval --no-cache)."
        )
    values: dict[str, list[float]] = defaultdict(list)
    lost = 0
    for case in run.cases:
        value = _value(case, metric)
        lost += value is None
        values[case.case_id].extend([] if value is None else [value])
    measured = [fmean(found) for found in values.values() if found]
    unmeasured = len(values) - len(measured)
    too_many = (
        (unmeasured, len(values), "cases"),
        (lost, len(run.cases), "results"),
    )
    for missing, total, noun in too_many:
        if missing > MAX_UNMEASURED * total:
            raise ValueError(
                f"{run.label}: {missing} of {total} {noun} have no usable "
                f"{SERIES_METRICS[metric]}, such as those with errors. The rest are a different "
                f"suite, so the run isn't recorded (at most {MAX_UNMEASURED:.0%} may be missing)."
            )
    center = fmean(measured)
    value = exp(center) if metric == "latency" else center
    return RecordedRun(run_at, value, metric, _suite(run), len(values), unmeasured)


def add_runs(
    recorded: Sequence[RecordedRun], new: Sequence[RecordedRun]
) -> tuple[tuple[RecordedRun, ...], int]:
    """The series with the new runs, and how many were added; a run already there is skipped.
    Raises ValueError if a run doesn't belong in the series."""
    rows = list(recorded)
    added = 0
    for run in sorted(new, key=lambda item: item.run_at):
        when = run.run_at.isoformat()
        if run in rows:
            continue
        if any(row.run_at == run.run_at for row in rows):
            raise ValueError(f"The series already has a different run at {when}.")
        if rows:
            last = rows[-1]
            if run.metric != last.metric:
                raise ValueError(
                    f"The series holds {last.metric}, not {run.metric}. Keep one file per metric."
                )
            if run.run_at < last.run_at:
                raise ValueError(
                    f"The run at {when} is older than the last one in the series "
                    f"({last.run_at.isoformat()}). Adding it could change the baseline."
                )
            if run.suite != last.suite:
                raise ValueError(
                    f"The run at {when} isn't of the same suite as the one before it: its cases, "
                    "checks, repeats, prompt or models differ. Start a new series."
                )
        rows.append(run)
        added += 1
    return tuple(rows), added


def _value(case: CaseResult, metric: SeriesMetric) -> float | None:
    """The case's value, with a latency as its logarithm; None if it has none."""
    if case.status == "error":
        return None
    if metric == "pass_rate":
        return 1.0 if case.status == "pass" else 0.0
    if metric == "score":
        return case.score
    if metric == "cost":
        return case.cost
    return log(case.latency_ms) if case.latency_ms is not None and case.latency_ms > 0 else None


def _suite(run: EvaluationRun) -> str:
    cases = sorted(
        [case.case_id, [] if case.definition is None else [list(p) for p in case.definition.parts]]
        for case in run.cases
    )
    text = json.dumps([cases, run.setup])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
