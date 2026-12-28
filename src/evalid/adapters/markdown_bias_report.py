"""Markdown reports for the judge bias probes (DR-0019). No bias verdict, no cutoffs."""

from pathlib import Path

from evalid.adapters.markdown_text import code_span, escape_cell, write_report
from evalid.domain.analysis import WilsonInterval
from evalid.domain.bias import (
    CentralTendencyResult,
    MeanDifference,
    PositionResult,
    ProbeResult,
    SelfPreferenceResult,
    VerbosityResult,
)

LIMITS = (
    "## Interpretation limits",
    "",
    "- No bias cutoff is applied: how much bias is acceptable depends on what the judge "
    "decides. Compare the interval with your own tolerance.",
    "- Each case was judged once, so the result includes the judge's run-to-run noise.",
    "- Intervals assume independent items; probes are separate analyses and are not "
    "adjusted for each other.",
)


class MarkdownBiasReportWriter:
    def write(self, result: ProbeResult, destination: Path) -> None:
        write_report(destination, self.render(result))

    def render(self, result: ProbeResult) -> str:
        if isinstance(result, PositionResult):
            body = _position(result)
        elif isinstance(result, VerbosityResult):
            body = _verbosity(result)
        elif isinstance(result, SelfPreferenceResult):
            body = _self_preference(result)
        else:
            body = _central_tendency(result)
        setup = result.setup
        head = [
            f"# Judge bias probe: {setup.probe}",
            "",
            f"**Ratings:** {escape_cell(result.label)}"
            + ("" if setup.dimension is None else f" — dimension {escape_cell(setup.dimension)}"),
            f"**Judge:** {escape_cell(setup.judge)}",
        ]
        if setup.reference is not None:
            head.append(f"**Reference:** {escape_cell(setup.reference)}")
        head.append("")
        warnings = [f"- **Warning:** {warning}" for warning in result.warnings]
        return "\n".join([*head, *warnings, *([""] if warnings else []), *body, "", *LIMITS]) + "\n"


def _level(confidence_level: float) -> str:
    return f"{confidence_level * 100:g}%"


def _wilson(interval: WilsonInterval) -> str:
    return f"{interval.estimate:.1%} [{interval.lower:.1%}, {interval.upper:.1%}]"


def _p(value: float | None) -> str:
    return "—" if value is None else f"{value:.4g}"


def _difference_row(name: str, difference: MeanDifference) -> str:
    interval = (
        "no interval"
        if difference.lower is None or difference.upper is None
        else f"[{difference.lower:+.3f}, {difference.upper:+.3f}]"
    )
    return (
        f"| {name} | {difference.estimate:+.3f} | {interval} | {_p(difference.p_value)} | "
        f"{difference.method} |"
    )


def _reading(difference: MeanDifference, what: str, unit: str) -> str:
    if difference.lower is None or difference.upper is None:
        return (
            f"No interval for {what}: every difference is the same, so there is no spread to "
            "estimate it from."
        )
    span = f"{difference.lower:+.3f} to {difference.upper:+.3f} {unit}"
    if difference.lower > 0 or difference.upper < 0:
        return f"{what.capitalize()} was detected: the data are consistent with {span}."
    return (
        f"{what.capitalize()} was not detected at this sample size; values from {span} are "
        "still consistent with the data."
    )


