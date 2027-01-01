"""Local Markdown comparison report adapter."""

from pathlib import Path

from evalid.adapters.markdown_text import escape_cell, write_report
from evalid.adapters.report_text import failure_bound_sentence
from evalid.domain.analysis import (
    CaseChange,
    ComparisonResult,
    Drilldown,
    FailureBound,
    MarginDecision,
    RepeatSummary,
    RunSummary,
)
from evalid.domain.holdout import WITHHELD
from evalid.domain.interpretation import confidence_text

_VERDICT_LABELS = {
    "improved": "Improved",
    "equivalent": "Equivalent (within the margin either way)",
    "non_inferior": "Not worse (within the margin)",
    "regressed": "Regressed",
    "inconclusive": "Inconclusive",
}


class MarkdownReportWriter:
    def write(self, result: ComparisonResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: ComparisonResult) -> str:
        lines = [
            "# Local evaluation comparison",
            "",
            f"**Baseline:** {escape_cell(result.baseline.label)}",
            f"**Candidate:** {escape_cell(result.candidate.label)}",
            "",
            *decision_lines(result.decision),
            *_warning_lines(result),
            "## Pass rates",
            "",
            "| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |",
            "|---|---:|---:|---:|---:|---:|---:|",
            self._summary_row(result.baseline),
            self._summary_row(result.candidate),
            "",
            *_paired_binary_lines(result),
            *(_repeat_lines(result.repeats) if result.repeats is not None else []),
            *(_drilldown_lines(result.drilldown) if result.drilldown is not None else []),
            "## Plain-language summary",
            "",
            _plain_language_summary(result),
            "",
            *(
                (
                    "The p-value is not the probability that either system is better. "
                    "It does not measure practical value or construct validity.",
                    "",
                )
                if result.mcnemar is not None
                else ()
            ),
            *_failure_bound_lines(result.candidate_failure_bound, result.repeats is not None),
            "## Paired score comparison",
            "",
        ]
        if result.score_interval is None:
            lines.append(
                result.score_unavailable_reason or "No paired score interval was calculated."
            )
        else:
            score = result.score_interval
            lines.extend(
                [
                    f"- Complete numeric score pairs: {score.pair_count}",
                    f"- Mean score difference (candidate − baseline): {score.mean_difference:+.3f}",
                    f"- {confidence_text(score.confidence_level)} paired-bootstrap percentile "
                    f"interval: [{score.lower:+.3f}, {score.upper:+.3f}]",
                    f"- Resampling: case pairs; {score.iterations:,} iterations; seed {score.seed}",
                ]
            )
        lines.extend(
            [
                "",
                "## Interpretation limits",
                "",
                (
                    "- The Wilson interval describes sampling uncertainty for these cases; "
                    "it does not establish that they represent future use."
                ),
                (
                    "- McNemar uses discordant, aligned binary outcomes. It does not choose an "
                    "acceptable error cost or practical improvement threshold."
                ),
                (
                    "- Each case's repeats were averaged into one pass rate, and the interval is "
                    "a paired t interval on the per-case differences. It is approximate on few "
                    "cases, least accurate when a few cases change sharply; no repeated-run "
                    "verdict is given below 20 cases."
                    if result.repeats is not None
                    else "- The difference interval and the score bootstrap treat cases as "
                    "independent, representative samples. Repeated runs of a case need "
                    "--repeated, which averages each case's runs into one pass rate."
                ),
                (
                    "- A verdict is only as good as its margin: the margin must be chosen "
                    "before seeing results, and changing it afterwards invalidates the verdict."
                ),
                (
                    "- An evaluation result does not by itself establish reliability, validity, "
                    "fairness, or causality."
                ),
                (
                    "- Provider errors are shown separately from pass/fail outcomes. Excluding "
                    "errored pairs may bias a comparison if errors are systematic."
                ),
                "",
            ]
        )
        return "\n".join(lines)

    def _summary_row(self, summary: RunSummary) -> str:
        if summary.pass_rate is None and summary.evaluated_count:
            rate = f"{summary.passes / summary.evaluated_count:.1%}"
            interval = "pooled over repeats; see Decision for the mean per-case rate"
        elif summary.pass_rate is None:
            rate = "not estimable"
            interval = "not estimable"
        else:
            rate = f"{summary.pass_rate.estimate:.1%}"
            interval = (
                f"{confidence_text(summary.pass_rate.confidence_level)} "
                f"[{summary.pass_rate.lower:.1%}, {summary.pass_rate.upper:.1%}]"
            )
        return (
            f"| {escape_cell(summary.label)} | {summary.passes} | {summary.failures} | "
            f"{summary.errors} | "
            f"{summary.evaluated_count}/{summary.case_count} | {rate} | {interval} |"
        )


