"""Accepted baselines on disk: a JSONL run without prompts or outputs, and its record
(US-74, DR-0056)."""

import json
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path
from typing import cast, get_args

from evalid.adapters.fingerprint import Sha256Fingerprinter
from evalid.adapters.gate_outputs import AtomicFileStore
from evalid.domain.baseline import BaselineGateResult, BaselineRecord, record_path
from evalid.domain.evaluation import CaseResult, EvaluationRun

SCHEMA = "evalid.baseline.v1"


class JsonlBaselineStore:
    def exists(self, baseline: Path) -> bool:
        """Whether there is a baseline, or the record of one whose file is gone."""
        return baseline.is_file() or record_path(baseline).is_file()

    def write(self, baseline: Path, run: EvaluationRun, record: BaselineRecord) -> None:
        text = "".join(json.dumps(_row(case), ensure_ascii=False) + "\n" for case in run.cases)
        content = {
            "schema": SCHEMA,
            "sha256": Sha256Fingerprinter.of(text.encode("utf-8")),
            **asdict(record),
        }
        record_text = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
        # The record goes first: if the program is killed between the two, the gate finds that
        # they don't match and refuses, rather than using a baseline without a record.
        AtomicFileStore().replace_all(((record_path(baseline), record_text), (baseline, text)))

    def read_record(self, baseline: Path) -> BaselineRecord | None:
        """The record, or None for a baseline that was never accepted with Evalid. Raises
        ValueError if there is no baseline, or it isn't the one the record describes."""
        if not baseline.is_file():
            raise ValueError(
                f"There is no baseline at {baseline}. Run the suite, then make that run the "
                "baseline with `evalid baseline accept`."
            )
        source = record_path(baseline)
        if not source.exists():
            if _was_accepted(baseline):
                raise ValueError(
                    f"{baseline.name} was accepted with Evalid, but its record is missing. "
                    f"Restore {source.name}, or accept the baseline again."
                )
            return None
        try:
            parsed: object = json.loads(source.read_text(encoding="utf-8-sig"))
            content = cast(dict[str, object], parsed)
            if content.pop("schema") != SCHEMA:
                raise ValueError("unknown schema")
            digest = content.pop("sha256")
            record = _record(content)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise ValueError(
                f"{source} is not a baseline record this version can read "
                f"({type(error).__name__}). Accept the baseline again."
            ) from None
        if Sha256Fingerprinter().fingerprint(baseline).sha256 != digest:
            raise ValueError(
                f"{baseline.name} no longer matches its record: it changed after it was "
                "accepted. Restore it, or accept a baseline again with `evalid baseline accept`."
            )
        return record


def _row(case: CaseResult) -> dict[str, object]:
    row: dict[str, object] = {"case_id": case.case_id, "outcome": case.status}
    numbers = {"score": case.score, "latency_ms": case.latency_ms, "cost": case.cost}
    row.update({name: value for name, value in numbers.items() if value is not None})
    if case.tags:
        row["tags"] = list(case.tags)
    if case.checks:
        row["checks"] = {check.name: check.passed for check in case.checks}
    # Always present, which marks the file as an accepted baseline (see `_was_accepted`).
    found = case.definition
    row["evalid_definition"] = (
        None if found is None else {"parts": dict(found.parts), "reads_files": found.reads_files}
    )
    return row


def _was_accepted(baseline: Path) -> bool:
    if baseline.suffix.lower() != ".jsonl":
        return False
    try:
        with baseline.open(encoding="utf-8-sig") as handle:
            first: object = json.loads(handle.readline())
    except (OSError, ValueError, RecursionError):
        return False  # The run reader explains what is wrong with the file.
    return isinstance(first, dict) and "evalid_definition" in first


def _record(content: dict[str, object]) -> BaselineRecord:
    """A record from its JSON fields. Raises TypeError for a wrong field or type."""
    content = {"models_sha256": None, **content}  # Older records don't have it.
    texts = ("accepted_at", "gate_result")
    optional_texts = ("commit", "eval_id", "reason", "models_sha256")
    counts = ("cases", "runs", "passed", "failed", "errored", "cached")
    lists = ("models", "gate_reasons")
    ok = (
        set(content) == {*texts, *optional_texts, *counts, *lists}
        and all(isinstance(content[name], str) for name in texts)
        and all(isinstance(content[name], str | None) for name in optional_texts)
        and all(type(content[name]) is int for name in counts)
        and all(_is_texts(content[name]) for name in lists)
        and content["gate_result"] in get_args(BaselineGateResult)
    )
    if not ok:
        raise TypeError("a field is missing, unknown or of the wrong type")
    fields = {**content, **{name: tuple(cast(list[str], content[name])) for name in lists}}
    return BaselineRecord(**fields)  # type: ignore[arg-type]


def _is_texts(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in cast(list[object], value))


def checked_out_commit(folder: Path) -> str | None:
    """The commit checked out in the folder's repository, or None without git or a commit."""
    git = shutil.which("git")
    if git is None:
        return None
    completed = subprocess.run(  # noqa: S603 - fixed argv list, no shell (DR-0042)
        [git, "-C", str(folder), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return completed.stdout.strip() if completed.returncode == 0 else None
