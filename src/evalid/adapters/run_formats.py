"""Read a run in any supported format: Promptfoo JSON, JSONL or an Inspect AI log (DR-0047).

The format is chosen from each file, so a baseline and a candidate may differ. The readers
return the same domain objects the Promptfoo readers do, so the services are unchanged. Each
format's reader is imported only when a file needs it, so a command loads only what it reads.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypeVar

from evalid.domain.classification import ClassificationRun
from evalid.domain.evaluation import EvaluationRun
from evalid.domain.means import Measurement, MeasurementData, PromptfooMetric

InputFormat = Literal["promptfoo", "jsonl", "inspect"]
METRIC_NAMES = {"score": "score", "latency": "latency (ms)", "cost": "cost"}
# Inspect writes every log with these two keys first; Promptfoo exports start with `evalId`.
_INSPECT_START = re.compile(r'\A\s*\{\s*"version"\s*:\s*\d+\s*,\s*"status"\s*:')
_SNIFF_BYTES = 4096
T = TypeVar("T")


def run_files(source: Path) -> tuple[Path, ...]:
    """The files to read: the path itself, or every file its name matches if it has a `*`,
    each one a repeat of the same suite (DR-0059). Raises ValueError if none matches."""
    if "*" not in source.name:
        return (source,)
    if "**" in source.name:
        raise ValueError(f"{source.name} has a `**`. Use a single `*`; it matches any characters.")
    found = tuple(sorted(path for path in source.parent.glob(source.name) if path.is_file()))
    if not found:
        raise ValueError(f"No file matches {source}.")
    return found


def _label(source: Path, files: tuple[Path, ...]) -> str:
    if "*" not in source.name:
        return source.stem
    return f"{source.stem} ({len(files)} file{'' if len(files) == 1 else 's'})"


def input_format(source: Path) -> InputFormat:
    """Which format a file is in, from its name and its first bytes, without parsing it."""
    suffix = source.suffix.lower()
    if suffix == ".jsonl":
        return "jsonl"
    if suffix == ".eval":
        return "inspect"
    try:
        with source.open("rb") as handle:
            start = handle.read(_SNIFF_BYTES)
    except OSError:
        return "promptfoo"  # The Promptfoo reader explains what is wrong with the file.
    if start.startswith(b"PK\x03\x04"):
        return "inspect"
    text = start.removeprefix(b"\xef\xbb\xbf").decode("utf-8", errors="replace")
    return "inspect" if _INSPECT_START.match(text) else "promptfoo"


def check_scorer(sources: tuple[Path, ...], scorer: str | None) -> None:
    """`--scorer` is refused unless one of the files is an Inspect log. A missing file is left
    to the reader, which reports it as missing."""
    if scorer is None:
        return
    files = [file for source in sources for file in run_files(source)]
    if not all(file.is_file() for file in files):
        return
    if all(input_format(file) != "inspect" for file in files):
        raise ValueError("--scorer applies to Inspect AI logs; none of the files is one.")


def _as_promptfoo(source: Path, read: Callable[[], T]) -> T:
    """Read a file as a Promptfoo export. If that fails because the file is an Inspect log
    whose keys were reordered after Inspect wrote it, say so rather than blame Promptfoo."""
    try:
        return read()
    except ValueError:
        from evalid.adapters.inspect_log import CONVERT, is_inspect_document

        try:
            document: object = json.loads(source.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, ValueError, RecursionError):
            document = None
        if is_inspect_document(document):
            raise ValueError(
                f"{source.name} looks like an Inspect AI log, but it doesn't start with the "
                "`version` and `status` keys as Inspect writes them. Write it out again with "
                f"`{CONVERT.format(name=source.name)}`."
            ) from None
        raise


class AnyRunReader:
    """Pass, fail and error per case, for `compare` and `gate`."""

    def __init__(self, scorer: str | None = None) -> None:
        self._scorer = scorer

    def read(self, source: Path) -> EvaluationRun:
        """The run in the file, or in every file the name matches, taken as repeats."""
        files = run_files(source)
        if files == (source,):
            return self._read_file(source)
        from evalid.domain.repeats import merge_repeats

        return merge_repeats(
            _label(source, files), [(file.name, self._read_file(file)) for file in files]
        )

    def _read_file(self, source: Path) -> EvaluationRun:
        kind = input_format(source)
        if kind == "jsonl":
            from evalid.adapters.jsonl_cases import jsonl_run

            return jsonl_run(source)
        if kind == "inspect":
            from evalid.adapters.inspect_log import inspect_run

            return inspect_run(source, self._scorer)
        from evalid.adapters.promptfoo_json import PromptfooJsonReader

        return _as_promptfoo(source, lambda: PromptfooJsonReader().read(source))


class AnyMetricReader:
    """One metric per case from a baseline and a candidate, for a paired `means`."""

    def __init__(self, scorer: str | None = None) -> None:
        self._scorer = scorer

    def read(self, baseline: Path, candidate: Path, metric: PromptfooMetric) -> MeasurementData:
        sides = (run_files(baseline), run_files(candidate))
        kinds = {input_format(file) for files in sides for file in files}
        if kinds == {"promptfoo"} and sides == ((baseline,), (candidate,)):
            from evalid.adapters.promptfoo_json import PromptfooMetricReader

            return PromptfooMetricReader().read(baseline, candidate, metric)
        if "inspect" in kinds:
            _require_score(metric)
        measurements: list[Measurement] = []
        left_out: dict[str, int] = {}
        for group, source in (("baseline", baseline), ("candidate", candidate)):
            values, dropped = self.read_one(source, group, metric)
            if not values:
                raise ValueError(
                    f"No case in the {group} file ({source.name}) has a usable {metric}."
                )
            measurements += values
            for reason, count in dropped.items():
                left_out[reason] = left_out.get(reason, 0) + count
        return MeasurementData(
            " vs ".join(map(_label, (baseline, candidate), sides)),
            METRIC_NAMES[metric],
            tuple(measurements),
            tuple(left_out.items()),
        )

    def read_one(
        self, source: Path, group: str, metric: PromptfooMetric
    ) -> tuple[list[Measurement], dict[str, int]]:
        """The values of the metric in the file, or in every file the name matches, and the
        rows left out by reason."""
        files = run_files(source)
        if len(files) > 1:
            from evalid.domain.repeats import merge_repeats

            # Refuses files that aren't repeats.
            merge_repeats(source.stem, [(file.name, self._details(file)) for file in files])
        values: list[Measurement] = []
        left_out: dict[str, int] = {}
        for file in files:
            found, dropped = self._read_file(file, group, metric)
            values += found
            for reason, count in dropped.items():
                left_out[reason] = left_out.get(reason, 0) + count
        return values, left_out

    def _details(self, source: Path) -> EvaluationRun:
        """What ran and how its cases are defined, without needing pass or fail outcomes."""
        kind = input_format(source)
        if kind == "inspect":
            from evalid.adapters.inspect_log import inspect_run_details

            return inspect_run_details(source, self._scorer)
        if kind == "jsonl":
            from evalid.adapters.jsonl_cases import read_jsonl_cases
            from evalid.domain.evaluation import CaseResult

            cases = (
                CaseResult(case.case_id, case.outcome or "error", None, definition=case.definition)
                for case in read_jsonl_cases(source)
            )
            return EvaluationRun(source.stem, None, tuple(cases))
        return AnyRunReader().read(source)

    def _read_file(
        self, source: Path, group: str, metric: PromptfooMetric
    ) -> tuple[list[Measurement], dict[str, int]]:
        kind = input_format(source)
        if kind == "jsonl":
            from evalid.adapters.jsonl_cases import jsonl_measurements

            return jsonl_measurements(source, group, metric)
        if kind == "inspect":
            from evalid.adapters.inspect_log import inspect_measurements

            _require_score(metric)

            return inspect_measurements(source, group, self._scorer)
        from evalid.adapters.promptfoo_json import PromptfooMetricReader

        reader = PromptfooMetricReader()
        return _as_promptfoo(source, lambda: reader.read_side(source, group, metric))


def _require_score(metric: str) -> None:
    if metric != "score":
        raise ValueError(
            f"Inspect AI logs give scores, not {metric}: a sample's total_time includes "
            "scoring, so it isn't the model's latency. Use --metric score."
        )


class AnyClassificationReader:
    """Reference and predicted labels per case. Inspect logs are not read here yet."""

    def read(self, source: Path) -> ClassificationRun:
        kind = input_format(source)
        if kind == "jsonl":
            from evalid.adapters.jsonl_cases import jsonl_classification

            return jsonl_classification(source)
        if kind == "inspect":
            raise ValueError(
                f"{source.name} is an Inspect AI log; classification commands read Promptfoo "
                "exports and JSONL (with `expected` and `predicted`), not Inspect logs yet."
            )
        from evalid.adapters.promptfoo_json import PromptfooClassificationReader

        return _as_promptfoo(source, lambda: PromptfooClassificationReader().read(source))
