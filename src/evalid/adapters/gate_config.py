"""Read a consumer's eval-gate.toml into the gate contract."""

import os
import tomllib
from fnmatch import fnmatchcase
from math import isfinite
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import cast

from evalid.domain.baseline import record_path
from evalid.domain.gate import BLOCK_ON, BlockOn, GateConfig
from evalid.domain.gate_limits import LIMIT_NAMES, GateLimit

_GATE_KEYS = {
    "baseline",
    "candidate",
    "report",
    "summary",
    "margin",
    "repeated",
    "confidence",
    "bootstrap_iterations",
    "seed",
    "scorer",
    "block_on",
    "critical_tags",
    "critical_checks",
    "candidate_repeats",
    "allow_case_changes",
    "limits",
}
# At or above this, a share is almost surely a percentage (5 for 5%), and would never bind.
_LARGEST_SHARE = 5


def read_gate_config(path: Path) -> GateConfig:
    """Parse and validate a gate config; paths resolve relative to the config file."""
    try:
        document = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as error:
        raise ValueError(f"Cannot read gate config at {path}.") from error
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"Gate config {path} is not valid TOML: {error}") from error

    unknown_top = set(document) - {"name", "gate"}
    if unknown_top:
        raise ValueError(f"Unknown top-level keys in {path}: {', '.join(sorted(unknown_top))}.")
    name = document.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{path} needs a non-empty `name` for the consumer.")
    _reject_control_characters("name", name, path)
    gate = document.get("gate")
    if not isinstance(gate, dict):
        raise ValueError(f"{path} needs a [gate] table.")
    settings = cast(dict[str, object], gate)
    unknown = set(settings) - _GATE_KEYS
    if unknown:
        raise ValueError(
            f"Unknown keys in [gate] of {path}: {', '.join(sorted(unknown))}. "
            f"Allowed: {', '.join(sorted(_GATE_KEYS))}."
        )

    root = path.parent.resolve()
    boundary = _boundary(root)
    margin = settings.get("margin")
    if margin is None:
        raise ValueError(
            f"{path} must declare `margin`: the largest pass-rate decline that would not "
            "matter, as a fraction (0.05 = 5 points). The gate never chooses one for you."
        )
    if isinstance(margin, bool) or not isinstance(margin, (int, float)) or not 0 < margin < 1:
        raise ValueError(f"`margin` in {path} must be a number between 0 and 1, such as 0.05.")
    confidence = _number(settings, "confidence", 0.95, path)
    if not 0 < confidence < 1:
        raise ValueError(f"`confidence` in {path} must be between 0 and 1.")
    repeated = settings.get("repeated", False)
    if not isinstance(repeated, bool):
        raise ValueError(f"`repeated` in {path} must be true or false.")
    allow_case_changes = settings.get("allow_case_changes", False)
    if not isinstance(allow_case_changes, bool):
        raise ValueError(f"`allow_case_changes` in {path} must be true or false.")
    scorer = settings.get("scorer")
    if scorer is not None and (not isinstance(scorer, str) or not scorer.strip()):
        raise ValueError(f"`scorer` in {path} must be the name of an Inspect AI scorer.")
    config = GateConfig(
        name=name.strip(),
        source=path,
        baseline=_path(settings, "baseline", root, boundary, path),
        candidate=_path(settings, "candidate", root, boundary, path),
        report=_output(settings, "report", ".md", root, boundary, path),
        summary=_output(settings, "summary", ".json", root, boundary, path),
        margin=float(margin),
        repeated=repeated,
        confidence_level=confidence,
        bootstrap_iterations=_integer(settings, "bootstrap_iterations", 10_000, path),
        seed=_integer(settings, "seed", 0, path),
        scorer=scorer.strip() if isinstance(scorer, str) else None,
        block_on=_block_on(settings, path),
        critical_tags=_critical_names(settings, "critical_tags", "tags", path),
        critical_checks=_critical_names(settings, "critical_checks", "check names", path),
        candidate_repeats=_candidate_repeats(settings, repeated, path),
        allow_case_changes=allow_case_changes,
        limits=_limits(settings, path),
        baseline_is_link=(root / str(settings["baseline"])).is_symlink(),
    )
    _reject_overlapping_outputs(config)
    return config


def _block_on(settings: dict[str, object], source: Path) -> BlockOn:
    value = settings.get("block_on", "regression")
    for choice in BLOCK_ON:
        if value == choice:
            return choice
    raise ValueError(f"`block_on` in {source} must be one of: {', '.join(BLOCK_ON)}.")


def _candidate_repeats(settings: dict[str, object], repeated: bool, source: Path) -> int | None:
    if "candidate_repeats" not in settings:
        return None
    if not repeated:
        raise ValueError(f"`candidate_repeats` in {source} needs `repeated = true`.")
    value = _integer(settings, "candidate_repeats", 0, source)
    if value < 1:
        raise ValueError(f"`candidate_repeats` in {source} must be at least 1.")
    return value


def _limits(settings: dict[str, object], source: Path) -> tuple[GateLimit, ...]:
    table = settings.get("limits", {})
    if not isinstance(table, dict):
        raise ValueError(f"`limits` in {source} must be a [gate.limits] table.")
    values = cast(dict[str, object], table)
    unknown = set(values) - set(LIMIT_NAMES)
    if unknown:
        raise ValueError(
            f"Unknown keys in [gate.limits] of {source}: {', '.join(sorted(unknown))}. "
            f"Allowed: {', '.join(LIMIT_NAMES)}."
        )
    limits: list[GateLimit] = []
    for name in LIMIT_NAMES:
        if name not in values:
            continue
        value = _number(values, name, 0, source)
        if not isfinite(value) or value < 0:
            raise ValueError(f"`{name}` in [gate.limits] of {source} must be zero or more.")
        if name != "score_decrease" and value >= _LARGEST_SHARE:
            raise ValueError(
                f"`{name}` in [gate.limits] of {source} is a share, below {_LARGEST_SHARE}: "
                "write 0.2 for 20%."
            )
        limits.append(GateLimit(name, value))
    return tuple(limits)


