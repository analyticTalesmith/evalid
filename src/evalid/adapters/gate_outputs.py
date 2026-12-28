"""Gate outputs: Markdown report, JSON summary, all-or-nothing files, GitHub Actions hooks."""

import json
import os
import tempfile
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from evalid.adapters.markdown_report import MarkdownReportWriter, decision_lines
from evalid.adapters.markdown_text import escape_cell
from evalid.domain.baseline import BaselineRecord
from evalid.domain.gate import GATE_RESULTS, GateOutcome
from evalid.domain.gate_limits import LimitCheck
from evalid.domain.interpretation import confidence_text

_BLOCKS_ON = {
    "regression": "regression",
    "not_shown_safe": "anything not shown safe, including inconclusive",
}


class MarkdownGateReportRenderer:
    def render(self, outcome: GateOutcome) -> str:
        body = MarkdownReportWriter().render(outcome.result)
        title, _, rest = body.partition("\n")
        return (
            "\n".join(
                [
                    title,
                    "",
                    *_settings_lines(outcome),
                    *_limit_lines(outcome),
                    *_critical_lines(outcome),
                    *_critical_check_lines(outcome),
                ]
            )
            + rest
        )

    def render_brief(self, outcome: GateOutcome) -> str:
        """Settings and decision only: no case IDs or tags, for widely visible summaries."""
        lines = [
            f"# Evaluation gate: {escape_cell(outcome.config.name)}",
            "",
            *_settings_lines(outcome),
            *_limit_lines(outcome),
            *decision_lines(outcome.result.decision),
            "",
            "Case-level detail is in the full report.",
        ]
        return "\n".join(lines) + "\n"


def _settings_lines(outcome: GateOutcome) -> list[str]:
    config = outcome.config
    return [
        "## Gate settings",
        "",
        f"- Consumer: {escape_cell(config.name)}",
        f"- Config: {escape_cell(config.source.name)}",
        *_baseline_lines(outcome.baseline_record),
        *(
            [f"- Candidate: ran on {', '.join(map(escape_cell, outcome.candidate_models))}"]
            if outcome.candidate_models
            else []
        ),
        f"- Margin: {config.margin * 100:.1f} percentage points",
        f"- Design: {'repeated runs per case' if config.repeated else 'one run per case'}",
        f"- Confidence level: {confidence_text(config.confidence_level)}",
        f"- Blocks on: {_BLOCKS_ON[config.block_on]}",
        *(
            [f"- Critical cases: {outcome.critical.case_count}"]
            if outcome.critical is not None
            else []
        ),
        *(
            [f"- Critical checks: {', '.join(map(escape_cell, config.critical_checks))}"]
            if config.critical_checks
            else []
        ),
        f"- Cases left out because of errors: {outcome.result.excluded_error_pairs}",
        *(
            [
                f"- Candidate runs missing: {outcome.missing_candidate_runs}. If the candidate "
                "repeats cases less by design, declare `candidate_repeats` in the config."
            ]
            if outcome.missing_candidate_runs
            else []
        ),
        *_change_lines(outcome),
        f"- Gate result: {GATE_RESULTS[outcome.status]}",
        *(f"  - {escape_cell(reason)}" for reason in outcome.reasons),
        "",
    ]


_GATE_HAD = {
    "warning": "passed this baseline with a warning",
    "blocked": "blocked this baseline",
    "refused": "refused to compare this baseline",
}


def _baseline_lines(record: BaselineRecord | None) -> list[str]:
    """When and from what the baseline was accepted, and what the gate said of it then: a
    baseline accepted over a regression would otherwise look like any other."""
    if record is None:
        return ["- Baseline: no acceptance record (`evalid baseline accept` writes one)"]
    at = f" at commit {escape_cell(record.commit)}" if record.commit else ""
    ran = f"; ran on {', '.join(map(escape_cell, record.models))}" if record.models else ""
    lines = [f"- Baseline: accepted {escape_cell(record.accepted_at)}{at}{ran}"]
    if record.gate_result == "first":
        lines.append("  - The first baseline here: it wasn't compared with an earlier one")
    if had := _GATE_HAD.get(record.gate_result):
        why = escape_cell(" ".join(record.gate_reasons))
        lines.append(f"  - The gate had {had} against the one before: {why}")
    if record.reason is not None:
        lines.append(f"  - Reason given for accepting it: {escape_cell(record.reason)}")
    return lines


def _change_lines(outcome: GateOutcome) -> list[str]:
    changes = outcome.changes
    counts = (
        ("Cases added since the baseline", changes.added),
        ("Cases removed since the baseline", changes.removed),
        ("Cases edited since the baseline", changes.edited),
        ("Cases that couldn't be checked for edits", changes.not_checked),
        ("Cases that read files, whose contents aren't checked", changes.reads_files),
        ("Candidate responses from a cache", outcome.cached_candidate_runs),
    )
    return [f"- {name}: {number}" for name, number in counts if number]


