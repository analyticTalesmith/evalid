"""Adapter for the pinned Promptfoo JSON v3 export format."""

import hashlib
import json
import re
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import cast

from evalid.domain.classification import (
    ClassificationCase,
    ClassificationRun,
    ClassificationStatus,
)
from evalid.domain.disparity import SubgroupCase, SubgroupRun
from evalid.domain.eval_kinds import KindDeclaration, fields_for
from evalid.domain.evaluation import (
    CaseResult,
    Definition,
    EvaluationRun,
    NamedCheck,
    ResultStatus,
)
from evalid.domain.fairness import CounterfactualRun, VariantCase
from evalid.domain.labels import MAX_LABEL, label_shaped
from evalid.domain.means import Measurement, MeasurementData, PromptfooMetric
from evalid.domain.results_table import (
    Observation,
    OutcomeKind,
    ResultsTable,
    RunSource,
    check_undeclared,
)
from evalid.domain.thresholds import ScoredCase, ScoredRun

JsonObject = dict[str, object]
METRIC_FIELDS = {"score": "score", "latency": "latencyMs", "cost": "cost"}


class PromptfooJsonReader:
    def read(self, source: Path) -> EvaluationRun:
        document, rows = _read_promptfoo_document(source)
        cases = tuple(self._read_case(row, index) for index, row in enumerate(rows))
        _require_repeats_share_prompt_and_provider(rows, cases)

        eval_id = document.get("evalId")
        return EvaluationRun(
            label=source.stem,
            eval_id=eval_id if isinstance(eval_id, str) else None,
            cases=cases,
            models=_models(rows),
            models_sha256=models_hash(
                {m for item in rows if (m := _recorded_model(_as_object(item) or {})) is not None}
            ),
            stopped_at_http_status=_stopping_status(rows),
            setup=_setup(rows),
            run_at=_string((_as_object(document.get("results")) or {}).get("timestamp")),
        )

    def _read_case(self, raw_row: object, row_index: int) -> CaseResult:
        row = _require_row(raw_row, row_index)
        case_id, metadata = _read_case_metadata(row, row_index)
        status = _read_result_status(row, row_index)
        score = row.get("score")
        if score is not None and (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not isfinite(float(score))
        ):
            raise ValueError(f"Promptfoo result row {row_index} score must be a finite number.")

        return CaseResult(
            case_id=case_id.strip(),
            status=status,
            score=float(score) if score is not None else None,
            tags=_read_tags(metadata, row_index),
            definition=_definition(row),
            cached=_is_cached(row),
            latency_ms=_metric_value(row, status, "latency"),
            cost=_metric_value(row, status, "cost"),
            checks=_checks(row),
        )


# `providerOutput` is a fixed answer that Promptfoo grades instead of calling the model.
_DEFINITION_FIELDS = ("vars", "assert", "threshold", "options", "providerOutput")
_FILE_REFERENCE = re.compile(r"\Afile://(?:.*[/\\])?([^/\\]+)\Z", re.DOTALL)


def _definition(row: JsonObject) -> Definition:
    """A hash of what the test asks and how it is checked. The text itself is never kept
    (DR-0002, DR-0056). A test with no assertions is hashed too, so deleting them shows."""
    test = _as_object(row.get("testCase")) or {}
    content = {
        name: test[name] for name in _DEFINITION_FIELDS if test.get(name) not in (None, {}, [])
    }
    names_only, reads_files = _without_folders(content)
    text = json.dumps(names_only, sort_keys=True)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return Definition((("promptfoo", digest),), reads_files)


# Promptfoo gives up on the whole run at these, writes the rows it has, and exits with the
# same code as for failing tests (checked in Promptfoo 0.127.0).
_STOPPING_STATUSES = (401, 403, 404, 501)


def _stopping_status(rows: list[object]) -> int | None:
    for row in rows:
        found: object = row
        for name in ("response", "metadata", "http"):
            found = (_as_object(found) or {}).get(name)
        status = (_as_object(found) or {}).get("status")
        if isinstance(status, int) and status in _STOPPING_STATUSES:
            return status
    return None


def _without_folders(value: object) -> tuple[object, bool]:
    """The value with each `file://` reference cut to its file name, and whether it had any.
    Promptfoo exports absolute paths, which differ between a laptop and a CI runner."""
    if isinstance(value, str):
        found = _FILE_REFERENCE.match(value)
        return (value, False) if found is None else (f"file://{found.group(1)}", True)
    if isinstance(value, dict):
        fields = {k: _without_folders(v) for k, v in cast(JsonObject, value).items()}
        return {k: v for k, (v, _) in fields.items()}, any(hit for _, hit in fields.values())
    if isinstance(value, list):
        items = [_without_folders(item) for item in cast(list[object], value)]
        return [item for item, _ in items], any(hit for _, hit in items)
    return value, False


def _is_cached(row: JsonObject) -> bool:
    response = _as_object(row.get("response"))
    return response is not None and response.get("cached") is True


