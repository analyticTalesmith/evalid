"""Promptfoo-independent evaluation records."""

from dataclasses import dataclass
from typing import Literal

ResultStatus = Literal["pass", "fail", "error"]


@dataclass(frozen=True, slots=True)
class Definition:
    """What a case asks and how it is checked, as hashes (DR-0056)."""

    parts: tuple[tuple[str, str], ...]
    """Part names and hashes, by name. A part's hash changes when that part is edited."""
    reads_files: bool = False
    """It names files, whose contents the hashes don't cover."""


@dataclass(frozen=True, slots=True)
class NamedCheck:
    """One named check of a case, such as a Promptfoo assertion's metric (DR-0059)."""

    name: str
    passed: bool | None
    """None when the case has the check but this run gave no result for it."""


@dataclass(frozen=True, slots=True)
class CaseResult:
    case_id: str
    status: ResultStatus
    score: float | None
    tags: tuple[str, ...] = ()
    definition: Definition | None = None
    """None when the run doesn't record one."""
    cached: bool = False
    """The response came from the runner's cache."""
    latency_ms: float | None = None
    cost: float | None = None
    """None, like the latency, when it wasn't recorded or the response was cached."""
    checks: tuple[NamedCheck, ...] = ()
    """A check can fail in a case that passed, if the case only needs a minimum score."""


@dataclass(frozen=True, slots=True)
class EvaluationRun:
    """One run of a suite. A case ID repeats only when the suite ran each case repeatedly."""

    label: str
    eval_id: str | None
    cases: tuple[CaseResult, ...]
    models: tuple[str, ...] = ()
    """The models that ran, by names fit to show; empty when the run doesn't record them."""
    stopped_at_http_status: int | None = None
    """The status at which the runner gave up, leaving later cases out of the run."""
    setup: str | None = None
    """A hash of the providers and prompts that ran, to notice a change without showing them;
    None when the run doesn't record them."""
    models_sha256: str | None = None
    """A hash of the recorded models' names, to notice a change in a name not fit to show;
    None when the run doesn't record them."""
    run_at: str | None = None
    """When it ran, as the runner wrote it; None when the run doesn't record it."""

    def __post_init__(self) -> None:
        case_ids = tuple(case.case_id for case in self.cases)
        if any(not case_id.strip() for case_id in case_ids):
            raise ValueError("Evaluation case IDs must not be empty.")
