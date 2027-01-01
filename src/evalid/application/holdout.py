"""Split a suite once, then compare runs on its development cases (attempts) or its held-out
cases (verdicts), logging every use (US-71, DR-0052)."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime
from fractions import Fraction
from pathlib import Path

from evalid.domain.analysis import SHOWN_SAFE, ComparisonResult
from evalid.domain.evaluation import EvaluationRun
from evalid.domain.holdout import (
    WITHHELD,
    CandidateResult,
    HoldoutManifest,
    HoldoutResult,
    HoldoutSplit,
    LogEntry,
    Phase,
)
from evalid.domain.interpretation import confidence_text
from evalid.domain.ports import (
    ComparisonAnalyzer,
    EvaluationRunReader,
    HoldoutManifestStore,
    HoldoutReportWriter,
)
from evalid.statistics.graphical import (
    graphical_procedure,
    holm_graph,
    noninferiority_then_improvement_graph,
)
from evalid.statistics.holdout import split_cases


class HoldoutService:
    def __init__(
        self,
        reader: EvaluationRunReader,
        analyzer: ComparisonAnalyzer,
        report_writer: HoldoutReportWriter,
        store: HoldoutManifestStore,
        digest: Callable[[Path], str],
        now: Callable[[], datetime],
    ) -> None:
        self._reader = reader
        self._analyzer = analyzer
        self._report_writer = report_writer
        self._store = store
        self._digest = digest
        self._now = now

    def split(
        self,
        run_source: Path,
        fraction: float,
        seed: int,
        max_verdicts: int,
        confidence: float,
        margin: float | None,
        manifest: Path,
    ) -> HoldoutSplit:
        run = self._reader.read(run_source)
        split = split_cases(
            (case.case_id for case in run.cases), fraction, seed, max_verdicts, confidence, margin
        )
        self._store.create(manifest, split.manifest)
        return split

    def use(
        self,
        phase: Phase,
        manifest_source: Path,
        baseline_source: Path,
        candidate_sources: Sequence[Path],
        report: Path,
        bootstrap_iterations: int,
        seed: int,
        repeated: bool,
        confidence_level: float | None = None,
        margin: float | None = None,
    ) -> HoldoutResult:
        """Compare on one side of the split, write the report, then log the use.

        An attempt takes one candidate. A verdict takes one or more; they share the verdict's
        error rate by Holm's procedure, as a graphical procedure when the split fixed a margin
        (DR-0053). A verdict always uses the confidence and margin fixed at the split; an
        attempt may set its own. With repeated runs, readings use a paired t interval on
        per-case pass-rate differences (DR-0054). The use is logged only once the
        report is written, so a failed write spends nothing."""
        if phase == "attempt" and len(candidate_sources) != 1:
            raise ValueError("An attempt compares exactly one candidate with the baseline.")
        if not candidate_sources:
            raise ValueError("A verdict needs at least one candidate.")
        if phase == "verdict" and repeated and len(candidate_sources) > 1:
            raise ValueError(
                "A verdict on several candidates needs one run per case for now: with "
                "--repeated, no interval Evalid has keeps the error rate within its bound at the "
                "confidence levels Holm's procedure reaches when a few cases break badly "
                "(DR-0053). Give one candidate per verdict."
            )
        names = [source.name for source in candidate_sources]
        if len(set(names)) != len(names):
            raise ValueError(
                "Two candidates have the same file name; the report names candidates by file "
                "name, so rename one."
            )
        with self._store.lock(manifest_source):
            manifest = self._store.read(manifest_source)
            if phase == "verdict" and manifest.uses("verdict") >= manifest.max_verdicts:
                raise ValueError(
                    f"All {manifest.max_verdicts} verdicts this holdout allows have been used. "
                    "Reusing it would let chance pass for improvement; make a new holdout from "
                    "new cases with `evalid holdout split`."
                )
            baseline = self._reader.read(baseline_source)
            candidates = [self._reader.read(source) for source in candidate_sources]
            held, development = set(manifest.holdout), set(manifest.development)
            if phase == "verdict":
                _require_whole_holdout((baseline, *candidates), held)
            seen = {c.case_id for run in (baseline, *candidates) for c in run.cases}
            if phase == "verdict":
                asked = manifest.confidence
                confidence = 1 - (1 - asked) / manifest.max_verdicts
                used_margin = manifest.margin
            else:
                asked = confidence = (
                    manifest.confidence if confidence_level is None else confidence_level
                )
                used_margin = manifest.margin if margin is None else margin
            keep = held if phase == "verdict" else development
            compared: dict[tuple[int, float], ComparisonResult] = {}

            def compare_at(index: int, level: float) -> ComparisonResult:
                if (index, level) not in compared:
                    compared[index, level] = self._analyzer.compare(
                        _only(baseline, keep),
                        _only(candidates[index], keep),
                        level,
                        bootstrap_iterations,
                        seed,
                        used_margin,
                        repeated,
                    )
                return compared[index, level]

            levels = (
                verdict_levels(len(candidates), 1 - confidence, used_margin is not None, compare_at)
                if phase == "verdict"
                else [confidence]
            )
            results = tuple(
                CandidateResult(
                    names[index],
                    level,
                    _without_cases(compare_at(index, level))
                    if phase == "verdict"
                    else compare_at(index, level),
                )
                for index, level in enumerate(levels)
            )
            ignored = len(held & seen) if phase == "attempt" else 0
            exposed = sum(e.kind == "attempt" and e.ignored_holdout_cases > 0 for e in manifest.log)
            number = max((e.number for e in manifest.log if e.kind == phase), default=0) + 1
            attempts = manifest.uses("attempt")
            unlisted = len(seen - held - development)
            result = HoldoutResult(
                phase,
                number,
                manifest.max_verdicts if phase == "verdict" else None,
                confidence,
                attempts,
                ignored,
                exposed,
                unlisted,
                results,
                _notes(
                    phase,
                    number,
                    manifest,
                    asked,
                    confidence,
                    len(results),
                    attempts,
                    ignored,
                    exposed,
                    unlisted,
                ),
            )
            self._report_writer.write(result, report)
            at = self._now().isoformat(timespec="seconds")
            entries = tuple(
                LogEntry(
                    phase,
                    number,
                    at,
                    candidate.name,
                    self._digest(source),
                    candidate.comparison.decision.interval.estimate,
                    candidate.comparison.decision.verdict,
                    candidate.tested_at,
                    used_margin,
                    ignored,
                )
                for candidate, source in zip(results, candidate_sources, strict=True)
            )
            self._store.save(manifest_source, replace(manifest, log=(*manifest.log, *entries)))
            return result


def verdict_levels(
    count: int,
    alpha: float,
    has_margin: bool,
    compare_at: Callable[[int, float], ComparisonResult],
) -> list[float]:
    """The confidence each of `count` candidates is finally tested at, sharing `alpha` by
    Holm's procedure, or with a margin by a graphical procedure that tests each candidate's
    non-inferiority before its improvement (Bretz et al. 2009; DR-0053). `compare_at(i, c)`
    compares candidate i with the baseline at confidence c."""
    graph = noninferiority_then_improvement_graph(count) if has_margin else holm_graph(count)

    def rejects(hypothesis: int, share: Fraction) -> bool:
        verdict = compare_at(hypothesis % count, 1 - float(share) * alpha).decision.verdict
        if has_margin and hypothesis < count:  # non-inferiority
            return verdict in SHOWN_SAFE
        return verdict == "improved"

    outcome = graphical_procedure(graph, rejects)
    shares = (
        [
            outcome.levels[count + i] if outcome.rejected[i] else outcome.levels[i]
            for i in range(count)
        ]
        if has_margin
        else list(outcome.levels)
    )
    return [1 - float(share) * alpha for share in shares]


def _require_whole_holdout(runs: Sequence[EvaluationRun], held: set[str]) -> None:
    """A verdict needs a pass or fail on every held-out case in both runs: a result on part of
    the holdout, whether cases are missing or errored, is not a holdout result."""
    for run in runs:
        missing = held - {case.case_id for case in run.cases}
        errored = {c.case_id for c in run.cases if c.case_id in held and c.status == "error"}
        if missing or errored:
            problem = f"lacks {len(missing)}" if missing else f"has errors on {len(errored)}"
            raise ValueError(
                f"{run.label} {problem} of the {len(held)} held-out cases. A result on part of "
                "the holdout is not a holdout result; rerun those cases so every held-out case "
                "has a pass or fail."
            )


def _only(run: EvaluationRun, keep: set[str]) -> EvaluationRun:
    return EvaluationRun(run.label, run.eval_id, tuple(c for c in run.cases if c.case_id in keep))


def _without_cases(comparison: ComparisonResult) -> ComparisonResult:
    """A verdict shows counts and intervals, never which held-out case passed or failed: that
    would teach an agent the holdout, one verdict at a time."""
    repeats = comparison.repeats
    if repeats is not None:
        repeats = replace(
            repeats,
            baseline_flaky_case_ids=(WITHHELD,) * len(repeats.baseline_flaky_case_ids),
            candidate_flaky_case_ids=(WITHHELD,) * len(repeats.candidate_flaky_case_ids),
        )
    return replace(comparison, drilldown=None, repeats=repeats)


def _notes(
    phase: Phase,
    number: int,
    manifest: HoldoutManifest,
    asked: float,
    confidence: float,
    count: int,
    attempts: int,
    ignored: int,
    exposed: int,
    unlisted: int,
) -> tuple[str, ...]:
    notes: list[str] = []
    if phase == "attempt":
        notes.append(
            f"Attempt {number} on the development cases. This is a reading, not a verdict: "
            "when several variants are tried on the same cases, the best one's improvement is "
            "overstated. Ask for a verdict on the holdout with `evalid holdout verdict`."
        )
        if ignored:
            notes.append(
                f"The runs included {ignored} held-out cases; their results were ignored here, "
                "and this is logged. Running the system on the holdout shows it to whoever "
                "ran it, so keep held-out cases out of tuning runs."
            )
    else:
        alpha, m = 1 - asked, manifest.max_verdicts
        level = confidence_text(confidence)
        bound = (
            "The bound holds only if the agent did not see held-out results while choosing "
            f"the {'candidates' if count > 1 else 'candidate'}: not in its own runs, and not "
            "from earlier holdout verdicts."
        )
        if m == 1:
            notes.append(
                f"The only verdict this holdout allows, tested at {level} confidence: the chance "
                f"that it shows a false improvement is at most {confidence_text(alpha)} "
                f"(nominal). {bound}"
            )
        else:
            notes.append(
                f"Verdict {number} of {m} this holdout allows, each tested at {level} "
                f"confidence (Bonferroni over the {m} allowed), so the chance that any of them "
                f"shows a false improvement is at most {confidence_text(alpha)} (nominal). "
                f"{bound}"
            )
        if count > 1:
            margin = manifest.margin
            procedure = (
                "Holm's step-down procedure"
                if margin is None
                else "a graphical Holm procedure that tests each candidate's non-inferiority "
                "before its improvement (Bretz et al. 2009)"
            )
            notes.append(
                f"The {count} candidates share this verdict's {confidence_text(1 - confidence)} "
                f"by {procedure}, so the chance that any of them is falsely shown "
                f"{'better' if margin is None else 'better or not worse'} stays within it "
                "(nominal). Each candidate is shown at the confidence it was finally tested at, so "
                "the intervals are not simultaneous, and a worse reading is descriptive, as is the "
                "upper side of an equivalent one. The "
                "candidates were not compared with each other, so this does not show which one "
                "is best."
            )
        tried = (
            "1 development attempt was"
            if attempts == 1
            else f"{attempts} development attempts were"
        )
        notes.append(f"{tried} logged before this verdict.")
        if exposed:
            notes.append(
                f"{exposed} of those attempts ran on held-out cases too, so the agent may have "
                "seen held-out results; the bound above may not hold."
            )
        notes.append(
            "Per-case results on the holdout are withheld: showing which held-out cases passed "
            "would teach the holdout to whoever reads the report."
        )
        notes.append(
            "The holdout is sealed for honest use. The seal catches an accidental or casual edit "
            "to the split, but anyone can recompute it, and the log is not sealed; anyone with "
            "the files can read the held-out cases, edit the log, or split again at another "
            "path. Only keeping the holdout out of the agent's reach makes it truly sealed."
        )
    if unlisted:
        notes.append(
            f"{unlisted} cases in the runs are in neither list of the split (added after it?) "
            "and were ignored."
        )
    return tuple(notes)