def _critical_names(
    settings: dict[str, object], key: str, noun: str, source: Path
) -> tuple[str, ...]:
    value = settings.get(key)
    if value is None:
        return ()
    items = cast(list[object], value) if isinstance(value, list) else []
    names = [item for item in items if isinstance(item, str) and item.strip()]
    if not names or len(names) != len(items) or len(set(names)) != len(names):
        raise ValueError(
            f"`{key}` in {source} must be a list of different, non-empty {noun}. "
            "Leave it out if nothing is critical."
        )
    return tuple(names)


def _reject_control_characters(key: str, value: str, source: Path) -> None:
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError(f"`{key}` in {source} contains a control character.")


def _reject_overlapping_outputs(config: GateConfig) -> None:
    """Outputs must not replace an input, the config, each other, or sit inside one another."""
    named = {
        "baseline": config.baseline,
        "candidate": config.candidate,
        "config": config.source.resolve(),
        "report": config.report,
        "summary": config.summary,
        "baseline record": record_path(config.baseline),
    }
    if "*" in config.candidate.name:
        matches = [
            match for match in config.candidate.parent.glob(config.candidate.name) if match.exists()
        ]
        for name, path in named.items():
            linked = path.exists() and any(match.samefile(path) for match in matches)
            if name != "candidate" and (linked or _overlaps(path, config.candidate)):
                raise ValueError(
                    f"`candidate` in {config.source} also matches the {name} "
                    f"({named[name].name}). Keep the candidate's files apart from it."
                )
    for output in ("report", "summary"):
        for other, other_path in named.items():
            if other != output and _overlaps(named[output], other_path):
                raise ValueError(
                    f"`{output}` in {config.source} would overlap the {other} path "
                    f"({other_path}). Choose a separate output file."
                )


def _overlaps(first: Path, second: Path) -> bool:
    a, b = os.path.normcase(str(first)), os.path.normcase(str(second))
    if "*" in second.name and first.parent == second.parent:
        return fnmatchcase(os.path.normcase(first.name), os.path.normcase(second.name))
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def _boundary(folder: Path) -> Path:
    """Where a config's paths may point: the repository that holds it (the nearest folder
    with a .git entry), or else the config's own folder (DR-0038). A pull request can
    change anything inside its repository already, but nothing outside it."""
    for candidate in (folder, *folder.parents):
        if (candidate / ".git").exists():
            return candidate
    return folder


def _path(settings: dict[str, object], key: str, root: Path, boundary: Path, source: Path) -> Path:
    """A path relative to the config, which must stay inside the boundary once resolved,
    symlinks included (DR-0038)."""
    value = settings.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{source} needs `{key}` as a path relative to the config file.")
    _reject_control_characters(key, value, source)
    if PureWindowsPath(value).anchor or PurePosixPath(value).anchor:
        # Refused before any file-system call: on Windows, resolving a UNC path such as
        # //host/share would contact that host (DR-0038).
        raise ValueError(
            f"`{key}` in {source} must be a relative path; {value!r} names a drive, a root "
            "or a network share."
        )
    resolved = (root / value).resolve()
    if "*" in str(resolved) and (key != "candidate" or "*" in str(resolved.parent)):
        raise ValueError(
            f"`{key}` in {source} has a `*`. Only `candidate` can match several files, and only "
            'in the file name, such as "runs/run-*.json".'
        )
    if "**" in resolved.name:
        raise ValueError(f"`{key}` in {source} has a `**`. Use a single `*` in the file name.")
    matches = resolved.parent.glob(resolved.name) if "*" in resolved.name else ()
    for found in (resolved, *(match.resolve() for match in matches)):
        if not found.is_relative_to(boundary):
            raise ValueError(
                f"`{key}` in {source} must stay inside {boundary} (the repository, or else the "
                f"folder, that holds the config); {value!r} resolves outside it."
            )
        if ".git" in found.relative_to(boundary).parts:
            raise ValueError(f"`{key}` in {source} may not point into the .git folder.")
    return resolved


def _output(
    settings: dict[str, object], key: str, suffix: str, root: Path, boundary: Path, source: Path
) -> Path:
    """An output path: inside the boundary, with the expected suffix, and not an
    existing symlink or non-regular file."""
    value = settings.get(key)
    resolved = _path(settings, key, root, boundary, source)
    if isinstance(value, str) and (root / value).is_symlink():
        raise ValueError(f"`{key}` in {source} is a symbolic link; refusing to write through it.")
    if resolved.suffix.lower() != suffix:
        raise ValueError(f"`{key}` in {source} must be a {suffix} file.")
    if resolved.exists() and not resolved.is_file():
        raise ValueError(f"`{key}` in {source} exists and is not a regular file.")
    return resolved


def _number(settings: dict[str, object], key: str, default: float, source: Path) -> float:
    value = settings.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"`{key}` in {source} must be a number.")
    return float(value)


def _integer(settings: dict[str, object], key: str, default: int, source: Path) -> int:
    value = settings.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"`{key}` in {source} must be a non-negative integer.")
    return value