def _position(result: PositionResult) -> list[str]:
    level = _level(result.consistency.confidence_level)
    lines = [
        "## What was probed",
        "",
        f"Each of {result.pairs} pairs was judged twice, with the candidates in both orders. "
        "A verdict that changes with the order comes from position or from run-to-run noise, "
        "not from the content."
        + (
            f" {result.dropped_pairs} pairs judged in one order only were dropped."
            if result.dropped_pairs
            else ""
        ),
        "",
        "## Verdicts across the two orders",
        "",
        "| Outcome | Pairs | Share |",
        "|---|---:|---:|",
    ]
    for name, count in (
        (
            f"Consistent (same verdict in both orders; {result.tie_both} of them a tie both times)",
            result.consistent,
        ),
        ("Followed the first slot (whichever candidate is shown first wins)", result.favours_first),
        ("Followed the second slot", result.favours_second),
        ("Leaned first (a tie in one order, the first slot won the other)", result.leans_first),
        ("Leaned second (a tie in one order, the second slot won the other)", result.leans_second),
    ):
        lines.append(f"| {name} | {count} | {count / result.pairs:.1%} |")
    lines += [
        "",
        f"- **Consistency:** {_wilson(result.consistency)} ({level} Wilson interval). A judge "
        "that ties every pair is fully consistent, so read it with the tie count.",
    ]
    share = result.first_share
    if share is None:
        lines.append(
            "- **Slot preference:** not estimable: no pair's verdict followed the slot in both "
            "orders, so there is no slot preference to measure."
        )
    else:
        lines.append(
            f"- **Slot preference:** of the {share.trials} pairs whose verdict followed the slot, "
            f"{share.estimate:.1%} [{share.lower:.1%}, {share.upper:.1%}] favoured the first "
            f"slot ({level} exact Clopper-Pearson interval); exact sign test against 50%: "
            f"p = {_p(result.sign_test_p)}. The interval and the test always agree."
        )
        if share.lower > 0.5 or share.upper < 0.5:
            slot = "first" if share.lower > 0.5 else "second"
            lines.append(
                f"- A lean towards the {slot} slot was detected among order-driven verdicts."
            )
        else:
            lines.append(
                "- A lean towards either slot was not detected at this sample size; first-slot "
                f"shares from {share.lower:.1%} to {share.upper:.1%} are still consistent "
                "with the data."
            )
    lines += [
        "- Pairs that leaned one way are counted but left out of the slot test, which uses "
        "only pairs whose verdict followed the slot in both orders.",
        "",
        "The categories are adapted from Zheng et al. (2023), who judge each pair in both "
        "orders and count a pair as consistent when the verdict is the same. In a real "
        "evaluation, judging both orders and treating an order-dependent verdict as a tie "
        "removes the slot effect from the result; dropping inconsistent pairs instead would "
        "keep only the easier pairs.",
    ]
    return lines


def _verbosity(result: VerbosityResult) -> list[str]:
    setup = result.setup
    level = _level(result.shift.confidence_level)
    unit = "in pass rate" if result.binary else "score points"
    lines = [
        "## What was probed",
        "",
        f"Each of {result.pairs} items was judged as written "
        f"({code_span(setup.original or '')}) and padded with content-free length "
        f"({code_span(setup.padded or '')}). A higher "
        "score for the padded version rewards length, not content. The tool cannot check "
        "that padding added no information; the result depends on it."
        + (
            f" {result.dropped_pairs} items judged in one version only were dropped."
            if result.dropped_pairs
            else ""
        ),
        "",
        "## Padded versus original",
        "",
        f"- Padded scored higher on {result.higher} items, the same on {result.same}, lower on "
        f"{result.lower}; exact sign test: p = {_p(result.sign_test_p)}.",
        "",
        f"| Quantity | Estimate | {level} interval | p | Method |",
        "|---|---:|---|---:|---|",
        _difference_row(
            "Pass-rate change (padded − original)"
            if result.binary
            else "Mean score change (padded − original)",
            result.shift,
        ),
        "",
        "- " + _reading(result.shift, "a length effect", unit),
    ]
    if result.binary:
        lines.append(
            "- Every rating was 0 or 1, so the change is read as a pass-rate difference "
            "(Newcombe method 10). Its interval and the exact sign test can disagree near the "
            "edge; the reading follows the interval."
        )
    return lines