def _plain_language_summary(result: ComparisonResult) -> str:
    difference = result.pass_rate_difference_interval.estimate
    percentage_points = abs(difference) * 100
    if difference > 0:
        observed = (
            f"The candidate's observed pass rate was {percentage_points:.1f} percentage "
            "points higher than the baseline."
        )
    elif difference < 0:
        observed = (
            f"The candidate's observed pass rate was {percentage_points:.1f} percentage "
            "points lower than the baseline."
        )
    else:
        observed = "The baseline and candidate had the same observed pass rate."

    return " ".join(
        (
            observed,
            result.decision.explanation,
            *(
                ("The observed direction remains uncertain at this level of precision.",)
                if result.decision.verdict == "inconclusive"
                else ()
            ),
            f"This comparison uses {result.paired_count} aligned, non-error case pairs; "
            f"{result.excluded_error_pairs} error pairs were excluded.",
            *(
                (
                    "The difference interval is separate from the exact McNemar test result "
                    "shown above; it does not replace that test.",
                )
                if result.mcnemar is not None
                else ()
            ),
            *(
                (
                    "No practical decision margin was provided, so this result does not say "
                    "whether the observed change matters for your use.",
                )
                if result.decision.margin is None
                else ()
            ),
        )
    )


def decision_lines(decision: MarginDecision) -> list[str]:
    margin = (
        "not declared"
        if decision.margin is None
        else f"{decision.margin * 100:.1f} percentage points, as declared for this run"
    )
    interval = decision.interval
    return [
        "## Decision",
        "",
        f"**Verdict: {_VERDICT_LABELS[decision.verdict]}**",
        "",
        f"- Margin: {margin}",
        f"- Pass-rate difference (candidate − baseline): {interval.estimate:+.1%}, "
        f"{confidence_text(interval.confidence_level)} interval [{interval.lower:+.1%}, "
        f"{interval.upper:+.1%}]",
        f"- {decision.explanation}",
        "",
    ]


def _warning_lines(result: ComparisonResult) -> list[str]:
    lines = [f"- **Warning:** {warning}" for warning in result.warnings]
    return [*lines, ""] if lines else []


def _failure_bound_lines(bound: FailureBound, repeated: bool) -> list[str]:
    outcome = (
        "candidate cases failed at least once across their repeats"
        if repeated
        else "paired candidate cases failed"
    )
    return [
        "## Failure-rate bound (candidate)",
        "",
        failure_bound_sentence(bound, outcome),
        "",
    ]


