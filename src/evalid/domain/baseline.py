"""An accepted baseline and the record of its acceptance (US-74, DR-0056)."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

BaselineGateResult = Literal["first", "passed", "warning", "blocked", "refused"]


@dataclass(frozen=True, slots=True)
class BaselineRecord:
    accepted_at: str
    """UTC, ISO 8601."""
    commit: str | None
    """What was checked out at acceptance, which is not proof that the run came from it."""
    models: tuple[str, ...]
    eval_id: str | None
    cases: int
    runs: int
    passed: int
    failed: int
    errored: int
    cached: int
    reason: str | None
    gate_result: BaselineGateResult
    """How this run did against the baseline it replaced."""
    gate_reasons: tuple[str, ...]
    models_sha256: str | None = None
    """None also in a record from before this was kept."""


def record_path(baseline: Path) -> Path:
    return baseline.with_name(baseline.name + ".record.json")