def _checks(row: JsonObject) -> tuple[NamedCheck, ...]:
    """The test's named checks and their results (DR-0059). Names come from the test, never
    from the results, where one could be filled in with case text. Left out: a name with a
    template, a group's own name, whose result Promptfoo doesn't name, and a check of weight
    0, which Promptfoo exports as passed whatever it found."""
    expected: dict[str, int] = {}
    pending = [_as_object(row.get("testCase")) or {}]
    while pending:
        for item in _list(pending.pop().get("assert")):
            check = _as_object(item) or {}
            if check.get("type") == "assert-set":
                pending.append(check)
                continue
            name = label_shaped(_string(check.get("metric")) or "")
            if name is not None and "{{" not in name and check.get("weight") != 0:
                expected[name] = expected.get(name, 0) + 1
    grading = _as_object(row.get("gradingResult")) or {}
    top = [_as_object(item) or {} for item in _list(grading.get("componentResults"))]
    inner = [_as_object(i) or {} for item in top for i in _list(item.get("componentResults"))]
    # A group's results are exported inside it and again beside it, so take the fuller list.
    beside, inside = _results_by_name(top), _results_by_name(inner)
    checks: list[NamedCheck] = []
    for name, count in sorted(expected.items()):
        results = max(beside.get(name, []), inside.get(name, []), key=len)
        passed = None if len(results) < count else True
        checks.append(NamedCheck(name, False if False in results else passed))
    return tuple(checks)


def _results_by_name(components: list[JsonObject]) -> dict[str, list[bool]]:
    found: dict[str, list[bool]] = {}
    for component in components:
        check = _as_object(component.get("assertion")) or {}
        name = label_shaped(_string(check.get("metric")) or "")
        if name is not None and check.get("weight") != 0:
            found.setdefault(name, []).append(component.get("pass") is True)
    return found


def _list(value: object) -> list[object]:
    return cast(list[object], value) if isinstance(value, list) else []


def _recorded_model(row: JsonObject) -> str | None:
    """The model the provider says answered, in `response.metadata.model`. A project's own
    provider can choose the model, and then its id and label don't show it (DR-0059)."""
    response = _as_object(row.get("response")) or {}
    return _string((_as_object(response.get("metadata")) or {}).get("model"))


def _models(rows: list[object]) -> tuple[str, ...]:
    """The models that ran, by names fit to show: the recorded model, or else the provider."""
    by_provider: dict[str, set[str]] = {}
    for item in rows:
        row = _as_object(item) or {}
        recorded = by_provider.setdefault(_model_name(row), set())
        model = safe_model_name(_recorded_model(row))
        if model is not None:
            recorded.add(model)
    # Rows with an error record no model, so they only count when no row of theirs does.
    return tuple(sorted({m for name, found in by_provider.items() for m in found or {name}}))


def models_hash(models: set[str]) -> str | None:
    """A hash of the models' names, or None if there are none."""
    if not models:
        return None
    return hashlib.sha256(json.dumps(sorted(models)).encode("utf-8")).hexdigest()


