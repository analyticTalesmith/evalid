"""Repeats of one suite that were saved as separate runs (US-77, DR-0059)."""

from collections.abc import Sequence

from evalid.domain.evaluation import EvaluationRun


def merge_repeats(label: str, runs: Sequence[tuple[str, EvaluationRun]]) -> EvaluationRun:
    """One run with every case result of the named runs. Raises ValueError if they aren't
    repeats: the same run twice, another model, provider or prompt, or an edited case."""
    first_name, first = runs[0]
    names_by_id: dict[str, str] = {}
    parts: dict[tuple[str, str], str] = {}
    for name, run in runs:
        if run.eval_id is not None:
            if run.eval_id in names_by_id:
                raise ValueError(
                    f"{names_by_id[run.eval_id]} and {name} are the same run, not two repeats."
                )
            names_by_id[run.eval_id] = name
        if run.setup != first.setup:
            raise ValueError(
                f"{first_name} and {name} aren't repeats of one run: their model, provider, "
                "prompt or file format differs, or one of them has only errors."
            )
        for case in run.cases:
            for part, digest in case.definition.parts if case.definition is not None else ():
                if parts.setdefault((case.case_id, part), digest) != digest:
                    raise ValueError(
                        f"{name} isn't a repeat of the files before it: case {case.case_id!r} "
                        "has different inputs or checks."
                    )
    statuses = [run.stopped_at_http_status for _, run in runs]
    times = [run.run_at for _, run in runs if run.run_at is not None]
    return EvaluationRun(
        label,
        None,
        tuple(case for _, run in runs for case in run.cases),
        tuple(sorted({model for _, run in runs for model in run.models})),
        next((status for status in statuses if status is not None), None),
        first.setup,
        first.models_sha256,
        min(times) if len(times) == len(runs) else None,
    )
