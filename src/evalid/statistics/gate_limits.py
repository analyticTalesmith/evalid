"""Whether a candidate keeps a declared limit on latency, cost or score (US-75, DR-0057)."""

from collections import defaultdict
from collections.abc import Sequence
from math import expm1, log, sqrt
from statistics import mean, stdev

from evalid.domain.evaluation import CaseResult, EvaluationRun
from evalid.domain.gate_limits import METRICS, GateLimit, LimitCheck, LimitName, LimitStatus
from evalid.statistics.distributions import t_quantile
from evalid.statistics.means import MIN_PAIRS, NEGLIGIBLE_SPREAD

Interval = tuple[float, float]
# A change this close to the limit is at it: the rest is rounding.
_ROUNDING = 1e-9
# Beyond this a ratio is too large for a float.
_LARGEST_LOG = 700


class StatisticalLimitAnalyzer:
    def check(
        self,
        limit: GateLimit,
        baseline: EvaluationRun,
        candidate: EvaluationRun,
        confidence: float,
    ) -> LimitCheck:
        """Compare the metric on the cases both runs measured. Raises ValueError if the limit
        can't be checked at all."""
        before = _by_case(baseline, limit.name)
        # A slow case may time out, so for latency an error is a missing value to report.
        # Otherwise errors are left to the pass rate, which counts new ones as failures.
        after = _by_case(candidate, limit.name, errors_too=limit.name == "latency_increase")
        for role, found in (("baseline", before), ("candidate", after)):
            if not any(found.values()):
                raise ValueError(_nothing_measured(role, limit.name))
        shared = [case_id for case_id in before if case_id in after]
        measured = [case_id for case_id in shared if before[case_id] and after[case_id]]
        if not measured:
            raise ValueError(
                f"`{limit.name}` can't be checked: no case has a usable {METRICS[limit.name]} "
                "in both runs."
            )
        a = [before[case_id] for case_id in measured]
        b = [after[case_id] for case_id in measured]
        a_means, b_means = [mean(v) for v in a], [mean(v) for v in b]
        if limit.name == "latency_increase":
            change, interval = _typical_change(a, b, confidence)
            excess = _shift(interval, -limit.value)
        elif limit.name == "cost_increase":
            if mean(a_means) <= 0:
                raise ValueError(
                    "`cost_increase` can't be checked: the baseline's cases cost nothing, so "
                    "an increase has no share. Remove this limit."
                )
            change, interval = _ratio_change(a_means, b_means, confidence)
            # Tested directly, since the ratio can lack an upper bound and still be far
            # beyond the limit. Where Fieller's interval has a width, the two agree.
            allowed = [(1 + limit.value) * x / mean(a_means) for x in a_means]
            spent = [y / mean(a_means) for y in b_means]
            excess = _t_interval([y - x for x, y in zip(allowed, spent, strict=True)], confidence)
            if interval is not None and interval[0] == interval[1]:
                # Every case changed by the same share, so only that share matters.
                excess = _shift(interval, -limit.value)
        else:
            change, interval = _score_change(a_means, b_means, confidence)
            decrease = interval and (-interval[1], -interval[0])
            excess = _shift(decrease, -limit.value)
        return LimitCheck(
            limit=limit,
            status=_status(excess),
            cases=len(measured),
            unmeasured_cases=len(shared) - len(measured),
            change=change,
            lower=None if interval is None else interval[0],
            upper=None if interval is None else interval[1],
            confidence_level=confidence,
            baseline_mean=mean(a_means),
            candidate_mean=mean(b_means),
        )


def _by_case(
    run: EvaluationRun, name: LimitName, errors_too: bool = False
) -> dict[str, list[float]]:
    """Each evaluated case's usable values, one per run. A case with only errors is left out,
    or with `errors_too` has no value."""
    values: dict[str, list[float]] = defaultdict(list)
    for case in run.cases:
        if case.status == "error":
            if errors_too:
                values[case.case_id].extend([])
            continue
        value = _value(case, name)
        values[case.case_id].extend([] if value is None else [value])
    return dict(values)


