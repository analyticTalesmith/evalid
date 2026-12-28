"""Where an MCP caller may write a report (DR-0045 amendment).

An agent may act on text it read from an untrusted file, so in MCP mode a report:

- stays inside the server's working folder, after symbolic links are resolved;
- never goes into `.evalid/`, where this record is kept, however the name is spelled;
- never replaces an existing file unless the server wrote it and nobody has changed it since;
- never uses a name Windows treats specially, on any system: a `:` (alternate data streams),
  a device name such as `CON` or `COM1`, an 8.3 alias such as `EVALID~1`, or a trailing dot
  or space, which Windows drops.

The server keeps that record in `.evalid/mcp-reports.json`: each report it wrote, by its
path inside the folder, with a SHA-256 hash of the bytes it wrote.

The command writes its report to a staging file beside the target, and the server places it:
a new report with an exclusive create, which never replaces or follows a file or link that
appeared while the command ran, and a replacement only after checking the hash again.
"""

import contextlib
import hashlib
import json
import os
import re
import uuid
from pathlib import Path
from typing import cast

STATE_FOLDER = ".evalid"
LEDGER = "mcp-reports.json"
_DEVICES = re.compile(r"(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$)", re.IGNORECASE)
_SHORT_ALIAS = re.compile(r"~[0-9]")


class ReportLedger:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()
        self._path = self._root / STATE_FOLDER / LEDGER
        # Existing, the folder resolves to its real name under any case or 8.3 spelling.
        # If it can't be made, no report can be recorded, so none can be replaced.
        with contextlib.suppress(OSError):
            self._path.parent.mkdir(exist_ok=True)

    def problem(self, target: Path) -> str | None:
        """Why `target` may not be written, or None if it may."""
        named = _name_problem(target)
        if named is not None:
            return named
        resolved = (self._root / target).resolve()
        if not resolved.is_relative_to(self._root):
            return (
                f"MCP callers may only write reports inside the folder the server runs in "
                f"({self._root.name}); {target} is outside it."
            )
        inside = resolved.relative_to(self._root)
        if _plain(inside.parts[0] if inside.parts else "") == STATE_FOLDER:
            return f"MCP callers may not write inside {STATE_FOLDER}/, the server's own records."
        if not resolved.exists():
            return None
        if not resolved.is_file() or resolved.stat().st_nlink > 1:
            return f"{target} exists and the MCP server did not write it; choose a new path."
        recorded = self._entries().get(inside.as_posix())
        if recorded is None:
            return f"{target} exists and the MCP server did not write it; choose a new path."
        if recorded != _digest(resolved):
            return f"{target} has changed since the MCP server wrote it; choose a new path."
        return None

    def exists(self, target: Path) -> bool:
        """Whether anything, a dangling link included, is at the target now."""
        final = self._root / target
        return final.exists() or final.is_symlink()

    def staging_path(self, target: Path) -> Path:
        """A new, unguessable name beside the target, for the command to write its report to;
        beside it, so links the report makes relative to its own folder stay right. Relative
        when the target is, so no message shows the server's own folder."""
        return target.parent / f".evalid-staging-{uuid.uuid4().hex}{target.suffix}"

    def place(self, target: Path, staged: Path, existed: bool) -> str | None:
        """Move the staged report to the target and record the hash of its bytes; why it was
        not placed, or None. `existed` is whether the target existed when `problem` passed it.
        The staged file is always removed; if the command wrote none, nothing is placed."""
        try:
            data = staged.read_bytes()
        except OSError:
            return None
        finally:
            with contextlib.suppress(OSError):
                staged.unlink()
        named = self._root / target
        folder = named.parent.resolve()
        if not folder.is_relative_to(self._root):
            return f"{target} is outside the folder the server runs in; it was not written."
        final = folder / named.name
        if existed:
            problem = self.problem(target)
            if problem is not None:
                return problem
            spare = folder / f".evalid-staging-{uuid.uuid4().hex}{final.suffix}"
            try:
                _create(spare, data)
                os.replace(spare, final)
            except OSError:
                return f"{target} could not be replaced (is it open elsewhere?); choose a new path."
            finally:
                with contextlib.suppress(OSError):
                    spare.unlink()
        else:
            try:
                _create(final, data)
            except FileExistsError:
                return (
                    f"{target} appeared while the command ran, so the report was not written "
                    "over it; choose a new path."
                )
            except OSError:
                return f"{target} could not be written; choose a new path."
        self._save(final.relative_to(self._root).as_posix(), hashlib.sha256(data).hexdigest())
        return None

    def _save(self, key: str, digest: str) -> None:
        """If the record can't be saved, the report stands but can't be replaced later."""
        try:
            entries = self._entries()
            entries[key] = digest
            text = json.dumps({"version": 1, "reports": entries}, indent=2, sort_keys=True)
            self._path.write_text(text + "\n", encoding="utf-8", newline="\n")
        except OSError:
            return

    def _entries(self) -> dict[str, str]:
        try:
            data: object = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}  # No record, or an unreadable one: nothing may be replaced.
        reports = cast(dict[str, object], data).get("reports") if isinstance(data, dict) else None
        if not isinstance(reports, dict):
            return {}
        return {
            str(k): v for k, v in cast(dict[object, object], reports).items() if isinstance(v, str)
        }


def _name_problem(target: Path) -> str | None:
    """Names Windows reads differently from how they are written; refused on every system so
    the policy is the same everywhere."""
    parts = target.parts[1:] if target.anchor else target.parts
    for part in parts:
        if part in (".", ".."):
            continue
        if ":" in part:
            return f"{target}: a ':' in a name is not allowed (Windows alternate data streams)."
        if part != part.rstrip(". "):
            return f"{target}: a name may not end with a dot or a space (Windows drops them)."
        if _DEVICES.fullmatch(part.split(".")[0].rstrip(" ")):
            return f"{target}: {part} is a reserved device name on Windows."
        if _SHORT_ALIAS.search(part):
            return f"{target}: {part} may be a Windows short-name alias; choose another name."
    return None


def _plain(part: str) -> str:
    return part.rstrip(". ").casefold()


def _create(path: Path, data: bytes) -> None:
    """Write a file that must not exist yet. O_EXCL refuses an existing file or link at the
    path, so nothing is replaced and no link is followed."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags | getattr(os, "O_NOFOLLOW", 0), 0o644)
    with os.fdopen(descriptor, "wb") as file:
        file.write(data)


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