def _limit_lines(outcome: GateOutcome) -> list[str]:
    if not outcome.limits:
        return []
    rows = [
        f"| {check.metric.capitalize()} | {check.baseline_mean:,.4g} | {check.candidate_mean:,.4g} "
        f"| {check.text(check.change)} ({check.interval_text}) | {check.limit_text} "
        f"| {check.cases} | {check.status} |"
        for check in outcome.limits
    ]
    notes = {
        "latency": "Latency's change is the typical case's (geometric mean), so a slowdown in a "
        "few cases shows mainly in the means. It also depends on when and where each run ran.",
        "cost": "Cost's change is the ratio of the means.",
        "score": "Score's change is the difference between the means. Its interval also "
        "allows for one case, not in the runs, that falls from the top score to zero.",
    }
    return [
        "## Limits",
        "",
        "| Metric | Baseline mean | Candidate mean | Change | Limit | Cases | Result |",
        "|---|---:|---:|---|---:|---:|---|",
        *rows,
        "",
        " ".join(notes[check.metric] for check in outcome.limits),
        "",
    ]


def _critical_lines(outcome: GateOutcome) -> list[str]:
    """Which critical cases failed. Full report only: these are case IDs."""
    critical = outcome.critical
    if critical is None:
        return []
    heading = ["## Critical cases", "", f"Tags: {', '.join(map(escape_cell, critical.tags))}", ""]
    if critical.clean:
        return [
            *heading,
            f"All {critical.case_count} critical cases passed. That covers these cases only; "
            "it doesn't show a zero failure rate.",
            "",
        ]
    rows = [(case_id, "failed") for case_id in critical.failed_case_ids]
    rows += [(case_id, "error") for case_id in critical.errored_case_ids]
    rows += [(case_id, "missing run") for case_id in critical.missing_run_case_ids]
    rows += [(case_id, "removed") for case_id in critical.removed_case_ids]
    rows += [(case_id, "edited") for case_id in critical.edited_case_ids]
    rows += [(case_id, "not checked for edits") for case_id in critical.lost_check_case_ids]
    return [
        *heading,
        "| Case | Candidate |",
        "|---|---|",
        *(f"| {escape_cell(case_id)} | {outcome_text} |" for case_id, outcome_text in rows),
        "",
    ]


def _critical_check_lines(outcome: GateOutcome) -> list[str]:
    """Which cases tripped a critical check. Full report only: these are case IDs."""
    checks = outcome.critical_checks
    if not checks:
        return []
    lines = ["## Critical checks", ""]
    lines += [
        f"- {escape_cell(check.name)}: passed on all {check.case_count} cases that run it. That "
        "doesn't show a zero failure rate."
        for check in checks
        if check.clean
    ]
    lines += [
        f"- {escape_cell(check.name)}: no longer runs on any case."
        for check in checks
        if check.case_count == 0
    ]
    rows = [
        f"| {escape_cell(check.name)} | {escape_cell(case_id)} | {result} |"
        for check in checks
        for case_ids, result in (
            (check.failed_case_ids, "failed"),
            (check.not_run_case_ids, "not run"),
            (check.removed_case_ids, "removed"),
        )
        for case_id in case_ids
    ]
    if rows:
        blank = [""] if lines[-1] else []
        lines += [*blank, "| Check | Case | Candidate |", "|---|---|---|", *rows]
    return [*lines, ""]


class JsonGateSummaryRenderer:
    """Aggregate-only, machine-readable summary; no prompts, outputs or case content."""

    def render(self, outcome: GateOutcome) -> str:
        result = outcome.result
        interval = result.pass_rate_difference_interval
        record = outcome.baseline_record
        summary: dict[str, object] = {
            "consumer": outcome.config.name,
            "verdict": result.decision.verdict,
            "passed": outcome.passed,
            "status": outcome.status,
            "reasons": list(outcome.reasons),
            "explanation": result.decision.explanation,
            "paired_cases": result.paired_count,
            "excluded_cases": result.excluded_error_pairs,
            "missing_candidate_runs": outcome.missing_candidate_runs,
            "suite_changes": asdict(outcome.changes),
            "cached_candidate_responses": outcome.cached_candidate_runs,
            "candidate_models": list(outcome.candidate_models),
            "baseline": None if record is None else asdict(record),
            "difference": {
                "estimate": interval.estimate,
                "lower": interval.lower,
                "upper": interval.upper,
                "confidence_level": interval.confidence_level,
                "method": interval.method,
            },
            "settings": {
                "margin": outcome.config.margin,
                "repeated": outcome.config.repeated,
                "confidence_level": outcome.config.confidence_level,
                "bootstrap_iterations": outcome.config.bootstrap_iterations,
                "seed": outcome.config.seed,
                "block_on": outcome.config.block_on,
                "critical_tags": list(outcome.config.critical_tags),
                "critical_checks": list(outcome.config.critical_checks),
                "candidate_repeats": outcome.config.candidate_repeats,
                "allow_case_changes": outcome.config.allow_case_changes,
            },
        }
        if outcome.limits:
            summary["limits"] = [_limit_summary(check) for check in outcome.limits]
        critical = outcome.critical
        if critical is not None:
            summary["critical"] = {
                "tags": list(critical.tags),
                "cases": critical.case_count,
                "failed": len(critical.failed_case_ids),
                "errored": len(critical.errored_case_ids),
                "cases_missing_runs": len(critical.missing_run_case_ids),
                "removed": len(critical.removed_case_ids),
                "edited": len(critical.edited_case_ids),
                "not_checked_for_edits": len(critical.lost_check_case_ids),
                "baseline_failed_or_errored": critical.baseline_failed_or_errored,
            }
        if outcome.critical_checks:
            summary["critical_checks"] = [
                {
                    "name": check.name,
                    "cases": check.case_count,
                    "failed": len(check.failed_case_ids),
                    "not_run": len(check.not_run_case_ids),
                    "removed": len(check.removed_case_ids),
                    "baseline_failed": check.baseline_failed,
                }
                for check in outcome.critical_checks
            ]
        return json.dumps(summary, indent=2) + "\n"


