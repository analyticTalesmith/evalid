"""JSON results: a versioned envelope around a command's domain result (DR-0044).

The verdict and readings come from the same plain-language readings the Markdown reports
open with, so the JSON and the report cannot disagree.
"""

import dataclasses
import datetime
import json
import math
from collections.abc import Iterable, Mapping
from enum import Enum
from pathlib import PurePath
from typing import Any, cast

from evalid.adapters.markdown_anova_report import reading as anova_reading
from evalid.adapters.markdown_categorical_report import reading as categorical_reading
from evalid.adapters.markdown_classification_report import comparison_reading, summary_reading
from evalid.adapters.markdown_consistency_report import reading as consistency_reading
from evalid.adapters.markdown_drift_report import reading as drift_reading
from evalid.adapters.markdown_interaction_report import readings as interaction_readings
from evalid.adapters.markdown_means_report import reading as means_reading
from evalid.adapters.markdown_repeatability_report import reading as repeatability_reading
from evalid.adapters.markdown_repeated_measures_report import readings as repeated_readings
from evalid.domain.analysis import (
    ClassificationComparisonResult,
    ClassificationSummary,
    ComparisonResult,
)
from evalid.domain.anova import AnovaResult
from evalid.domain.categorical import CategoricalResult
from evalid.domain.consistency import ConsistencyResult
from evalid.domain.drift import DriftResult
from evalid.domain.gate import GateOutcome
from evalid.domain.holdout import HoldoutResult
from evalid.domain.interaction import InteractionResult
from evalid.domain.interpretation import PlainLanguage
from evalid.domain.means import MeanResult
from evalid.domain.repeatability import RepeatabilityResult
from evalid.domain.results_table import RepeatedResult

SCHEMA = "evalid.result.v2"
READABLE_SCHEMAS = ("evalid.result.v1", SCHEMA)
"""Saved results a badge or comment can be made from. v1 had no `equivalent` verdict and no
`warnings`, and is otherwise the same (DR-0062)."""

VERDICT_WORDS = {
    "improved": "improved",
    "equivalent": "equivalent",
    "non_inferior": "not_worse",
    "regressed": "worse",
    "inconclusive": "inconclusive",
    "borderline": "inconclusive",
}
"""The user-facing verdict words, from the domain's decision and reading values."""


def to_jsonable(value: object) -> Any:
    """Convert a domain value to strict-JSON types; non-finite numbers become null."""
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Enum):
        return to_jsonable(value.value)
    if isinstance(value, PurePath):
        return str(value)
    if isinstance(value, datetime.date):
        return value.isoformat()
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: to_jsonable(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Mapping):
        items = cast(Mapping[object, object], value).items()
        return {_key(key): to_jsonable(item) for key, item in items}
    if isinstance(value, list | tuple | set | frozenset):
        return [to_jsonable(item) for item in cast(Iterable[object], value)]
    raise TypeError(f"Cannot convert {type(value).__name__} to JSON.")


def _key(key: object) -> str:
    if isinstance(key, tuple):
        return "|".join(str(part) for part in cast(tuple[object, ...], key))
    return str(key)


def readings_for(result: object) -> list[PlainLanguage]:
    """The plain-language readings the result's Markdown report opens with, if any."""
    if isinstance(result, MeanResult):
        return [means_reading(result)]
    if isinstance(result, AnovaResult):
        return [anova_reading(result, 1 - result.setup.confidence_level)]
    if isinstance(result, CategoricalResult):
        return [categorical_reading(result, 1 - result.setup.confidence_level)]
    if isinstance(result, RepeatedResult):
        return repeated_readings(result, 1 - result.setup.confidence_level)
    if isinstance(result, InteractionResult):
        return interaction_readings(result, 1 - result.setup.confidence_level)
    if isinstance(result, ClassificationComparisonResult):
        return [comparison_reading(result)]
    if isinstance(result, ClassificationSummary):
        return [summary_reading(result)]
    if isinstance(result, RepeatabilityResult):
        return [repeatability_reading(result)]
    if isinstance(result, DriftResult):
        return [drift_reading(result)]
    if isinstance(result, ConsistencyResult):
        return [consistency_reading(result)]
    return []


def verdict_for(result: object, readings: list[PlainLanguage]) -> str | None:
    """One of the verdict words for a directional comparison, otherwise None.

    A margin decision wins (`compare`, `gate`, `classification compare`). Otherwise only a
    two-condition comparison with a declared better direction gets a word, from its single
    reading. Omnibus tests (`anova`, `categorical`), descriptive reports and comparisons with
    no declared direction always give None, whatever the data, so each word means the same
    thing in every command."""
    if isinstance(result, GateOutcome):
        result = result.result
    if isinstance(result, HoldoutResult):  # an attempt is not a verdict (DR-0052)
        return _holdout_verdict(result) if result.phase == "verdict" else None
    if isinstance(result, ComparisonResult | ClassificationComparisonResult):
        return VERDICT_WORDS[result.decision.verdict]
    directional = (
        isinstance(result, MeanResult | RepeatedResult) and result.setup.better is not None
    )
    if directional and len(readings) == 1:
        return VERDICT_WORDS.get(readings[0].verdict)
    return None


def warnings_for(result: object) -> list[str]:
    """What the result's report warns of, in one place for every command that has warnings."""
    if isinstance(result, GateOutcome):
        return list(result.reasons) if result.status == "warning" else []
    found: object = getattr(result, "warnings", ())
    return [str(item) for item in cast(Iterable[object], found)]


def envelope(command: str, version: str, exit_code: int, result: object) -> dict[str, Any]:
    """The `evalid.result.v2` envelope for a command that produced a result."""
    readings = readings_for(result)
    return {
        "schema": SCHEMA,
        "evalid_version": version,
        "command": command,
        "exit_code": exit_code,
        "verdict": verdict_for(result, readings),
        "warnings": warnings_for(result),
        "readings": [
            {
                "reading": item.verdict,
                "headline": item.headline,
                "means": item.means,
                "does_not_mean": item.does_not_mean,
            }
            for item in readings
        ],
        "result": to_jsonable(result),
    }


def error_envelope(
    command: str, version: str, exit_code: int, kind: str, message: str
) -> dict[str, Any]:
    """The envelope for a command that was refused or failed: no verdict and no result."""
    return {
        "schema": SCHEMA,
        "evalid_version": version,
        "command": command,
        "exit_code": exit_code,
        "verdict": None,
        "warnings": [],
        "readings": [],
        "error": {"kind": kind, "message": message},
    }


def render(data: Mapping[str, Any], *, ascii_only: bool) -> str:
    """Strict JSON text. `ascii_only` escapes every non-ASCII character, for a console or pipe
    whose encoding is unknown (on Windows it may be cp1252, which cannot hold η² or −)."""
    return json.dumps(data, ensure_ascii=ascii_only, allow_nan=False, indent=2) + "\n"


def is_result_file(text: str) -> bool:
    """Whether `text` is an envelope this tool wrote, so may be replaced by a newer one."""
    try:
        data: object = json.loads(text)
    except json.JSONDecodeError:
        return False
    return (
        isinstance(data, dict) and cast(dict[str, object], data).get("schema") in READABLE_SCHEMAS
    )


def _holdout_verdict(result: HoldoutResult) -> str:
    """The best candidate's word: improved if any candidate is, then equivalent, then
    not_worse, and worse only if every candidate is worse (DR-0053)."""
    words = {VERDICT_WORDS[c.comparison.decision.verdict] for c in result.candidates}
    for word in ("improved", "equivalent", "not_worse", "inconclusive"):
        if word in words:
            return word
    return "worse"
