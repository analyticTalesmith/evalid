"""Generic JSONL: one case result per line (DR-0047).

Each line is a JSON object with `case_id` and, as the command needs them, `outcome`, `score`,
`latency_ms`, `cost`, `expected`, `predicted`, `tags`, `checks`
and `case_version`. An accepted baseline
also has `evalid_definition` (DR-0056). Every other field is ignored and never read, so a
file may carry prompts and outputs without them reaching a report (DR-0002).
"""

import hashlib
import json
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import cast

from evalid.domain.classification import ClassificationCase, ClassificationRun
from evalid.domain.evaluation import (
    CaseResult,
    Definition,
    EvaluationRun,
    NamedCheck,
    ResultStatus,
)
from evalid.domain.labels import MAX_LABEL, label_shaped
from evalid.domain.means import Measurement

OUTCOMES: tuple[ResultStatus, ...] = ("pass", "fail", "error")
METRIC_FIELDS = {"score": "score", "latency": "latency_ms", "cost": "cost"}


@dataclass(frozen=True, slots=True)
class JsonlCase:
    line: int
    case_id: str
    outcome: ResultStatus | None
    numbers: dict[str, float]
    """The finite numbers among `score`, `latency_ms` and `cost`."""
    expected: str | None
    predicted: str | None
    """The prediction if it is label-shaped, otherwise None (DR-0002)."""
    has_prediction: bool
    """The row has a `predicted` string, label-shaped or not."""
    tags: tuple[str, ...]
    definition: Definition | None
    """What changes when the case is edited (DR-0056)."""
    checks: tuple[NamedCheck, ...]


def read_jsonl_cases(source: Path) -> list[JsonlCase]:
    """Every case in the file, checked line by line. Raises ValueError naming the line."""
    try:
        text = source.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        raise ValueError(f"Cannot read the JSONL file {source}: {error}.") from None
    cases: list[JsonlCase] = []
    # Split on newlines only: str.splitlines() also splits on U+2028 and U+0085, which may
    # appear unescaped inside a JSON string.
    for number, line in enumerate(text.split("\n"), start=1):
        if line.strip():
            cases.append(_read_line(source, number, line.removesuffix("\r")))
    if not cases:
        raise ValueError(f"{source.name} has no case: every line is blank.")
    return cases


def jsonl_run(source: Path) -> EvaluationRun:
    """Pass, fail and error per case, for `compare` and `gate`."""
    cases: list[CaseResult] = []
    for case in read_jsonl_cases(source):
        if case.outcome is None:
            raise ValueError(
                f"{source.name} line {case.line}: `outcome` (pass, fail or error) is required "
                "to compare pass rates."
            )
        cases.append(
            CaseResult(
                case.case_id,
                case.outcome,
                case.numbers.get("score"),
                case.tags,
                case.definition,
                latency_ms=case.numbers.get("latency_ms"),
                cost=case.numbers.get("cost"),
                checks=case.checks,
            )
        )
    return EvaluationRun(label=source.stem, eval_id=None, cases=tuple(cases))


def jsonl_measurements(
    source: Path, group: str, metric: str
) -> tuple[list[Measurement], dict[str, int]]:
    """One value of the metric per usable case, and the count of cases left out by reason."""
    field = METRIC_FIELDS[metric]
    measurements: list[Measurement] = []
    left_out: dict[str, int] = {}
    for case in read_jsonl_cases(source):
        if case.outcome == "error":
            reason = "error rows"
        elif field not in case.numbers:
            reason = f"rows without a {metric}"
        else:
            measurements.append(Measurement(case.case_id, group, case.numbers[field]))
            continue
        left_out[reason] = left_out.get(reason, 0) + 1
    return measurements, left_out


def jsonl_classification(source: Path) -> ClassificationRun:
    """Reference and predicted labels per case, for classification commands."""
    cases: list[ClassificationCase] = []
    for case in read_jsonl_cases(source):
        if case.expected is None:
            raise ValueError(
                f"{source.name} line {case.line}: `expected` (the reference label) is required "
                "for classification."
            )
        error = case.outcome == "error"
        if not error and not case.has_prediction:
            raise ValueError(
                f"{source.name} line {case.line}: `predicted` (the predicted label) is required "
                "for classification unless the outcome is error."
            )
        predicted = None if error else case.predicted
        status = "error" if error else "ok"
        cases.append(ClassificationCase(case.case_id, case.expected, predicted, status))
    ids = [case.case_id for case in cases]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{source.name} repeats a case_id; classification needs one per case.")
    return ClassificationRun(label=source.stem, eval_id=None, cases=tuple(cases))


class _RepeatedKeys(dict[str, object]):
    """A JSON object that gives a key more than once; only the last value is left."""


def _object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    found = dict(pairs)
    return found if len(found) == len(pairs) else _RepeatedKeys(found)