def _setup(rows: list[object]) -> str:
    """A hash of each row's provider, by its raw id as well as its label, prompt and recorded
    model. Only the hash is kept, since a name may hold a path or a credential (DR-0050,
    DR-0058)."""
    found: dict[str, set[str]] = {}
    for item in rows:
        row = _as_object(item) or {}
        provider = _as_object(row.get("provider"))
        name = (
            row.get("provider") if provider is None else [provider.get("id"), provider.get("label")]
        )
        key = json.dumps([_without_folders(name)[0], row.get("promptId")], sort_keys=True)
        models = found.setdefault(key, set())
        if (model := _recorded_model(row)) is not None:  # An error row records none.
            models.add(model)
    # Only the key when there is no recorded model, so that series from before models were
    # read keep their hash.
    text = json.dumps(
        [[key, *sorted(models)] if models else key for key, models in sorted(found.items())]
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _model_name(row: JsonObject) -> str:
    """The provider's label or id, if it is fit to show (DR-0050)."""
    provider = row.get("provider")
    found = _as_object(provider)
    label = _string(found.get("label")) if found is not None else None
    raw_id = _string(found.get("id")) if found is not None else _string(provider)
    shown = label_shaped(label) if label is not None and label != raw_id else None
    return shown or safe_provider_id(raw_id) or "a provider with no label"


class PromptfooMetricReader:
    """One metric per case from a baseline and a candidate export, for a paired comparison
    (DR-0029). Groups are "baseline" and "candidate"; the unit is the case."""

    _FIELDS = METRIC_FIELDS
    _NAMES = {"score": "score", "latency": "latency (ms)", "cost": "cost"}

    def read(self, baseline: Path, candidate: Path, metric: PromptfooMetric) -> MeasurementData:
        measurements: list[Measurement] = []
        left_out: dict[str, int] = {}
        for group, source in (("baseline", baseline), ("candidate", candidate)):
            values, dropped = self.read_side(source, group, metric)
            measurements += values
            for reason, count in dropped.items():
                left_out[reason] = left_out.get(reason, 0) + count
        return MeasurementData(
            f"{baseline.stem} vs {candidate.stem}",
            self._NAMES[metric],
            tuple(measurements),
            tuple(left_out.items()),
        )

    def read_side(
        self, source: Path, group: str, metric: PromptfooMetric
    ) -> tuple[list[Measurement], dict[str, int]]:
        """One export's values of the metric, and the rows left out by reason."""
        measurements: list[Measurement] = []
        left_out: dict[str, int] = {}
        _, rows = _read_promptfoo_document(source)
        cases = tuple(
            CaseResult(
                _read_case_metadata(_require_row(row, index), index)[0],
                _read_result_status(_require_row(row, index), index),
                None,
            )
            for index, row in enumerate(rows)
        )
        _require_repeats_share_prompt_and_provider(rows, cases)
        usable = 0
        for index, case in enumerate(cases):
            row = _require_row(rows[index], index)
            reason = self._reason_left_out(row, case, metric)
            if reason is not None:
                left_out[reason] = left_out.get(reason, 0) + 1
                continue
            value = cast(float, row[self._FIELDS[metric]])
            measurements.append(Measurement(case.case_id, group, float(value)))
            usable += 1
        if not usable:
            raise ValueError(
                f"No row in the {group} export ({source.name}) has a usable {metric}: "
                f"{len(cases)} row(s), each an error, cached or without a {metric} "
                f"(`{self._FIELDS[metric]}`)."
            )
        return measurements, left_out

    def _reason_left_out(
        self, row: JsonObject, case: CaseResult, metric: PromptfooMetric
    ) -> str | None:
        return _metric_left_out(row, case.status, metric)


def _metric_left_out(row: JsonObject, status: ResultStatus, metric: PromptfooMetric) -> str | None:
    """Why a row has no usable value of the metric, or None when it has one."""
    if status == "error":
        return "error rows"
    value = row.get(METRIC_FIELDS[metric])
    if (
        value is None
        or isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(float(value))
    ):
        return f"rows without a {metric}"
    if metric != "score" and _is_cached(row):
        return "cached responses"
    return None


def _metric_value(row: JsonObject, status: ResultStatus, metric: PromptfooMetric) -> float | None:
    """The row's value for the gate's limits, or None when it wasn't measured."""
    try:
        if _metric_left_out(row, status, metric) is not None:
            return None
    except OverflowError:  # An integer too large for a float.
        return None
    value = float(cast(float, row[METRIC_FIELDS[metric]]))
    # Promptfoo exports 0 for a model it has no price for. A real zero is in the response too.
    if (
        metric == "cost"
        and value == 0
        and (_as_object(row.get("response")) or {}).get("cost") is None
    ):
        return None
    return value


ROW_FACTORS = ("provider", "prompt")


class PromptfooResultsReader:
    """Promptfoo exports as a long-format results table (DR-0034).

    `provider` and `prompt` are factors read from rows; each file may be one level of a
    factor named by `file_factor`. A prompt is named by its index, never its text. Rows that
    repeat a case under one provider and prompt within one file are runs (promptfoo
    --repeat); the same case and condition in two files is refused, not averaged.
    """

    def read(
        self,
        files: tuple[tuple[str | None, Path], ...],
        file_factor: str | None,
        factors: tuple[str, ...],
        outcome: OutcomeKind,
        metric: PromptfooMetric | None,
    ) -> ResultsTable:
        _check_files(files, file_factor)
        known = (*ROW_FACTORS, *((file_factor,) if file_factor is not None else ()))
        unknown = [name for name in factors if name not in known]
        if unknown:
            raise ValueError(
                f"Factor {unknown[0]!r} is not in a Promptfoo export: its factors are provider "
                "and prompt, and the --file-factor if given."
            )
        if outcome == "number" and metric is None:
            raise ValueError("A number outcome from Promptfoo needs --metric score|latency|cost.")
        rows: list[tuple[int, str, dict[str, str], float]] = []
        left_out: dict[str, int] = {}
        sources: list[RunSource] = []
        documents = [_read_promptfoo_document(source) for _, source in files]
        prompts = _prompt_numbers([raw_rows for _, raw_rows in documents])
        if prompts is None and len(files) > 1 and "prompt" in factors:
            raise ValueError(
                "These exports do not record each row's promptId, so a prompt cannot be "
                "matched across files. Export them with a Promptfoo version that records "
                "promptId, or compare one file at a time."
            )
        for file_index, ((level, source), (document, raw_rows)) in enumerate(
            zip(files, documents, strict=True)
        ):
            numbers = prompts if prompts is not None else _prompt_numbers([raw_rows])
            counts: dict[str, list[int]] = {}
            ids: dict[str, tuple[str | None, str | None]] = {}
            pairs: dict[tuple[str, str], set[object]] = {}
            for index, raw_row in enumerate(raw_rows):
                row = _require_row(raw_row, index)
                case_id = _read_case_metadata(row, index)[0]
                status = _read_result_status(row, index)
                levels = _row_levels(row, index, numbers)
                pairs.setdefault((levels["provider"], levels["prompt"]), set()).add(
                    row.get("promptIdx")
                )
                count = counts.setdefault(levels["provider"], [0, 0])
                count[0] += 1
                count[1] += _is_cached(row)
                provider_object = _as_object(row.get("provider"))
                ids[levels["provider"]] = (
                    (_string(provider_object.get("id")), _string(provider_object.get("label")))
                    if provider_object is not None
                    else (None, None)
                )
                if file_factor is not None and level is not None:
                    levels[file_factor] = level
                if outcome == "pass-fail":
                    if status == "error":
                        left_out["error rows"] = left_out.get("error rows", 0) + 1
                        continue
                    value = 1.0 if status == "pass" else 0.0
                else:
                    assert metric is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
                    reason = _metric_left_out(row, status, metric)
                    if reason is not None:
                        left_out[reason] = left_out.get(reason, 0) + 1
                        continue
                    value = float(cast(float, row[METRIC_FIELDS[metric]]))
                rows.append((file_index, case_id, levels, value))
            _require_distinct_conditions(pairs, numbers is not None, source)
            sources.extend(_run_sources(document, source, counts, ids))
        if not rows:
            raise ValueError("No Promptfoo row has a usable outcome.")
        label = " vs ".join(source.stem for _, source in files)
        for name in known:
            if name not in factors:
                check_undeclared(
                    name,
                    [(case, tuple(lv[f] for f in factors), lv[name]) for _, case, lv, _ in rows],
                    label,
                )
        return ResultsTable(
            label,
            factors,
            outcome,
            "pass rate" if outcome == "pass-fail" else _METRIC_NAMES[metric or "score"],
            _number_runs(rows, factors),
            tuple(left_out.items()),
            tuple(sources),
        )


_SAFE_PROVIDER_ID = re.compile(
    r"[a-z][a-z0-9_-]{0,39}((:[A-Za-z0-9_.+-]+)+(/[A-Za-z0-9_.+-]+)?(:[A-Za-z0-9_.+-]+)*)?"
)
_LOCAL_CODE_PREFIXES = (
    "file:", "exec:", "python:", "golang:", "ruby:", "http:", "https:", "ws:", "wss:",
    "javascript:", "js:", "script:", "package:",
)  # fmt: skip
_FILE_EXTENSION = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,4}$")
_KEY_LIKE = re.compile(
    r"(^|[:/_-])(sk-|AKIA|ASIA|AIza|ghp_|gho_|github_pat_|glpat-|xox[abps]-|hf_[A-Za-z0-9]{8})"
    r"|[A-Za-z0-9]{24,}"
)
_DRIVE_OR_HOST = re.compile(r"[a-z]:[^:]*/|[^:]+:\d+(/|:|$)")
"""A one-letter prefix before a path (c:Users/x), or a host and port (localhost:11434)."""
_NOT_A_MODEL = (*_LOCAL_CODE_PREFIXES, "arn:", "home/", "users/")
_IP_ADDRESS = re.compile(r"\d+\.\d+\.\d+\.\d+")
_SIZE_OR_REVISION = re.compile(r"[A-Za-z][A-Za-z0-9_.+-]*:(?!(80|443)$)\d{1,3}")
_VERSION = re.compile(r"\d+\.\d+\.\d+[0-9A-Za-z.+-]{0,40}")
_TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,9})?)?(Z|[+-]\d\d:\d\d)?")


