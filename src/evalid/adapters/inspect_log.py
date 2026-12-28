"""Inspect AI evaluation logs, `.json` and `.eval`, read without the inspect_ai package
(DR-0047).

Only what the statistics need is read: the task, model and eval ID, and each sample's `id`,
`epoch`, `scores` and `error`. From a `.eval` archive only `header.json` and `summaries.json`
are opened, never the per-sample files with the full inputs and outputs. The summaries still
hold shortened inputs and the scorers' answers and explanations; those fields are not read.
"""

import hashlib
import json
import math
import zipfile
import zlib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal, cast

from evalid.adapters.jsonl_cases import describe_value, finite_number
from evalid.adapters.promptfoo_json import models_hash, safe_provider_id
from evalid.domain.evaluation import CaseResult, EvaluationRun
from evalid.domain.labels import MAX_LABEL, label_shaped
from evalid.domain.means import Measurement

JsonObject = dict[str, object]
CONVERT = "inspect log convert {name} --to json --output-dir DIR"
ZSTANDARD = 93
# header.json and summaries.json of a real log are a few MB at most; a larger member is refused
# before it is inflated, so a small archive cannot expand to fill memory.
MAX_MEMBER_BYTES = 256 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class InspectSample:
    case_id: str
    epoch: int
    scores: dict[str, JsonObject]
    errored: bool
    """The sample stopped on an error, so Inspect did not score it. A sample that hit a
    limit is still scored by Inspect, on its state at that point, and its score is used."""


@dataclass(frozen=True, slots=True)
class InspectLog:
    task: str | None
    model: str | None
    eval_id: str | None
    created: str | None
    samples: tuple[InspectSample, ...]

    @property
    def scorers(self) -> tuple[str, ...]:
        return tuple(sorted({name for sample in self.samples for name in sample.scores}))


def is_inspect_document(document: object) -> bool:
    """Whether parsed JSON is an Inspect log rather than a Promptfoo export."""
    if not isinstance(document, dict):
        return False
    keys = cast(JsonObject, document)
    return isinstance(keys.get("eval"), dict) and "status" in keys and "version" in keys


def read_inspect_log(source: Path) -> InspectLog:
    """A finished Inspect log, `.json` or `.eval`. Raises ValueError for anything else."""
    if _is_zip(source):
        header, samples = _read_archive(source)
    else:
        header = _load(source.read_bytes(), source.name)
        samples = header.get("samples")
    status = header.get("status")
    if status != "success":
        raise ValueError(
            f"{source.name} is an Inspect log with status {status!r}; only finished logs "
            "(status 'success') can be compared, since missing samples would bias the result."
        )
    if not isinstance(samples, list) or not samples:
        raise ValueError(f"{source.name} is an Inspect log with no samples.")
    spec = _object(header.get("eval"))
    read = [_sample(raw, source.name) for raw in cast(list[object], samples)]
    seen: set[tuple[str, int]] = set()
    for sample in read:
        key = (sample.case_id, sample.epoch)
        if key in seen:
            raise ValueError(
                f"{source.name} has sample {sample.case_id} epoch {sample.epoch} more than once "
                "(Inspect writes each once, so the log was merged or edited). Counting either "
                "copy would change the result, so fix the log first."
            )
        seen.add(key)
    return InspectLog(
        _text(spec.get("task")),
        _text(spec.get("model")),
        _text(spec.get("eval_id")),
        _text(spec.get("created")),
        tuple(read),
    )


def choose_scorer(log: InspectLog, scorer: str | None, source: Path) -> str:
    """The scorer to read: the only one, or the one named."""
    names = log.scorers
    if scorer is not None:
        if scorer not in names:
            raise ValueError(
                f"{source.name} has no scorer {scorer!r}; its scorers are: {', '.join(names)}."
            )
        return scorer
    if len(names) == 1:
        return names[0]
    if not names:
        raise ValueError(f"{source.name} has no scores.")
    raise ValueError(
        f"{source.name} has several scorers ({', '.join(names)}); choose one with --scorer "
        "(or `scorer` in a gate config)."
    )