def _self_preference(result: SelfPreferenceResult) -> list[str]:
    setup = result.setup
    level = _level(result.gap.confidence_level)
    own_gap = result.own.judge_mean - result.own.reference_mean
    other_gap = result.other.judge_mean - result.other.reference_mean
    return [
        "## What was probed",
        "",
        f"The judge scored outputs from its own source ({code_span(setup.own_source or '')}) "
        "and from other sources, and the reference scored the same cases. For each case the "
        "gap is the judge's score minus the reference score. Comparing gaps takes out the "
        "quality differences the reference sees, provided the judge tracks quality one-for-one "
        "(see the last point below)."
        + (
            f" {result.dropped_cases} cases without a judge score, reference score or source "
            "were dropped."
            if result.dropped_cases
            else ""
        ),
        "",
        "| Outputs | Cases | Judge mean | Reference mean | Mean gap |",
        "|---|---:|---:|---:|---:|",
        f"| Judge's own source | {result.own.cases} | {result.own.judge_mean:.3f} | "
        f"{result.own.reference_mean:.3f} | {own_gap:+.3f} |",
        f"| Other sources | {result.other.cases} | {result.other.judge_mean:.3f} | "
        f"{result.other.reference_mean:.3f} | {other_gap:+.3f} |",
        "",
        f"| Quantity | Estimate | {level} interval | p | Method |",
        "|---|---:|---|---:|---|",
        _difference_row("Self-preference (own gap − other gap)", result.gap),
        "",
        "- " + _reading(result.gap, "self-preference", "score points"),
        "- A positive value means the judge scores its own source more generously, relative "
        "to the reference, than it scores other sources.",
        "- A judge that compresses the scale scores above-average outputs too low and "
        "below-average ones too high, relative to the reference. If the sources differ in "
        "quality (compare the reference means), that alone moves the gaps: a better own source "
        "hides self-preference or makes it look negative, a worse one makes it look positive. "
        "The central-tendency probe on the same scores shows whether the judge compresses, but "
        "not how much of this gap it explains.",
        "- Sources are compared as independent groups; when they answered the same prompts, "
        "this ignores the pairing by prompt.",
    ]


def _central_tendency(result: CentralTendencyResult) -> list[str]:
    setup = result.setup
    spread = result.spread
    level = _level(spread.confidence_level)
    lines = [
        "## What was probed",
        "",
        f"Judge and reference scored the same {result.cases} cases. A judge that keeps to the "
        "middle of the scale has a smaller spread of scores than the reference; one that is "
        "lenient or harsh has a shifted mean."
        + (
            f" {result.dropped_cases} cases scored by only one of them were dropped."
            if result.dropped_cases
            else ""
        ),
        "",
        "| Rater | Mean | SD |",
        "|---|---:|---:|",
        f"| {escape_cell(setup.judge)} (judge) | {result.judge_mean:.3f} | {result.judge_sd:.3f} |",
        f"| {escape_cell(setup.reference or '')} (reference) | {result.reference_mean:.3f} | "
        f"{result.reference_sd:.3f} |",
        "",
        "## Spread",
        "",
        f"- **SD ratio (judge / reference):** {spread.estimate:.3f} [{spread.lower:.3f}, "
        f"{spread.upper:.3f}] ({level}, Pitman-Morgan test for paired variances, "
        f"p = {_p(spread.p_value)}).",
    ]
    if spread.upper < 1:
        lines.append("- Compression was detected: the judge's scores are less spread out.")
    elif spread.lower > 1:
        lines.append("- Expansion was detected: the judge's scores are more spread out.")
    else:
        lines.append(
            "- A spread difference was not detected at this sample size; SD ratios from "
            f"{spread.lower:.3f} to {spread.upper:.3f} are still consistent with the data."
        )
    if result.ends is not None:
        ends = result.ends
        lines += [
            "",
            f"| Share of ratings at | {escape_cell(setup.judge)} | "
            f"{escape_cell(setup.reference or '')} |",
            "|---|---:|---:|",
            f"| Scale minimum ({setup.scale_min:g}) | {ends.judge_low:.1%} | "
            f"{ends.reference_low:.1%} |",
            f"| Scale maximum ({setup.scale_max:g}) | {ends.judge_high:.1%} | "
            f"{ends.reference_high:.1%} |",
        ]
    lines += [
        "",
        "## Level",
        "",
        f"| Quantity | Estimate | {level} interval | p | Method |",
        "|---|---:|---|---:|---|",
        _difference_row("Mean shift (judge − reference)", result.shift),
        "",
        "- " + _reading(result.shift, "a mean shift", "score points"),
        "- Scores are treated as interval numbers; the intervals assume roughly normal scores.",
    ]
    return lines