def _string(value: object) -> str | None:
    return value if isinstance(value, str) else None


def safe_provider_id(value: str | None) -> str | None:
    """A provider id fit to show, such as `ollama:chat:phi4-mini`, or None for anything that
    may be a path, URL, command, user name or credential (DR-0050)."""
    if value is None or len(value) > 200 or not _SAFE_PROVIDER_ID.fullmatch(value):
        return None
    if value.lower().startswith(_LOCAL_CODE_PREFIXES) or _KEY_LIKE.search(value) or ".." in value:
        return None
    if _DRIVE_OR_HOST.match(value):
        return None
    parts = re.split(r"[:/]", value)
    return None if any(_FILE_EXTENSION.search(part) for part in parts) else value


def safe_model_name(value: str | None) -> str | None:
    """A model's name fit to show, such as `llama3.1:8b` or `openai/gpt-oss-20b`, or None for
    anything that may be a path, URL or credential (DR-0050, DR-0059)."""
    if value is None or value.lower().startswith(_NOT_A_MODEL):
        return None
    if _IP_ADDRESS.match(value):
        return None
    if _SIZE_OR_REVISION.fullmatch(value):  # `llama3:70` is not a host and port.
        name = value.rpartition(":")[0]
        return value if safe_provider_id("model:" + name) else None
    if _DRIVE_OR_HOST.match(value):
        return None
    return value if safe_provider_id("model:" + value.replace("/", ":", 1)) else None


def _run_sources(
    document: JsonObject,
    source: Path,
    counts: dict[str, list[int]],
    ids: dict[str, tuple[str | None, str | None]],
) -> list[RunSource]:
    """One record per provider in one export: its id, temperature and seed (never the rest
    of its settings), the Promptfoo version, the run time and the cached responses."""
    settings: list[tuple[str, str | None, JsonObject]] = []
    config = _as_object(document.get("config"))
    providers = config.get("providers") if config is not None else None
    entries = cast(list[object], providers) if isinstance(providers, list) else []
    for entry in entries:
        provider = _as_object(entry)
        if provider is None:
            continue
        provider_id = _string(provider.get("id"))
        options = _as_object(provider.get("config"))
        if provider_id is not None and options is not None:
            settings.append((provider_id, _string(provider.get("label")), options))
    metadata = _as_object(document.get("metadata"))
    version = _string(metadata.get("promptfooVersion")) if metadata is not None else None
    results = _as_object(document.get("results"))
    timestamp = _string(results.get("timestamp")) if results is not None else None
    records: list[RunSource] = []
    for name, (total, cached) in counts.items():
        raw_id, label = ids.get(name, (None, None))
        same_id = [(found, options) for found_id, found, options in settings if found_id == raw_id]
        # A labeled row matches the entry with its label; else an entry with no label.
        labeled = [options for found, options in same_id if label is not None and found == label]
        matches = labeled or [options for found, options in same_id if found is None]
        options = matches[0] if len(matches) == 1 else {}  # ambiguous: record nothing
        temperature = options.get("temperature")
        seed = options.get("seed")
        records.append(
            RunSource(
                source.stem,
                name,
                safe_provider_id(raw_id),
                float(temperature)
                if isinstance(temperature, int | float)
                and not isinstance(temperature, bool)
                and isfinite(temperature)
                else None,
                seed if isinstance(seed, int) and not isinstance(seed, bool) else None,
                version if version is not None and _VERSION.fullmatch(version) else None,
                timestamp if timestamp is not None and _TIMESTAMP.fullmatch(timestamp) else None,
                total,
                cached,
            )
        )
    return records