def _limit_summary(check: LimitCheck) -> dict[str, object]:
    fields = asdict(check)
    limit = fields.pop("limit")
    return {"name": limit["name"], "limit": limit["value"], **fields}


class AtomicFileStore:
    """Write a set of files all or nothing: stage beside each target, then replace."""

    def remove(self, paths: Sequence[Path]) -> None:
        for path in paths:
            path.unlink(missing_ok=True)

    def replace_all(self, files: Sequence[tuple[Path, str]]) -> None:
        created: list[Path] = []
        staged: list[tuple[Path, Path]] = []
        try:
            for target, text in files:
                created.extend(_make_parents(target.parent))
                # A fresh, exclusively created name: a file or link planted at a predictable
                # staging name can never redirect the write (DR-0038).
                handle, name = tempfile.mkstemp(
                    dir=target.parent, prefix=f".{target.name}.", suffix=".partial"
                )
                staging = Path(name)
                staged.append((staging, target))
                with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
                    stream.write(text)
        except OSError:
            for staging, _ in staged:
                staging.unlink(missing_ok=True)
            for directory in reversed(created):
                directory.rmdir()
            raise
        replaced: list[tuple[Path, bytes | None]] = []
        try:
            for staging, target in staged:
                original = target.read_bytes() if target.is_file() else None
                os.replace(staging, target)
                replaced.append((target, original))
        except OSError:
            for target, original in replaced:
                if original is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(original)
            raise
        finally:
            for staging, _ in staged:
                staging.unlink(missing_ok=True)


def _make_parents(directory: Path) -> list[Path]:
    """Create missing folders, returning those created (outermost first)."""
    missing = [folder for folder in (directory, *directory.parents) if not folder.exists()]
    missing.reverse()
    for folder in missing:
        folder.mkdir()
    return missing


def annotation(level: str, title: str, message: str) -> str:
    """A GitHub Actions workflow command, escaped as the runner expects so no text can end the
    title or start another command."""
    text = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    name = title.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    name = name.replace(":", "%3A").replace(",", "%2C")
    return f"::{level} title={name}::{text}"


class GitHubActionsPublisher:
    """Append the verdict to GITHUB_OUTPUT and a brief summary to GITHUB_STEP_SUMMARY, and
    annotate the run when the gate passes with a warning, since its check stays green."""

    def __init__(
        self,
        output_file: Path | None,
        step_summary_file: Path | None,
        annotations: TextIO | None = None,
    ) -> None:
        self._output_file = output_file
        self._step_summary_file = step_summary_file
        self._annotations = annotations

    def publish(self, outcome: GateOutcome, brief: str) -> None:
        if self._output_file is not None:
            lines = [
                self._line("verdict", outcome.result.decision.verdict),
                self._line("status", outcome.status),
                self._line("passed", "true" if outcome.passed else "false"),
                self._line("report", outcome.config.report.as_posix()),
                self._line("summary", outcome.config.summary.as_posix()),
            ]
            with self._output_file.open("a", encoding="utf-8") as handle:
                handle.write("".join(lines))
        if self._step_summary_file is not None:
            with self._step_summary_file.open("a", encoding="utf-8") as handle:
                handle.write(brief + "\n")
        if self._annotations is not None and outcome.status == "warning":
            title = f"Evalid gate {outcome.config.name}"
            line = annotation("warning", title, " ".join(outcome.reasons))
            # A Windows runner's cp1252 stream can't show every name; escape what it can't.
            encoding = self._annotations.encoding or "utf-8"
            print(
                line.encode(encoding, "backslashreplace").decode(encoding), file=self._annotations
            )

    @staticmethod
    def _line(key: str, value: str) -> str:
        if "\n" in value or "\r" in value:
            raise ValueError(f"Refusing to write GitHub output {key}: the value has a line break.")
        return f"{key}={value}\n"
