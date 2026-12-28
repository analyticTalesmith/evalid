"""Markdown report for judge calibration (US-25, DR-0015). Hashes, never rubric or prompt text."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.domain.agreement import Estimate
from evalid.domain.judge import Fingerprint, JudgeAccuracy, JudgeCalibrationResult


class MarkdownJudgeReportWriter:
    def write(self, result: JudgeCalibrationResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: JudgeCalibrationResult) -> str:
        setup = result.setup
        held = result.holdout
        positive = escape_cell(setup.positive_label)
        confusion = held.confusion
        positives = confusion.hits + confusion.misses
        negatives = confusion.false_alarms + confusion.correct_rejections
        judge_rule = (
            f"rating is {positive}"
            if setup.judge_threshold is None
            else f"score at or above {setup.judge_threshold!r}"
        )
        lines = [
            "# Judge calibration against a human reference",
            "",
            f"**Holdout:** {escape_cell(result.holdout_label)}",
            "",
            "## Judge and reference",
            "",
            "| Item | Value |",
            "|---|---|",
            f"| Judge rater | {escape_cell(setup.judge)} |",
            f"| Judge version | {escape_cell(setup.judge_version)} |",
            f"| Rubric | {_fingerprint(setup.rubric)} |",
            f"| Prompt | {_fingerprint(setup.prompt)} |",
            f"| Reference rater | {escape_cell(setup.reference)} |",
            f"| Positive label | {positive} (every other reference label is negative) |",
            f"| Judge counts as positive when | {judge_rule} |",
            "| Dimension | "
            + ("(none)" if setup.dimension is None else escape_cell(setup.dimension))
            + " |",
            "",
            "Rubric and prompt are identified by size and SHA-256 (CRLF read as LF) only; their "
            "text is not copied here.",
            "",
            "## Held-out sample",
            "",
            f"- {held.cases} held-out cases with both a judge and a reference rating: "
            f"{positives} reference positive, {negatives} negative "
            f"(prevalence {positives / held.cases:.1%}).",
            f"- Excluded: {held.missing_reference} with no reference rating, "
            f"{held.missing_judge} with no judge rating.",
            "- " + _separation(result),
        ]
        if result.other_raters:
            lines.append(
                "- Other raters in the file, not used: "
                + ", ".join(escape_cell(rater) for rater in result.other_raters)
                + "."
            )
        lines.append("")
        lines.extend(f"- **Warning:** {warning}" for warning in result.warnings)
        if result.warnings:
            lines.append("")
        lines.extend(
            [
                "## Confusion counts (held-out)",
                "",
                "| Reference | Judge positive | Judge negative |",
                "|---|---:|---:|",
                f"| {positive} | {confusion.hits} | {confusion.misses} |",
                f"| not {positive} | {confusion.false_alarms} | {confusion.correct_rejections} |",
                "",
                "## Held-out accuracy",
                "",
                "| Measure | Value | Interval | Meaning |",
                "|---|---:|---|---|",
                _row(
                    "Hit rate (sensitivity)",
                    held.hit_rate,
                    "Share of reference positives the judge flags",
                ),
                _row(
                    "False-alarm rate",
                    held.false_alarm_rate,
                    "Share of reference negatives the judge flags",
                ),
                _row(
                    "Precision",
                    held.precision,
                    "Share of judge flags that are reference "
                    "positives; depends on this holdout's prevalence",
                ),
                _row("Accuracy", held.accuracy, "Share of cases where judge and reference agree"),
                "| Cohen's kappa | "
                + (
                    "undefined | none | "
                    if held.kappa is None
                    else f"{held.kappa.estimate:.3f} | {_interval(held.kappa, False)} | "
                )
                + "Chance-corrected agreement with the reference |",
                "| Youden's J | "
                + ("undefined" if held.youden_j is None else f"{held.youden_j:.3f}")
                + " | none | Hit rate minus false-alarm rate; a corrected pass rate needs it "
                "above 0 |",
                "",
            ]
        )
        notes = [
            note
            for note in (
                held.kappa.note if held.kappa else held.kappa_note,
                "A rate shown as undefined has no cases to divide by."
                if None in (held.hit_rate, held.false_alarm_rate, held.precision)
                else None,
            )
            if note
        ]
        lines.extend([f"- {note}" for note in notes] + ([""] if notes else []))
        lines.extend(
            [
                "## Errors to review",
                "",
                f"- Missed ({len(held.misses)}): " + _ids(held.misses),
                f"- False alarms ({len(held.false_alarms)}): " + _ids(held.false_alarms),
                "",
            ]
        )
        if result.by_case_type:
            lines.extend(
                [
                    "## By case type (descriptive)",
                    "",
                    "| Case type | Hits | Misses | False alarms | Correct rejections "
                    "| Hit rate | False-alarm rate |",
                    "|---|---:|---:|---:|---:|---|---|",
                    *(
                        f"| {escape_cell(row.case_type)} | {row.confusion.hits} "
                        f"| {row.confusion.misses} | {row.confusion.false_alarms} "
                        f"| {row.confusion.correct_rejections} | {_rate(row.hit_rate)} "
                        f"| {_rate(row.false_alarm_rate)} |"
                        for row in result.by_case_type
                    ),
                    "",
                ]
            )
        lines.extend(["## Order check", ""])
        check = result.order_check
        if check is None:
            lines.append(
                "No order check was run. Pass `--order-check RATER` with the judge's ratings "
                "from a run with the presentation order changed."
            )
        else:
            lines.append(
                f"Against {escape_cell(check.rater)}, the judge's verdict changed on "
                f"{check.flips} of {check.cases} cases ({_rate(check.flip_rate)}). "
                f"Positive only in the original order: {check.positive_only_original}; only "
                f"after reordering: {check.positive_only_reordered}; exact McNemar "
                f"p = {check.p_value:.3g} for a one-directional shift."
            )
        lines.append("")
        lines.extend(_calibration(result))
        lines.extend(
            [
                "## Interpretation limits",
                "",
                "- Agreement with the reference is not proof of validity. It shows the judge "
                "reproduces these reference labels on these cases; the reference may itself be "
                "wrong, and the cases may not represent future use. Check the reference's own "
                "reliability with `evalid agreement` first.",
                "- These figures belong to this judge version, rubric and prompt (identified by "
                "the hashes above; CRLF is read as LF). Any change to them needs a new held-out "
                "check.",
                "- Precision and accuracy depend on this holdout's prevalence. Hit and "
                "false-alarm rates do not, but they can differ with case mix (see the case-type "
                "rows); using them elsewhere assumes a similar mix of cases.",
                "- Case-type rows are descriptive; small groups are noisy and no test is made "
                "across them.",
                "- The order check covers only the order change that was run.",
            ]
        )
        return "\n".join(lines) + "\n"


def _fingerprint(item: Fingerprint) -> str:
    return f"{escape_cell(item.name)} ({item.size} bytes), SHA-256 `{item.sha256}`"


def _separation(result: JudgeCalibrationResult) -> str:
    if result.calibration is None or result.calibration_label is None:
        return (
            "No calibration file was given, so the tool could not check that held-out cases "
            "were kept out of building or tuning the judge (`--calibration`)."
        )
    return (
        f"The calibration file ({escape_cell(result.calibration_label)}, "
        f"{result.calibration.cases} cases) and the holdout share no case ID in this dimension."
    )


def _row(name: str, estimate: Estimate | None, meaning: str) -> str:
    if estimate is None:
        return f"| {name} | undefined | none | {meaning} |"
    return f"| {name} | {estimate.estimate:.1%} | {_interval(estimate, True)} | {meaning} |"


def _interval(estimate: Estimate, percent: bool) -> str:
    if estimate.lower is None or estimate.upper is None:
        return "none (see note)"
    if percent:
        return f"[{estimate.lower:.1%}, {estimate.upper:.1%}] ({estimate.method})"
    return f"[{estimate.lower:.3f}, {estimate.upper:.3f}] ({estimate.method})"


def _rate(estimate: Estimate | None) -> str:
    if estimate is None or estimate.lower is None or estimate.upper is None:
        return "undefined"
    return f"{estimate.estimate:.1%} [{estimate.lower:.1%}, {estimate.upper:.1%}]"


def _ids(cases: tuple[str, ...]) -> str:
    return ", ".join(escape_cell(case) for case in cases) or "none"


def _calibration(result: JudgeCalibrationResult) -> list[str]:
    tuned: JudgeAccuracy | None = result.calibration
    if tuned is None:
        return []
    confusion = tuned.confusion
    hit = "undefined" if tuned.hit_rate is None else f"{tuned.hit_rate.estimate:.1%}"
    alarm = (
        "undefined" if tuned.false_alarm_rate is None else f"{tuned.false_alarm_rate.estimate:.1%}"
    )
    return [
        "## Calibration set (optimistic)",
        "",
        f"{tuned.cases} calibration cases: hits {confusion.hits}, misses {confusion.misses}, "
        f"false alarms {confusion.false_alarms}, correct rejections "
        f"{confusion.correct_rejections}; hit rate {hit}, false-alarm rate {alarm}. Point "
        "values only: the judge, rubric or prompt may have been tuned on these cases, so they "
        "are optimistic.",
        "",
    ]