def _check_files(files: tuple[tuple[str | None, Path], ...], file_factor: str | None) -> None:
    named = [level for level, _ in files if level is not None]
    if file_factor is None:
        if len(files) > 1 or named:
            raise ValueError(
                "Several Promptfoo exports, or a LEVEL=PATH, are levels of one factor: name "
                "the factor with --file-factor and give each file as LEVEL=PATH."
            )
        return
    if file_factor in ROW_FACTORS:
        raise ValueError(
            f"--file-factor {file_factor!r} is a factor read from rows; choose another name."
        )
    if len(named) != len(files) or len(files) < 2:
        raise ValueError(
            f"--file-factor {file_factor} needs two or more exports, each given as LEVEL=PATH."
        )
    repeated = sorted({level for level in named if named.count(level) > 1})
    if repeated:
        raise ValueError(f"Level {repeated[0]!r} names more than one export.")


def _number_runs(
    rows: list[tuple[int, str, dict[str, str], float]], factors: tuple[str, ...]
) -> tuple[Observation, ...]:
    """Number repeats within one file and one provider and prompt; refuse a case and
    condition met in two files."""
    files_seen: dict[tuple[str, tuple[str, ...]], int] = {}
    runs: dict[tuple[int, str, tuple[str, ...]], int] = {}
    observations: list[Observation] = []
    for file_index, case_id, levels, value in rows:
        condition = tuple(levels[name] for name in factors)
        first = files_seen.setdefault((case_id, condition), file_index)
        if first != file_index:
            raise ValueError(
                f"Case {case_id!r} under {' / '.join(condition) or 'the one condition'} is in "
                "two exports. Results from different files are never averaged as runs: declare "
                "the factor the files differ on with --file-factor and --factor (DR-0034)."
            )
        origin = (file_index, case_id, tuple(levels[name] for name in ROW_FACTORS))
        runs[origin] = runs.get(origin, 0) + 1
        observations.append(Observation(case_id, condition, str(runs[origin]), value))
    return tuple(observations)


_METRIC_NAMES = {"score": "score", "latency": "latency (ms)", "cost": "cost"}


def _require_distinct_conditions(
    pairs: dict[tuple[str, str], set[object]], by_prompt_id: bool, source: Path
) -> None:
    """Refuse an export whose provider and prompt names don't tell its conditions apart.

    Promptfoo gives each prompt and provider pair its own promptIdx, and the rows of
    `--repeat` share it. So one provider and prompt name over two promptIdx values is two
    providers (or two prompts) with one name, which would be averaged as runs (DR-0034)."""
    providers = {provider for provider, _ in pairs}
    if not by_prompt_id and len(providers) > 1:
        raise ValueError(
            f"{source.name} has several providers but not every row records its promptId, "
            "so its prompts cannot be matched across providers. Export it with a Promptfoo "
            "version that records promptId."
        )
    for (provider, prompt), indexes in pairs.items():
        if len(indexes) > 1:
            raise ValueError(
                f"In {source.name}, two providers or two prompts share the name {provider!r}, "
                f"{prompt}. Give each provider and each prompt its own label in the Promptfoo "
                "config."
            )


def _prompt_numbers(files: list[list[object]]) -> dict[str, int] | None:
    """Number each distinct prompt once across all files, by its promptId, in file order
    and then promptIdx order, so a prompt keeps its number in every file however each file
    orders its prompts. Promptfoo's promptIdx counts prompt and provider pairs, so with two
    providers prompt 1 is promptIdx 0 on one and 2 on the other. None when a row has no
    promptId."""
    found: list[tuple[int, int, str]] = []
    for file_index, raw_rows in enumerate(files):
        for raw_row in raw_rows:
            row = _as_object(raw_row)
            prompt_id = row.get("promptId") if row is not None else None
            index = row.get("promptIdx") if row is not None else None
            if not isinstance(prompt_id, str) or not prompt_id or not isinstance(index, int):
                return None
            found.append((file_index, index, prompt_id))
    numbers: dict[str, int] = {}
    for _, _, prompt_id in sorted(found):
        numbers.setdefault(prompt_id, len(numbers) + 1)
    return numbers


