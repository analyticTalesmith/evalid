"""The holdout manifest as a JSON file (US-71, DR-0052): case ids only, never inputs or
outputs."""

import contextlib
import hashlib
import json
import math
import os
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import cast

from evalid.adapters.run_formats import run_files
from evalid.domain.holdout import HoldoutManifest, LogEntry
from evalid.domain.labels import label_shaped
from evalid.statistics.holdout import SCHEMA, check_partition, check_settings, seal

MAX_MANIFEST_BYTES = 64 * 1024 * 1024


class JsonHoldoutManifestStore:
    def read(self, source: Path) -> HoldoutManifest:
        name = source.name
        if not source.is_file():
            raise ValueError(f"{name} does not exist; make it with `evalid holdout split`.")
        if source.stat().st_size > MAX_MANIFEST_BYTES:
            raise ValueError(f"{name} is too large to be a holdout manifest.")
        try:
            data: object = json.loads(source.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, ValueError, RecursionError):
            raise ValueError(f"{name} is not an Evalid holdout manifest.") from None
        manifest = _parse(data, name)
        try:
            check_settings(
                manifest.fraction, manifest.max_verdicts, manifest.confidence, manifest.margin
            )
            check_partition(manifest.development, manifest.holdout)
        except ValueError as error:
            raise ValueError(f"{name} is not a valid holdout manifest: {error}") from None
        expected = seal(
            manifest.seed,
            manifest.fraction,
            manifest.max_verdicts,
            manifest.confidence,
            manifest.margin,
            manifest.development,
            manifest.holdout,
        )
        if manifest.seal != expected:
            raise ValueError(
                f"{name}'s split no longer matches its seal: a case, the seed, the fraction, "
                "the verdict limit, the confidence or the margin was changed after the split. "
                "Make a new holdout."
            )
        return manifest

    def create(self, destination: Path, manifest: HoldoutManifest) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            with destination.open("x", encoding="utf-8", newline="\n") as file:
                file.write(_text(manifest))
        except FileExistsError:
            raise ValueError(
                f"{destination.name} already exists. A split is drawn once; redrawing it until "
                "a result looks good would defeat the holdout. Choose a new manifest path."
            ) from None

    def save(self, destination: Path, manifest: HoldoutManifest) -> None:
        spare = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")
        try:
            spare.write_text(_text(manifest), encoding="utf-8", newline="\n")
            os.replace(spare, destination)
        finally:
            spare.unlink(missing_ok=True)

    @contextlib.contextmanager
    def lock(self, source: Path) -> Generator[None]:
        """Hold a lock file beside the manifest from reading it to saving it, so two uses at
        once can't both pass the verdict limit or lose a log entry."""
        lock = source.with_name(f".{source.name}.lock")
        try:
            descriptor = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        except FileExistsError:
            raise ValueError(
                f"Another holdout use of {source.name} is in progress. If none is running, "
                f"a stopped one left {lock.name} behind: delete it and try again."
            ) from None
        except OSError as error:
            raise ValueError(f"{source.name} could not be locked ({error.strerror}).") from None
        os.close(descriptor)
        try:
            yield
        finally:
            lock.unlink(missing_ok=True)


def file_sha256(path: Path) -> str:
    """The file's hash or, for a name with a `*`, the hash of every matching file's hash."""
    files = run_files(path)
    if files != (path,):
        return hashlib.sha256("\n".join(map(file_sha256, files)).encode("ascii")).hexdigest()
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _text(manifest: HoldoutManifest) -> str:
    data = {
        "schema": SCHEMA,
        "seed": manifest.seed,
        "fraction": manifest.fraction,
        "max_verdicts": manifest.max_verdicts,
        "confidence": manifest.confidence,
        "margin": manifest.margin,
        "development": list(manifest.development),
        "holdout": list(manifest.holdout),
        "seal": manifest.seal,
        "log": [
            {
                "kind": e.kind,
                "number": e.number,
                "at": e.at,
                "candidate": e.candidate,
                "candidate_sha256": e.candidate_sha256,
                "difference": e.difference,
                "verdict": e.verdict,
                "confidence": e.confidence,
                "margin": e.margin,
                "ignored_holdout_cases": e.ignored_holdout_cases,
            }
            for e in manifest.log
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _parse(data: object, name: str) -> HoldoutManifest:
    not_one = ValueError(f"{name} is not an Evalid holdout manifest.")
    if not isinstance(data, dict):
        raise not_one
    fields = cast(dict[str, object], data)
    if fields.get("schema") != SCHEMA:
        raise not_one
    seed, limit, sealed = fields.get("seed"), fields.get("max_verdicts"), fields.get("seal")
    fraction, confidence = fields.get("fraction"), fields.get("confidence")
    margin = fields.get("margin")
    if (
        not _integer(seed)
        or not _integer(limit)
        or not _number(fraction)
        or not _number(confidence)
        or not (margin is None or _number(margin))
        or not isinstance(sealed, str)
    ):
        raise not_one
    return HoldoutManifest(
        cast(int, seed),
        float(cast(float, fraction)),
        cast(int, limit),
        float(cast(float, confidence)),
        None if margin is None else float(cast(float, margin)),
        _ids(fields.get("development"), not_one),
        _ids(fields.get("holdout"), not_one),
        sealed,
        _log(fields.get("log"), not_one),
    )


def _integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and abs(value) < 2**63


def _number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return False
    try:
        return math.isfinite(float(value))
    except OverflowError:
        return False


def _ids(value: object, not_one: ValueError) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise not_one
    ids: list[str] = []
    for item in cast(list[object], value):
        if not isinstance(item, str) or label_shaped(item) != item:
            raise not_one
        ids.append(item)
    return tuple(ids)


def _log(value: object, not_one: ValueError) -> tuple[LogEntry, ...]:
    if not isinstance(value, list):
        raise not_one
    entries: list[LogEntry] = []
    for item in cast(list[object], value):
        if not isinstance(item, dict):
            raise not_one
        entry = cast(dict[str, object], item)
        kind, number, ignored = (
            entry.get("kind"),
            entry.get("number"),
            entry.get("ignored_holdout_cases"),
        )
        difference, confidence, margin = (
            entry.get("difference"),
            entry.get("confidence"),
            entry.get("margin"),
        )
        texts = [entry.get(k) for k in ("at", "candidate", "candidate_sha256", "verdict")]
        if (
            kind not in ("attempt", "verdict")
            or not _integer(number)
            or not _integer(ignored)
            or not _number(confidence)
            or not all(isinstance(text, str) for text in texts)
            or not (difference is None or _number(difference))
            or not (margin is None or _number(margin))
        ):
            raise not_one
        at, candidate, digest, verdict = cast(list[str], texts)
        entries.append(
            LogEntry(
                "attempt" if kind == "attempt" else "verdict",
                cast(int, number),
                at,
                candidate,
                digest,
                None if difference is None else float(cast(float, difference)),
                verdict,
                float(cast(float, confidence)),
                None if margin is None else float(cast(float, margin)),
                cast(int, ignored),
            )
        )
    return tuple(entries)
