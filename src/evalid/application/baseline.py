"""Accept a candidate run as the new baseline (US-74, DR-0056)."""

import os
from collections import Counter
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from evalid.application.gate import GateService
from evalid.domain.baseline import BaselineGateResult, BaselineRecord
from evalid.domain.gate import GateConfig
from evalid.domain.labels import label_shaped
from evalid.domain.ports import BaselineStore, EvaluationRunReader
from evalid.domain.suite_changes import require_whole_run


class BaselineService:
    def __init__(
        self,
        reader: EvaluationRunReader,
        gate: GateService,
        store: BaselineStore,
        commit_of: Callable[[Path], str | None],
        now: Callable[[], datetime],
    ) -> None:
        self._reader = reader
        self._gate = gate
        self._store = store
        self._commit_of = commit_of
        self._now = now

    def accept(self, config: GateConfig, commit: str | None, reason: str | None) -> BaselineRecord:
        """Replace the baseline with the candidate. Raises ValueError, changing nothing, if
        no reason is given and the gate wouldn't pass the candidate, or cases were removed or
        edited."""
        run = self._reader.read(config.candidate)
        require_whole_run(run, "candidate")
        result, reasons, needs_reason = self._gate_result(config)
        if needs_reason and reason is None:
            raise ValueError(
                f"This candidate would lower or change what the baseline checks: "
                f"{' '.join(reasons)} To make it the baseline anyway, say why with --reason."
            )
        counts = Counter(case.status for case in run.cases)
        record = BaselineRecord(
            accepted_at=self._now().isoformat(timespec="seconds"),
            commit=commit or self._commit_of(config.source.parent),
            models=run.models,
            models_sha256=run.models_sha256,
            eval_id=label_shaped(run.eval_id) if run.eval_id is not None else None,
            cases=len({case.case_id for case in run.cases}),
            runs=len(run.cases),
            passed=counts["pass"],
            failed=counts["fail"],
            errored=counts["error"],
            cached=sum(case.cached for case in run.cases),
            reason=reason,
            gate_result=result,
            gate_reasons=reasons,
        )
        self._store.write(config.baseline, run, record)
        return record

    def _gate_result(self, config: GateConfig) -> tuple[BaselineGateResult, tuple[str, ...], bool]:
        """What the gate says of the candidate, and whether accepting it needs a reason."""
        if not self._store.exists(config.baseline):
            return "first", (), False
        try:
            outcome = self._gate.decide(config)
        except ValueError as error:
            # The record is committed, so it names files without the local folders above them.
            folder = config.baseline.parent
            return "refused", (str(error).replace(f"{folder}{os.sep}", ""),), True
        changes = outcome.changes
        changed = bool(changes.removed or changes.edited or changes.lost_check)
        return outcome.status, outcome.reasons, changed or not outcome.passed