def inspect_run(source: Path, scorer: str | None) -> EvaluationRun:
    """Pass, fail and error per sample and epoch, for `compare` and `gate`."""
    log = read_inspect_log(source)
    name = choose_scorer(log, scorer, source)
    run = _run_without_cases(source, log, name)
    cases: list[CaseResult] = []
    for sample in log.samples:
        score = _usable_score(sample, name)
        if score is None:
            cases.append(CaseResult(sample.case_id, "error", None))
            continue
        value = score.get("value")
        outcome = _outcome(value)
        if outcome is None:
            raise ValueError(
                f"{source.name}: sample {sample.case_id} (epoch {sample.epoch}) has the {name} "
                f"score {describe_value(value)}, which has no pass or fail meaning. For partial "
                "credit or "
                "graded scores, compare means with `evalid means --metric score`."
            )
        cases.append(CaseResult(sample.case_id, outcome, _number(value)))
    return replace(run, cases=tuple(cases))


def inspect_run_details(source: Path, scorer: str | None) -> EvaluationRun:
    """What ran, without the cases, whose scores may have no pass or fail meaning."""
    log = read_inspect_log(source)
    return _run_without_cases(source, log, choose_scorer(log, scorer, source))


def _run_without_cases(source: Path, log: InspectLog, name: str) -> EvaluationRun:
    return EvaluationRun(
        source.stem,
        log.eval_id,
        (),
        shown_models(log.model),
        models_sha256=models_hash({log.model} if log.model else set()),
        # Hashed, since a model's name may hold a path or a credential (DR-0050).
        setup=hashlib.sha256(json.dumps([log.task, log.model, name]).encode("utf-8")).hexdigest(),
        run_at=log.created,
    )


def shown_models(model: str | None) -> tuple[str, ...]:
    """The log's model, such as `openai/gpt-4o`, unless its name may hold a local path or a
    credential (DR-0050). Inspect separates the provider with a slash, not a colon."""
    if model is None or safe_provider_id(model.replace("/", ":", 1)) is None:
        return ()
    return (model,)


def inspect_measurements(
    source: Path, group: str, scorer: str | None
) -> tuple[list[Measurement], dict[str, int]]:
    """One score per usable sample, by Inspect's own value-to-number mapping."""
    log = read_inspect_log(source)
    name = choose_scorer(log, scorer, source)
    measurements: list[Measurement] = []
    left_out: dict[str, int] = {}
    for sample in log.samples:
        score = _usable_score(sample, name)
        if score is None:
            reason = "error rows" if sample.errored else "unscored samples"
            left_out[reason] = left_out.get(reason, 0) + 1
            continue
        value = _number(score.get("value"))
        if value is None:
            raise ValueError(
                f"{source.name}: sample {sample.case_id} (epoch {sample.epoch}) has the {name} "
                f"score {describe_value(score.get('value'))}, which is not a number or one of "
                "C, P, I, N."
            )
        measurements.append(Measurement(sample.case_id, group, value))
    return measurements, left_out


def _usable_score(sample: InspectSample, scorer: str) -> JsonObject | None:
    """The sample's score from the scorer, or None if it errored or wasn't scored."""
    if sample.errored:
        return None
    score = sample.scores.get(scorer)
    if score is None or score.get("reason") == "excluded":
        return None
    value = score.get("value")
    if isinstance(value, float) and math.isnan(value):
        return None
    return score


def _outcome(value: object) -> Literal["pass", "fail"] | None:
    if value == "C":
        return "pass"
    if value in ("I", "N"):
        return "fail"
    if isinstance(value, bool):
        return "pass" if value else "fail"
    if isinstance(value, int | float):
        return "pass" if value == 1 else "fail" if value == 0 else None
    if isinstance(value, str):
        word = value.lower()
        return "pass" if word in ("yes", "true") else "fail" if word in ("no", "false") else None
    return None