def _row_levels(row: JsonObject, row_index: int, prompts: dict[str, int] | None) -> dict[str, str]:
    """The provider (label, else a safe id) and prompt (numbered by promptId, else by
    promptIdx) of a row; both must be present, so that rows of different tests are never
    taken for runs of one."""
    provider = row.get("provider")
    name = None
    raw_id: str | None = None
    if isinstance(provider, str):
        raw_id = provider.strip()
    elif (provider_object := _as_object(provider)) is not None:
        label = provider_object.get("label")
        if isinstance(label, str) and label.strip():
            name = label.strip()
        elif isinstance(identifier := provider_object.get("id"), str):
            raw_id = identifier.strip()
    if name is None and raw_id:
        name = safe_provider_id(raw_id)
        if name is None:
            raise ValueError(
                f"Promptfoo result row {row_index}'s provider has no label, and its id may be "
                "a path, URL, command or credential, which Evalid does not show. Give the "
                "provider a label in the Promptfoo config."
            )
    index = row.get("promptIdx")
    if not name or not isinstance(index, int) or isinstance(index, bool):
        raise ValueError(
            f"Promptfoo result row {row_index} does not record its provider and promptIdx; "
            "both are needed to tell conditions and runs apart."
        )
    number = prompts[cast(str, row["promptId"])] if prompts is not None else index + 1
    return {"provider": name, "prompt": f"prompt {number}"}


class PromptfooCounterfactualReader:
    """Read variant rows labelled with base_case_id, attribute and variant (DR-0008)."""

    def read(self, source: Path, attribute: str | None) -> CounterfactualRun:
        _, rows = _read_promptfoo_document(source)
        labelled = [self._read_case(row, index) for index, row in enumerate(rows)]
        attributes = sorted({case_attribute for case_attribute, _ in labelled})
        if attribute is None:
            if len(attributes) > 1:
                raise ValueError(
                    "The export varies several attributes: "
                    f"{', '.join(repr(name) for name in attributes)}. Choose one with "
                    "--attribute."
                )
            attribute = attributes[0]
        elif attribute not in attributes:
            raise ValueError(
                f"Attribute {attribute!r} is not in the export. Attributes: "
                f"{', '.join(repr(name) for name in attributes)}."
            )
        cases = tuple(case for case_attribute, case in labelled if case_attribute == attribute)
        seen: set[tuple[str, str]] = set()
        for case in cases:
            key = (case.base_case_id, case.variant)
            if key in seen:
                raise ValueError(
                    f"Base case {case.base_case_id!r} has variant {case.variant!r} more than "
                    "once. Repeated runs per variant are not supported yet."
                )
            seen.add(key)
        return CounterfactualRun(
            label=source.stem,
            attribute=attribute,
            cases=cases,
            other_attributes=tuple(name for name in attributes if name != attribute),
        )

    def _read_case(self, raw_row: object, row_index: int) -> tuple[str, VariantCase]:
        row = _require_row(raw_row, row_index)
        _, metadata = _read_case_metadata(row, row_index)
        labels: dict[str, str] = {}
        for key in ("base_case_id", "attribute", "variant"):
            value = metadata.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"Promptfoo result row {row_index} has no metadata.{key}. Counterfactual "
                    "rows need base_case_id, attribute and variant labels."
                )
            labels[key] = _read_label(value, key, row_index)
        case = VariantCase(
            base_case_id=labels["base_case_id"],
            variant=labels["variant"],
            status=_read_result_status(row, row_index),
        )
        return labels["attribute"], case


RESERVED_METADATA_KEYS = frozenset(
    {
        "case_id",
        "tags",
        "base_case_id",
        "attribute",
        "variant",
        "actual_label",
        "eval_kind",
        "error_cost_profile",
    }
)


class PromptfooSubgroupReader:
    """Read the subgroup label from the metadata key the user names (DR-0009)."""

    def read(self, source: Path, attribute: str) -> SubgroupRun:
        if attribute in RESERVED_METADATA_KEYS:
            raise ValueError(
                f"metadata.{attribute} is reserved by the platform and cannot be a subgroup "
                "attribute. Store the subgroup under its own key, such as metadata.region."
            )
        _, rows = _read_promptfoo_document(source)
        cases = tuple(self._read_case(row, index, attribute) for index, row in enumerate(rows))
        if all(case.subgroup is None for case in cases):
            raise ValueError(
                f"No case has metadata.{attribute}. Add the subgroup label to each test's "
                "metadata under that key."
            )
        seen: set[str] = set()
        for case in cases:
            if case.case_id in seen:
                raise ValueError(
                    f"Case {case.case_id!r} appears more than once. Subgroup analysis "
                    "expects one run per case."
                )
            seen.add(case.case_id)
        return SubgroupRun(label=source.stem, attribute=attribute, cases=cases)

    def _read_case(self, raw_row: object, row_index: int, attribute: str) -> SubgroupCase:
        row = _require_row(raw_row, row_index)
        case_id, metadata = _read_case_metadata(row, row_index)
        value = metadata.get(attribute)
        subgroup = None
        if value is not None:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"Promptfoo result row {row_index} metadata.{attribute} must be a "
                    "non-empty text label."
                )
            subgroup = _read_label(value, attribute, row_index)
        return SubgroupCase(
            case_id=case_id, subgroup=subgroup, status=_read_result_status(row, row_index)
        )