def _value(case: CaseResult, name: LimitName) -> float | None:
    if name == "score_decrease":
        return case.score
    if name == "cost_increase":
        if case.cost is not None and case.cost < 0:
            raise ValueError("`cost_increase` can't be checked: a case has a cost below zero.")
        return case.cost
    # A latency of zero is a clock too coarse to time the call, and has no logarithm.
    return case.latency_ms if case.latency_ms is not None and case.latency_ms > 0 else None


def _nothing_measured(role: str, name: LimitName) -> str:
    metric = METRICS[name]
    if metric == "score":
        why = "Errors don't count."
    else:
        why = (
            "Errors and cached responses don't count, nor does the zero cost Promptfoo gives a "
            "model it has no price for. Inspect logs don't give it, and a baseline "
            "accepted before Evalid kept it has to be accepted again."
        )
    return f"`{name}` can't be checked: the {role} has no usable {metric}. {why}"


def _status(excess: Interval | None) -> LimitStatus:
    """From the interval for how far the change is beyond the limit."""
    if excess is None:
        return "inconclusive"
    lower, upper = excess
    if lower > _ROUNDING:
        return "exceeded"
    return "within" if upper <= _ROUNDING else "inconclusive"


def _shift(interval: Interval | None, by: float) -> Interval | None:
    return interval and (interval[0] + by, interval[1] + by)


def _t_interval(values: Sequence[float], confidence: float) -> Interval | None:
    n = len(values)
    if n < MIN_PAIRS:
        return None
    centre = mean(values)
    margin = t_quantile(1 - (1 - confidence) / 2, n - 1) * stdev(values) / sqrt(n)
    return centre - margin, centre + margin


def _typical_change(
    a: Sequence[Sequence[float]], b: Sequence[Sequence[float]], confidence: float
) -> tuple[float, Interval | None]:
    """The ratio of geometric means, minus one. A case's runs are averaged as logs, so a run
    with more repeats than the other isn't favored."""
    logs = [mean(map(log, y)) - mean(map(log, x)) for x, y in zip(a, b, strict=True)]
    interval = _t_interval(logs, confidence)
    if interval is not None and interval[1] > _LARGEST_LOG:
        interval = None
    return expm1(min(mean(logs), _LARGEST_LOG)), interval and (
        expm1(interval[0]),
        expm1(interval[1]),
    )


def _score_change(
    a: Sequence[float], b: Sequence[float], confidence: float
) -> tuple[float, Interval | None]:
    """The mean difference with its paired t interval, whose lower end also allows for one case,
    not in the runs, that falls from the top score to zero. Without it, a sample that happens
    to hold no large drop gives an interval far too narrow to rule out rare ones."""
    differences = [y - x for x, y in zip(a, b, strict=True)]
    interval = _t_interval(differences, confidence)
    with_drop = _t_interval([*differences, -max(map(abs, a))], confidence)
    if interval is None or with_drop is None:
        return mean(differences), None
    return mean(differences), (min(interval[0], with_drop[0]), interval[1])


def _ratio_change(
    a: Sequence[float], b: Sequence[float], confidence: float
) -> tuple[float, Interval | None]:
    """The ratio of means, minus one, with Fieller's interval for paired values: the ratios r
    at which a t test of b - r a wouldn't reject zero. It has no bounds when the baseline's
    mean isn't clearly above zero."""
    n, a_mean = len(a), mean(a)
    ratio = mean(b) / a_mean
    if n < MIN_PAIRS:
        return ratio - 1, None
    rest = [y - ratio * x for x, y in zip(a, b, strict=True)]
    if stdev(rest) <= NEGLIGIBLE_SPREAD * max(map(abs, b)):
        return ratio - 1, (ratio - 1, ratio - 1)
    # With r = ratio + d: d^2 (a_mean^2 - q s_aa) + 2 d q s_ra - q s_rr <= 0.
    q = t_quantile(1 - (1 - confidence) / 2, n - 1) ** 2 / n
    s_aa, s_rr = stdev(a) ** 2, stdev(rest) ** 2
    s_ra = sum(r * (x - a_mean) for r, x in zip(rest, a, strict=True)) / (n - 1)
    leading = a_mean**2 - q * s_aa
    if leading <= 0:
        return ratio - 1, None
    centre = ratio - 1 - q * s_ra / leading
    half = sqrt((q * s_ra) ** 2 + leading * q * s_rr) / leading
    return ratio - 1, (centre - half, centre + half)