def _read_line(source: Path, number: int, line: str) -> JsonlCase:
    where = f"{source.name} line {number}"
    try:
        parsed: object = json.loads(
            line, parse_constant=_refuse_constant, object_pairs_hook=_object
        )
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{where} is not a JSON object ({error}).") from None
    if not isinstance(parsed, dict):
        raise ValueError(f"{where} is not a JSON object.")
    if isinstance(parsed, _RepeatedKeys):
        raise ValueError(f"{where} gives a field more than once.")
    row = cast(dict[str, object], parsed)
    case_id = _label(row.get("case_id"), "case_id", where)
    outcome = row.get("outcome")
    if outcome is not None and outcome not in OUTCOMES:
        raise ValueError(
            f"{where}: `outcome` must be pass, fail or error, not {describe_value(outcome)}."
        )
    numbers: dict[str, float] = {}
    for field in METRIC_FIELDS.values():
        value = row.get(field)
        if value is None:
            continue
        finite = finite_number(value)
        if finite is None:
            raise ValueError(f"{where}: `{field}` must be a finite number.")
        numbers[field] = finite
    raw_expected = row.get("expected")
    expected = None if raw_expected is None else _label(raw_expected, "expected", where)
    predicted = row.get("predicted")
    if predicted is not None and not isinstance(predicted, str):
        raise ValueError(f"{where}: `predicted` must be a string or null.")
    return JsonlCase(
        number,
        case_id,
        outcome,
        numbers,
        expected,
        label_shaped(predicted) if predicted is not None else None,
        predicted is not None,
        _tags(row.get("tags"), where),
        _definition(row.get("evalid_definition"), row.get("case_version"), expected, where),
        _checks(row.get("checks"), where),
    )


def _definition(
    accepted: object, version: object, expected: str | None, where: str
) -> Definition | None:
    """The definition an accepted baseline carries, else hashes of the case's version and
    expected label."""
    if accepted is not None:
        return _stored_definition(accepted, where)
    given = {
        "expected": expected,
        "version": None if version is None else _label(version, "case_version", where),
    }
    parts = tuple(
        (name, hashlib.sha256(text.encode("utf-8")).hexdigest())
        for name, text in given.items()
        if text is not None
    )
    return Definition(parts) if parts else None


def _stored_definition(value: object, where: str) -> Definition:
    fields = cast(dict[str, object], value) if isinstance(value, dict) else {}
    parts, reads_files = fields.get("parts"), fields.get("reads_files")
    hashes = cast(dict[str, object], parts) if isinstance(parts, dict) else {}
    texts = {name: text for name, text in hashes.items() if isinstance(text, str)}
    if not isinstance(parts, dict) or len(texts) != len(hashes) or type(reads_files) is not bool:
        raise ValueError(
            f"{where}: `evalid_definition` is damaged. `evalid baseline accept` writes this field; "
            "accept the baseline again."
        )
    return Definition(tuple(sorted(texts.items())), reads_files)


def _label(value: object, field: str, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where}: `{field}` must be a non-empty string.")
    label = label_shaped(value)
    if label is None:
        raise ValueError(
            f"{where}: `{field}` must be one line of at most {MAX_LABEL} printable characters."
        )
    return label


def _tags(value: object, where: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ValueError(f"{where}: `tags` must be a list of strings.")
    tags: list[str] = []
    for tag in cast(list[object], value):
        tags.append(_label(tag, "tags", where))
    return tuple(tags)


def _checks(value: object, where: str) -> tuple[NamedCheck, ...]:
    if value is None:
        return ()
    results = cast(dict[str, object], value) if isinstance(value, dict) else {"": value}
    checks: list[NamedCheck] = []
    for name, passed in sorted(results.items()):
        if not isinstance(value, dict) or not isinstance(passed, bool | None):
            raise ValueError(
                f"{where}: `checks` must be an object of check names, each true, false or null "
                "(not run)."
            )
        checks.append(NamedCheck(_label(name, "checks", where), passed))
    if isinstance(value, _RepeatedKeys) or len({check.name for check in checks}) < len(checks):
        raise ValueError(f"{where}: `checks` gives a name more than once.")
    return tuple(checks)


def finite_number(value: object) -> float | None:
    """The value as a float if it is a finite JSON number (not a boolean), else None. A JSON
    integer too large for a float is not finite."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if isfinite(number) else None


def describe_value(value: object) -> str:
    """A value for an error message, without repeating text that may be model output: a
    label-shaped string or a short number is shown, anything else only by its kind."""
    if isinstance(value, str):
        label = label_shaped(value)
        return repr(label) if label is not None and label == value else "text that is not a label"
    if isinstance(value, bool) or value is None:
        return json.dumps(value)
    if isinstance(value, int | float):
        shown = repr(value)
        return shown if len(shown) <= 24 else "a number too long to show"
    return "a list" if isinstance(value, list) else "an object"


def _refuse_constant(name: str) -> object:
    raise ValueError(f"{name} is not a JSON number")