class PromptfooScoredReader:
    """Read reference labels and the classifier's numeric score (DR-0010).

    Only the parsed number is kept; any other output becomes an unusable score.
    """

    def read(self, source: Path, positive_label: str) -> ScoredRun:
        _, rows = _read_promptfoo_document(source)
        read = [self._read_case(row, index) for index, row in enumerate(rows)]
        labels = sorted({label for label, _, _ in read})
        if positive_label not in labels:
            raise ValueError(
                f"Positive class {positive_label!r} is not a reference label in {source.name}. "
                f"Reference labels: {', '.join(repr(label) for label in labels)}."
            )
        seen: set[str] = set()
        cases: list[ScoredCase] = []
        profiles: set[str] = set()
        for label, profile, case in read:
            if case.case_id in seen:
                raise ValueError(
                    f"Case {case.case_id!r} appears more than once. Threshold analysis expects "
                    "one run per case."
                )
            seen.add(case.case_id)
            if profile is not None:
                profiles.add(profile)
            cases.append(
                ScoredCase(
                    case_id=case.case_id,
                    positive=label == positive_label,
                    score=case.score,
                    status=case.status,
                )
            )
        return ScoredRun(
            label=source.stem,
            positive_label=positive_label,
            cases=tuple(cases),
            declared_profiles=tuple(sorted(profiles)),
        )

    def _read_case(self, raw_row: object, row_index: int) -> tuple[str, str | None, ScoredCase]:
        row = _require_row(raw_row, row_index)
        case_id, metadata = _read_case_metadata(row, row_index)
        actual = metadata.get("actual_label")
        if not isinstance(actual, str) or not actual.strip():
            raise ValueError(
                f"Promptfoo result row {row_index} has no metadata.actual_label. "
                "Add the reference class label to each test's metadata."
            )
        label = _read_label(actual, "reference label", row_index)
        profile_value = metadata.get("error_cost_profile")
        profile = (
            _read_label(profile_value, "error_cost_profile", row_index)
            if isinstance(profile_value, str) and profile_value.strip()
            else None
        )
        status = _read_result_status(row, row_index)
        score = None
        if status != "error":
            response = _as_object(row.get("response"))
            score = _read_score(response.get("output") if response is not None else None)
        case = ScoredCase(
            case_id=case_id,
            positive=False,
            score=score,
            status="error" if status == "error" else "ok",
        )
        return label, profile, case


_SCORE_TEXT = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def _read_score(output: object) -> float | None:
    """A finite number, from a JSON number or plain ASCII decimal text; else unusable.

    Text such as "1_000", "0x10", "inf" or non-ASCII digits is not a score.
    """
    if isinstance(output, bool):
        return None
    try:
        if isinstance(output, (int, float)):
            value = float(output)
        elif isinstance(output, str) and _SCORE_TEXT.fullmatch(output.strip()):
            value = float(output.strip())
        else:
            return None
    except OverflowError:
        return None
    return value if isfinite(value) else None


class PromptfooKindReader:
    """Read each row's declared eval kind, only the metadata that kind needs, and its
    assertion types (DR-0012). No other metadata or assertion values are kept."""

    def read(self, source: Path) -> tuple[KindDeclaration, ...]:
        _, rows = _read_promptfoo_document(source)
        declarations: list[KindDeclaration] = []
        for index, raw_row in enumerate(rows):
            row = _require_row(raw_row, index)
            case_id, metadata = _read_case_metadata(row, index)
            kind = metadata.get("eval_kind")
            needed = fields_for(kind)
            declarations.append(
                KindDeclaration(
                    case_id=case_id,
                    kind=kind,
                    fields=tuple(
                        sorted((key, value) for key, value in metadata.items() if key in needed)
                    ),
                    assertion_types=_assertion_types(row),
                )
            )
        return tuple(declarations)


def _assertion_types(row: JsonObject) -> tuple[str, ...]:
    test_case = _as_object(row.get("testCase"))
    asserts = test_case.get("assert") if test_case is not None else None
    if not isinstance(asserts, list):
        return ()
    types: set[str] = set()
    for item in cast(list[object], asserts):
        assertion = _as_object(item)
        kind = assertion.get("type") if assertion is not None else None
        if isinstance(kind, str):
            types.add(kind)
    return tuple(sorted(types))


class PromptfooClassificationReader:
    """Read explicit reference labels and only the classifier's label output."""

    def read(self, source: Path) -> ClassificationRun:
        document, rows = _read_promptfoo_document(source)
        raw_cases = tuple(self._read_case(row, index) for index, row in enumerate(rows))
        cases = tuple(
            ClassificationCase(
                case_id=case.case_id,
                actual_label=case.actual_label,
                predicted_label=case.predicted_label,
                status=case.status,
            )
            for case in raw_cases
        )
        case_ids = tuple(case.case_id for case in cases)
        if len(set(case_ids)) != len(case_ids):
            raise ValueError("Promptfoo classification export has repeated case_id values.")
        eval_id = document.get("evalId")
        return ClassificationRun(
            label=source.stem,
            eval_id=eval_id if isinstance(eval_id, str) else None,
            cases=cases,
        )

    def _read_case(self, raw_row: object, row_index: int) -> "_RawClassificationCase":
        row = _require_row(raw_row, row_index)
        case_id, metadata = _read_case_metadata(row, row_index)
        actual_label = metadata.get("actual_label")
        if not isinstance(actual_label, str) or not actual_label.strip():
            raise ValueError(
                f"Promptfoo result row {row_index} has no metadata.actual_label. "
                "Add the reference class label to each test's metadata."
            )
        actual_label = _read_label(actual_label, "reference label", row_index)
        status = _read_result_status(row, row_index)
        predicted_label = None
        if status != "error":
            response = _as_object(row.get("response"))
            output = response.get("output") if response is not None else None
            if not isinstance(output, str):
                raise ValueError(
                    f"Promptfoo result row {row_index} has no string response.output. "
                    "Return one class label as text from the classifier."
                )
            predicted_label = label_shaped(output)
        return _RawClassificationCase(
            case_id=case_id,
            actual_label=actual_label,
            predicted_label=predicted_label,
            status="error" if status == "error" else "ok",
        )