def _paired_binary_lines(result: ComparisonResult) -> list[str]:
    interval = result.pass_rate_difference_interval
    lines = [
        "## Paired binary comparison",
        "",
        f"- Aligned, non-error {'cases' if result.repeats else 'pairs'}: {result.paired_count}",
        f"- {'Cases' if result.repeats else 'Pairs'} excluded because at least one run errored: "
        f"{result.excluded_error_pairs}",
    ]
    if result.mcnemar is not None:
        lines.extend(
            [
                "- Baseline passed / candidate failed: "
                f"{result.mcnemar.baseline_pass_candidate_fail}",
                "- Baseline failed / candidate passed: "
                f"{result.mcnemar.baseline_fail_candidate_pass}",
            ]
        )
    lines.extend(
        [
            f"- Observed pass-rate difference (candidate − baseline): {interval.estimate:+.1%}",
            f"- {confidence_text(interval.confidence_level)} interval for the difference: "
            f"[{interval.lower:+.1%}, {interval.upper:+.1%}] ({interval.method})",
        ]
    )
    if result.mcnemar is None:
        lines.append(
            "- McNemar does not apply: it assumes one outcome per case, and each case ran "
            "several times."
        )
    else:
        lines.append(f"- Exact two-sided McNemar p-value: {result.mcnemar.p_value:.6g}")
    lines.append("")
    return lines


def _repeat_lines(repeats: RepeatSummary) -> list[str]:
    lines = [
        "## Repeated runs",
        "",
        f"- Sampling unit: the case. {repeats.case_count} cases; "
        f"{repeats.baseline_observations} observations in the baseline and "
        f"{repeats.candidate_observations} in the candidate.",
        "- Each case's repeats are averaged into one pass rate, so correlated repeats do not "
        "shrink the interval.",
        f"- Cases excluded because every observation in a run errored: {repeats.excluded_cases}",
        "",
        "## Flakiness",
        "",
        "A case is flaky when its repeats disagree: some pass and some fail.",
        "",
        "| Run | Flaky cases | Flaky rate (of repeated cases) |",
        "|---|---:|---:|",
        f"| Baseline | {len(repeats.baseline_flaky_case_ids)} | "
        f"{_rate(repeats.baseline_flaky_rate)} |",
        f"| Candidate | {len(repeats.candidate_flaky_case_ids)} | "
        f"{_rate(repeats.candidate_flaky_rate)} |",
        "",
    ]
    for label, case_ids in (
        ("baseline", repeats.baseline_flaky_case_ids),
        ("candidate", repeats.candidate_flaky_case_ids),
    ):
        if case_ids and set(case_ids) != {WITHHELD}:  # a holdout verdict names no case
            shown = ", ".join(escape_cell(case_id) for case_id in case_ids[:_MAX_LISTED])
            more = f" and {len(case_ids) - _MAX_LISTED} more" if len(case_ids) > _MAX_LISTED else ""
            lines.append(f"- Flaky in the {label}: {shown}{more}")
    lines.append("")
    return lines


def _rate(rate: float | None) -> str:
    return "n/a" if rate is None else f"{rate:.0%}"


_MAX_LISTED = 25


def _drilldown_lines(drilldown: Drilldown) -> list[str]:
    lines = [
        "## What changed",
        "",
        "Each row is a diagnostic lead, not a proven cause. Confirm a lead with a targeted "
        "rerun or an ablation of the suspected change.",
        "",
        "| Tag | Cases | Regressed | Improved | Baseline pass rate | Candidate pass rate |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    lines.extend(
        f"| {escape_cell(group.tag)} | {group.cases} | {group.regressions} | "
        f"{group.improvements} | "
        f"{group.baseline_rate:.0%} | {group.candidate_rate:.0%} |"
        for group in drilldown.by_tag
    )
    lines.append("")
    for heading, changes in (
        ("Regressed cases", drilldown.regressed),
        ("Improved cases", drilldown.improved),
    ):
        if not changes:
            continue
        lines.append(f"**{heading}** ({len(changes)}):")
        lines.append("")
        lines.extend(_change_line(change) for change in changes[:_MAX_LISTED])
        if len(changes) > _MAX_LISTED:
            lines.append(f"- and {len(changes) - _MAX_LISTED} more")
        lines.append("")
    return lines


def _change_line(change: CaseChange) -> str:
    tags = f" [{', '.join(escape_cell(tag) for tag in change.tags)}]" if change.tags else ""
    rates = f"{change.baseline_rate:.0%} -> {change.candidate_rate:.0%}"
    return f"- {escape_cell(change.case_id)}{tags}: {rates}"
