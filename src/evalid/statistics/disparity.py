"""Subgroup outcome rates compared with a declared reference group (US-43, DR-0009)."""

from evalid.domain.analysis import RatioInterval
from evalid.domain.disparity import (
    DisparityResult,
    ScreenStatus,
    SubgroupComparison,
    SubgroupRun,
    SubgroupSummary,
)
from evalid.domain.evaluation import ResultStatus
from evalid.statistics.counterfactual import confidence_label
from evalid.statistics.independent import (
    fisher_exact_two_sided,
    newcombe_independent_difference,
    score_ratio_interval,
)
from evalid.statistics.multiplicity import holm_adjusted
from evalid.statistics.pass_rate import wilson_interval

FOUR_FIFTHS = 0.8


class StatisticalDisparityAnalyzer:
    def analyze(
        self, run: SubgroupRun, reference: str, *, confidence_level: float = 0.95
    ) -> DisparityResult:
        return analyze_disparity(run, reference, confidence_level=confidence_level)


def analyze_disparity(
    run: SubgroupRun, reference: str, *, confidence_level: float = 0.95
) -> DisparityResult:
    statuses: dict[str, list[ResultStatus]] = {}
    unlabelled = 0
    for case in run.cases:
        if case.subgroup is None:
            unlabelled += 1
        else:
            statuses.setdefault(case.subgroup, []).append(case.status)
    names = sorted(statuses)
    if len(names) < 2:
        raise ValueError(
            f"Attribute {run.attribute!r} needs at least two subgroups to compare; found "
            f"{', '.join(repr(name) for name in names) or 'none'}."
        )
    if reference not in statuses:
        raise ValueError(
            f"Reference group {reference!r} is not in the run. Subgroups of "
            f"{run.attribute!r}: {', '.join(repr(name) for name in names)}."
        )
    summaries = {name: _summarize(name, statuses[name], confidence_level) for name in names}
    base = summaries[reference]
    others = [summaries[name] for name in names if name != reference]
    p_values = tuple(
        fisher_exact_two_sided(
            group.pass_rate.successes,
            group.pass_rate.trials,
            base.pass_rate.successes,
            base.pass_rate.trials,
        )
        for group in others
    )
    adjusted = holm_adjusted(p_values)
    comparisons = tuple(
        _compare(group, base, p_value, adjusted_p, confidence_level)
        for group, p_value, adjusted_p in zip(others, p_values, adjusted, strict=True)
    )
    return DisparityResult(
        label=run.label,
        attribute=run.attribute,
        reference=base,
        comparisons=comparisons,
        unlabelled_cases=unlabelled,
        adjustment="Holm",
        confidence_level=confidence_level,
    )


def _summarize(name: str, statuses: list[ResultStatus], confidence_level: float) -> SubgroupSummary:
    evaluated = [status for status in statuses if status != "error"]
    if not evaluated:
        raise ValueError(f"Subgroup {name!r} has no cases that ran without error.")
    passes = sum(status == "pass" for status in evaluated)
    return SubgroupSummary(
        name=name,
        cases=len(statuses),
        errors=len(statuses) - len(evaluated),
        pass_rate=wilson_interval(passes, len(evaluated), confidence_level),
    )


def _compare(
    group: SubgroupSummary,
    base: SubgroupSummary,
    p_value: float,
    adjusted_p_value: float,
    confidence_level: float,
) -> SubgroupComparison:
    rate, base_rate = group.pass_rate, base.pass_rate
    ratio_estimate = rate.estimate / base_rate.estimate if base_rate.successes else None
    ratio = score_ratio_interval(
        rate.successes, rate.trials, base_rate.successes, base_rate.trials, confidence_level
    )
    screen = _screen(ratio_estimate, ratio)
    return SubgroupComparison(
        name=group.name,
        summary=group,
        difference=newcombe_independent_difference(
            rate.successes, rate.trials, base_rate.successes, base_rate.trials, confidence_level
        ),
        ratio_estimate=ratio_estimate,
        ratio=ratio,
        p_value=p_value,
        adjusted_p_value=adjusted_p_value,
        screen=screen,
        explanation=_explain(
            group.name, screen, ratio_estimate, ratio, adjusted_p_value, confidence_level
        ),
    )


def _screen(ratio_estimate: float | None, ratio: RatioInterval | None) -> ScreenStatus:
    """Flag on the estimate; clear only on the whole interval (DR-0009)."""
    if ratio_estimate is None or ratio is None:
        return "not_applicable"
    if ratio_estimate < FOUR_FIFTHS:
        return "below_four_fifths"
    if ratio.lower >= FOUR_FIFTHS:
        return "cleared"
    if ratio.upper >= 1:
        return "under_powered"  # consistent with both parity and a shortfall
    return "not_cleared"  # excludes parity, reaches below four-fifths


def _explain(
    name: str,
    screen: ScreenStatus,
    ratio_estimate: float | None,
    ratio: RatioInterval | None,
    adjusted_p_value: float,
    confidence_level: float,
) -> str:
    level = confidence_label(confidence_level)
    significant = adjusted_p_value < 1 - confidence_level
    test = (
        f"The rate difference is significant after Holm adjustment (p = {adjusted_p_value:.3g})."
        if significant
        else f"The rate difference is not significant after Holm adjustment "
        f"(p = {adjusted_p_value:.3g}); that is not evidence the rates are equal."
    )
    if ratio_estimate is None or ratio is None:
        return (
            f"The ratio for {name!r} is undefined because the reference group has no passes, "
            f"so the four-fifths screen does not apply. {test}"
        )
    span = f"{level} interval {ratio.lower:.3f} to {ratio.upper:.3f}"
    if screen == "below_four_fifths":
        text = (
            f"{name!r} passes at {ratio_estimate:.3f} times the reference rate ({span}), below "
            "four-fifths. The four-fifths rule is a screening heuristic, not a legal or "
            "statistical determination: it flags this subgroup for review."
        )
        if ratio.upper >= FOUR_FIFTHS:
            text += (
                f" The interval reaches {ratio.upper:.3f}, so these cases do not confirm that "
                "the ratio is below four-fifths."
            )
        return f"{text} {test}"
    if screen == "cleared":
        text = (
            f"The whole {span} for {name!r} is at or above four-fifths, so the screen does not "
            "flag it. This is not evidence of no disparity."
        )
        if significant and ratio_estimate < 1:
            text += (
                " The difference test shows that a real gap exists, smaller than the four-fifths "
                "threshold."
            )
        return f"{text} {test}"
    if screen == "not_cleared":
        return (
            f"{name!r} passes at {ratio_estimate:.3f} times the reference rate ({span}). The "
            "interval excludes parity and reaches below four-fifths, so the screen cannot clear "
            f"it: the rates differ by an amount near the threshold. {test}"
        )
    return (
        f"{name!r} passes at {ratio_estimate:.3f} times the reference rate, but the {span} "
        "includes both parity and values below four-fifths: under-powered, too few cases to "
        f"clear or flag. {test}"
    )