@dataclass(frozen=True, slots=True)
class _RawClassificationCase:
    case_id: str
    actual_label: str
    predicted_label: str | None
    status: ClassificationStatus


def _read_promptfoo_document(source: Path) -> tuple[JsonObject, list[object]]:
    try:
        parsed: object = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read Promptfoo JSON export at {source}.") from error
    document = _as_object(parsed)
    if document is None:
        raise ValueError("Expected a Promptfoo JSON export object.")
    result_document = _as_object(document.get("results"))
    if result_document is None or result_document.get("version") != 3:
        raise ValueError("Expected a Promptfoo JSON export with results.version equal to 3.")
    rows = result_document.get("results")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Promptfoo export must contain at least one result row.")
    return document, cast(list[object], rows)


def _read_case_metadata(row: JsonObject, row_index: int) -> tuple[str, JsonObject]:
    test_case = _as_object(row.get("testCase"))
    metadata = _as_object(test_case.get("metadata")) if test_case is not None else None
    if metadata is None:
        metadata = {}
    case_id = metadata.get("case_id")
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError(
            f"Promptfoo result row {row_index} has no metadata.case_id. "
            "Add a stable case_id to each test before comparing runs."
        )
    return _read_label(case_id, "metadata.case_id", row_index), metadata


def _read_result_status(row: JsonObject, row_index: int) -> ResultStatus:
    success = row.get("success")
    if not isinstance(success, bool):
        raise ValueError(f"Promptfoo result row {row_index} has no boolean success value.")
    failure_reason = row.get("failureReason")
    row_error = row.get("error")
    has_error = (
        failure_reason == 2
        or (
            isinstance(failure_reason, str)
            and failure_reason.lower() in {"error", "provider_error", "timeout", "abort"}
        )
        or (bool(row_error) and failure_reason != 1)
    )
    return "error" if has_error else ("pass" if success else "fail")


def _as_object(value: object) -> JsonObject | None:
    """Return a JSON object with string keys, or None for any other value."""
    if not isinstance(value, dict):
        return None
    return cast(JsonObject, value)


def _require_row(value: object, row_index: int) -> JsonObject:
    row = _as_object(value)
    if row is None:
        raise ValueError(f"Promptfoo result row {row_index} is not an object.")
    return row


def _require_repeats_share_prompt_and_provider(
    rows: list[object], cases: tuple[CaseResult, ...]
) -> None:
    """Allow a repeated case_id only for promptfoo --repeat rows of the same test.

    Rows that repeat a case_id must name the same prompt index and provider; rows that
    differ, or that lack those fields, are separate tests sharing an ID by mistake.
    """
    origins: dict[str, set[tuple[object, object]]] = {}
    for row_index, (raw_row, case) in enumerate(zip(rows, cases, strict=True)):
        row = _require_row(raw_row, row_index)
        provider = _as_object(row.get("provider"))
        origin = (row.get("promptIdx"), provider.get("id") if provider is not None else None)
        origins.setdefault(case.case_id, set()).add(origin)
    counts: dict[str, int] = {}
    for case in cases:
        counts[case.case_id] = counts.get(case.case_id, 0) + 1
    for case_id, count in counts.items():
        if count == 1:
            continue
        case_origins = origins[case_id]
        if len(case_origins) != 1 or None in next(iter(case_origins)):
            raise ValueError(
                f"Promptfoo export has repeated case_id values ({case_id!r}) that differ by "
                "prompt or provider, or do not record them, so they are not repeats of one "
                "test. Use one prompt/provider result per case for paired analysis."
            )


def _read_tags(metadata: JsonObject, row_index: int) -> tuple[str, ...]:
    tags = metadata.get("tags")
    if tags is None:
        return ()
    if not isinstance(tags, list):
        raise ValueError(f"Promptfoo result row {row_index} metadata.tags must be a list.")
    values: list[str] = []
    for tag in cast(list[object], tags):
        if not isinstance(tag, str) or not tag.strip():
            raise ValueError(
                f"Promptfoo result row {row_index} metadata.tags must hold non-empty strings."
            )
        values.append(_read_label(tag, "tag", row_index))
    return tuple(values)


def _read_label(value: str, label_kind: str, row_index: int) -> str:
    if not value.strip():
        return ""
    label = label_shaped(value)
    if label is None:
        raise ValueError(
            f"Promptfoo result row {row_index} {label_kind} must be a single-line label "
            f"of at most {MAX_LABEL} printable characters."
        )
    return label
