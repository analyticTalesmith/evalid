"""Read the validity evidence record of DR-0023: a hand-written TOML file."""

import tomllib
from datetime import date, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, cast

from evalid.domain.validity import SOURCES, STATUSES, EvidenceEntry, ValidityRecord

TOP_TEXT = ("instrument", "interpretation", "use", "population")
TOP_KEYS = ("version", *TOP_TEXT, "updated", "evidence")
ENTRY_KEYS = ("source", "status", "summary", "reason", "artifact", "date", "due")
ONLY_FOR = {"date": "collected", "due": "planned", "reason": "not-applicable"}
NEEDS = {
    "collected": ("summary", "date"),
    "planned": ("summary",),
    "missing": ("summary",),
    "not-applicable": ("reason",),
}


class TomlValidityRecordReader:
    def read(self, source: Path) -> ValidityRecord:
        try:
            text = source.read_bytes().decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError(f"{source.name} is not UTF-8 text.") from error
        try:
            data = tomllib.loads(text)
        except tomllib.TOMLDecodeError as error:
            raise ValueError(f"{source.name} is not valid TOML: {error}.") from error
        return _record(data, source)


def _record(data: dict[str, Any], source: Path) -> ValidityRecord:
    name = source.name
    for key in data:
        if key not in TOP_KEYS:
            raise ValueError(
                f"Unknown key {key!r} in {name}; allowed keys are {', '.join(TOP_KEYS)}. "
                "A record lists evidence; it has no verdict."
            )
    for key in ("version", *TOP_TEXT, "updated"):
        if key not in data:
            raise ValueError(f"{name} is missing {key!r}.")
    if type(data["version"]) is not int or data["version"] != 1:
        raise ValueError(f"{name} is record version {data['version']!r}; only version 1 is read.")
    text = {key: _text(data[key], f"{name}: {key!r}") for key in TOP_TEXT}
    updated = _date(data["updated"], f"{name}: 'updated'")
    raw: object = data.get("evidence", [])
    tables: list[dict[str, Any]] = []
    for item in cast(list[object], raw) if isinstance(raw, list) else [None]:
        if not isinstance(item, dict):
            raise ValueError(f"{name}: 'evidence' must be a list of [[evidence]] tables.")
        tables.append(cast(dict[str, Any], item))
    entries = tuple(_entry(index, table, source) for index, table in enumerate(tables, start=1))
    return ValidityRecord(
        label=source.stem,
        instrument=text["instrument"],
        interpretation=text["interpretation"],
        use=text["use"],
        population=text["population"],
        updated=updated,
        evidence=entries,
        directory=source.parent,
    )


def _entry(index: int, data: dict[str, Any], source: Path) -> EvidenceEntry:
    where = f"{source.name} evidence {index}"
    for key in data:
        if key not in ENTRY_KEYS:
            raise ValueError(
                f"{where}: unknown key {key!r}; allowed keys are {', '.join(ENTRY_KEYS)}."
            )
    for key in ("source", "status"):
        if key not in data:
            raise ValueError(f"{where} is missing {key!r}.")
    kind = _text(data["source"], f"{where}: 'source'")
    if kind not in SOURCES:
        raise ValueError(f"{where}: source {kind!r} is not one of {', '.join(SOURCES)}.")
    status = _text(data["status"], f"{where}: 'status'")
    if status not in STATUSES:
        raise ValueError(f"{where}: status {status!r} is not one of {', '.join(STATUSES)}.")
    for key in NEEDS[status]:
        if key not in data:
            raise ValueError(f"{where}: {status} evidence needs {key!r}.")
    for key, allowed in ONLY_FOR.items():
        if key in data and status != allowed:
            raise ValueError(f"{where}: {key!r} belongs only to {allowed} evidence.")
    summary = _optional_text(data, "summary", where)
    reason = _optional_text(data, "reason", where)
    artifact = _optional_text(data, "artifact", where)
    exists: bool | None = None
    if artifact is not None:
        _check_artifact(artifact, where)
        if not is_url(artifact):
            exists = (source.parent / artifact).exists()
    return EvidenceEntry(
        index=index,
        source=kind,
        status=status,
        summary=summary,
        reason=reason,
        artifact=artifact,
        artifact_exists=exists,
        date=_date(data["date"], f"{where}: 'date'") if "date" in data else None,
        due=_date(data["due"], f"{where}: 'due'") if "due" in data else None,
    )


def is_url(artifact: str) -> bool:
    return artifact.lower().startswith(("http://", "https://"))


def _check_artifact(artifact: str, where: str) -> None:
    """Refuse what would break the report's links or put local folder names into it."""
    if any(ord(c) < 32 or ord(c) == 127 for c in artifact):
        raise ValueError(f"{where}: 'artifact' contains a line break or control character.")
    if is_url(artifact):
        return
    if "\\" in artifact:
        raise ValueError(
            f"{where}: 'artifact' uses backslashes; write the path with forward slashes so it "
            "works on every system."
        )
    windows, posix = PureWindowsPath(artifact), PurePosixPath(artifact)
    if windows.anchor or posix.anchor or ":" in artifact:
        raise ValueError(
            f"{where}: 'artifact' must be a URL or a path relative to the record, not an "
            "absolute path, which would put local folder names into the report."
        )


def _text(value: object, where: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{where} must be text.")
    if not value.strip():
        raise ValueError(f"{where} is blank.")
    return value.strip()


def _optional_text(data: dict[str, Any], key: str, where: str) -> str | None:
    return _text(data[key], f"{where}: {key!r}") if key in data else None


def _date(value: object, where: str) -> date:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise ValueError(f"{where} must be a date such as 2026-12-14, without quotes.")
    return value