def _number(value: object) -> float | None:
    """Inspect's value_to_float, except that values it would score 0 with a warning are None."""
    if isinstance(value, str):
        fixed = {"C": 1.0, "P": 0.5, "I": 0.0, "N": 0.0}.get(value)
        if fixed is not None:
            return fixed
        word = value.lower()
        if word in ("yes", "true"):
            return 1.0
        if word in ("no", "false"):
            return 0.0
        try:
            number = float(value)
        except ValueError:
            return None
        return number if math.isfinite(number) else None
    if isinstance(value, bool):
        return float(value)
    return finite_number(value)


def _sample(raw: object, name: str) -> InspectSample:
    sample = _object(raw)
    sample_id = sample.get("id")
    epoch = sample.get("epoch", 1)
    if isinstance(sample_id, bool) or not isinstance(sample_id, str | int):
        raise ValueError(f"{name}: a sample has no string or integer `id`.")
    case_id = label_shaped(str(sample_id))
    if case_id is None:
        raise ValueError(
            f"{name}: a sample id ({describe_value(sample_id)}) must be one line of at most "
            f"{MAX_LABEL} printable characters."
        )
    if isinstance(epoch, bool) or not isinstance(epoch, int):
        raise ValueError(f"{name}: sample {case_id} has no integer `epoch`.")
    raw_scores = sample.get("scores")
    scores = {
        str(key): cast(JsonObject, score)
        for key, score in _object(raw_scores).items()
        if isinstance(score, dict)
    }
    return InspectSample(case_id, epoch, scores, sample.get("error") is not None)


def _read_archive(source: Path) -> tuple[JsonObject, object]:
    try:
        with zipfile.ZipFile(source) as archive:
            names = set(archive.namelist())
            if "header.json" not in names or "summaries.json" not in names:
                raise ValueError(
                    f"{source.name} is an Inspect .eval archive without header.json and "
                    "summaries.json, so it is unfinished or from an unsupported Inspect "
                    f"version. Convert it with `{CONVERT.format(name=source.name)}`."
                )
            header = _load(_member(archive, "header.json", source), source.name)
            summaries = _parse(
                _member(archive, "summaries.json", source), f"{source.name} (summaries.json)"
            )
    except (zipfile.BadZipFile, zlib.error, EOFError, RuntimeError, OSError) as error:
        raise ValueError(f"Cannot read the Inspect archive {source.name}: {error}.") from None
    return header, summaries


def _member(archive: zipfile.ZipFile, name: str, source: Path) -> bytes:
    """One member's bytes, refused before inflating if it is too large or can't be read."""
    info = archive.getinfo(name)
    if info.file_size > MAX_MEMBER_BYTES:
        raise ValueError(
            f"{source.name}: {name} would inflate to {info.file_size:,} bytes, more than an "
            f"Inspect log's summaries ever need ({MAX_MEMBER_BYTES:,}); refused."
        )
    try:
        return archive.read(info)
    except NotImplementedError:
        if info.compress_type == ZSTANDARD:
            raise ValueError(
                f"{source.name} is compressed with Zstandard, which Python reads only from "
                f"3.14. Use Python 3.14, or convert the log: `{CONVERT.format(name=source.name)}`."
            ) from None
        raise ValueError(
            f"{source.name}: {name} uses a compression method Python can't read "
            f"(method {info.compress_type}). Convert the log: "
            f"`{CONVERT.format(name=source.name)}`."
        ) from None


def _is_zip(source: Path) -> bool:
    try:
        with source.open("rb") as handle:
            return handle.read(4) == b"PK\x03\x04"
    except OSError as error:
        raise ValueError(f"Cannot read {source}: {error}.") from None


def _parse(data: bytes, name: str) -> object:
    try:
        return json.loads(data)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{name} is not valid JSON ({error}).") from None


def _load(data: bytes, name: str) -> JsonObject:
    parsed = _parse(data, name)
    if not is_inspect_document(parsed):
        raise ValueError(f"{name} is not an Inspect AI log.")
    return cast(JsonObject, parsed)


def _object(value: object) -> JsonObject:
    return cast(JsonObject, value) if isinstance(value, dict) else {}


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None
