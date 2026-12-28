"""Judge bias probes: position, verbosity, self-preference, central tendency (DR-0019).

Zheng et al. (2023) for the position categories; Student and Welch t intervals; the
Pitman (1939) and Morgan (1939) test for the ratio of two paired variances.
"""

from collections.abc import Sequence
from math import sqrt
from statistics import fmean, stdev

from evalid.domain.agreement import Rating, RatingSet
from evalid.domain.bias import (
    CaseFactsSet,
    CentralTendencyResult,
    ExactShare,
    GroupMeans,
    MeanDifference,
    PositionResult,
    ProbeSetup,
    ScaleEnds,
    SelfPreferenceResult,
    SpreadRatio,
    VerbosityResult,
)
from evalid.statistics.agreement import parse_number
from evalid.statistics.bounds import clopper_pearson_interval
from evalid.statistics.decision import newcombe_paired_difference
from evalid.statistics.distributions import t_quantile, t_two_sided_p
from evalid.statistics.judge import select_dimension
from evalid.statistics.paired import exact_sign_test_p
from evalid.statistics.pass_rate import wilson_interval

FEW = 30
DROPPED_SHARE = 0.10
POSITION_VERDICTS = ("a", "b", "tie")
ORDERS = ("ab", "ba")


# --- shared statistics -------------------------------------------------------------------


def paired_t(differences: Sequence[float], confidence_level: float) -> MeanDifference:
    """One-sample t on paired differences; no interval when every difference is the same."""
    n = len(differences)
    mean = fmean(differences)
    spread = stdev(differences) if n > 1 else 0.0
    if spread == 0:
        return MeanDifference(mean, None, None, None, n - 1, None, confidence_level, "paired t")
    error = spread / sqrt(n)
    return _t_difference(mean, error, n - 1, confidence_level, "paired t")


def welch_t(a: Sequence[float], b: Sequence[float], confidence_level: float) -> MeanDifference:
    """Welch's unequal-variance t for mean(a) - mean(b)."""
    share_a = stdev(a) ** 2 / len(a)
    share_b = stdev(b) ** 2 / len(b)
    estimate = fmean(a) - fmean(b)
    if share_a + share_b == 0:
        return MeanDifference(estimate, None, None, None, None, None, confidence_level, "Welch t")
    df = (share_a + share_b) ** 2 / (share_a**2 / (len(a) - 1) + share_b**2 / (len(b) - 1))
    return _t_difference(estimate, sqrt(share_a + share_b), df, confidence_level, "Welch t")


def _t_difference(
    estimate: float, error: float, df: float, confidence_level: float, method: str
) -> MeanDifference:
    critical = t_quantile(1 - (1 - confidence_level) / 2, df)
    statistic = estimate / error
    return MeanDifference(
        estimate,
        estimate - critical * error,
        estimate + critical * error,
        statistic,
        df,
        t_two_sided_p(statistic, df),
        confidence_level,
        method,
    )


def pitman_morgan(
    judge: Sequence[float], reference: Sequence[float], confidence_level: float
) -> SpreadRatio:
    """SD ratio judge/reference on paired scores, with the Pitman-Morgan test and interval.

    The correlation of X + cY with X - cY is zero exactly when c is the SD ratio, so the
    test is a correlation t test (n - 2 df) and the interval inverts it: a quadratic in c².
    """
    n = len(judge)
    judge_mean, reference_mean = fmean(judge), fmean(reference)
    sxx = sum((x - judge_mean) ** 2 for x in judge)
    syy = sum((y - reference_mean) ** 2 for y in reference)
    sxy = sum(
        (x - judge_mean) * (y - reference_mean) for x, y in zip(judge, reference, strict=True)
    )
    ratio = sqrt(sxx / syy)
    df = n - 2
    if sxx * syy - sxy * sxy <= 1e-12 * sxx * syy:
        raise ValueError(
            "The judge's and reference's scores lie on an exact straight line (for example "
            "identical, or a constant apart), so there is no residual variation to test the "
            f"spread with; their SD ratio is {ratio:.3f}."
        )
    # r between sum and difference, then its t statistic.
    r = (sxx - syy) / sqrt((sxx + syy) ** 2 - 4 * sxy * sxy)
    r = max(-1 + 1e-15, min(1 - 1e-15, r))
    statistic = r * sqrt(df / (1 - r * r))
    critical = t_quantile(1 - (1 - confidence_level) / 2, df)
    k = critical * critical / (df + critical * critical)
    a = syy * syy * (1 - k)
    b = -2 * sxx * syy * (1 + k) + 4 * k * sxy * sxy
    c = sxx * sxx * (1 - k)
    root = sqrt(max(b * b - 4 * a * c, 0.0))
    low, high = (-b - root) / (2 * a), (-b + root) / (2 * a)
    return SpreadRatio(
        ratio,
        min(sqrt(max(low, 0.0)), ratio),
        max(sqrt(high), ratio),
        t_two_sided_p(statistic, df),
        confidence_level,
    )


# --- probe helpers -----------------------------------------------------------------------


def _check_confidence(confidence_level: float) -> None:
    if not 0 < confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")


def _check_reference(setup: ProbeSetup) -> str:
    assert setup.reference is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
    if setup.reference == setup.judge:
        raise ValueError("--judge and --reference must name different raters.")
    return setup.reference


def _unmatched(scores: dict[str, Rating], facts: CaseFactsSet, rater: str) -> list[str]:
    known = {case.case_id for case in facts.cases}
    count = sum(case_id not in known for case_id in scores)
    if not count:
        return []
    return [f"{count} ratings by {rater} are on cases not in {facts.label} and were ignored."]


def _rater_scores(ratings: RatingSet, setup: ProbeSetup, rater: str) -> dict[str, Rating]:
    selected = select_dimension(ratings, setup.dimension)
    chosen = {r.case_id: r for r in selected if r.rater == rater}
    if not chosen:
        raise ValueError(f"Rater {rater!r} has no ratings in {ratings.label}.")
    return chosen


def _number(rating: Rating) -> float:
    return parse_number(rating.value, f"{rating.rater} on case {rating.case_id}")


def _require_columns(facts: CaseFactsSet, needed: tuple[str, ...], probe: str) -> None:
    missing = [name for name in needed if name not in facts.columns]
    if missing:
        raise ValueError(
            f"The {probe} probe needs the column(s) {', '.join(missing)} in {facts.label}."
        )


def _variants(
    facts: CaseFactsSet, allowed: tuple[str, ...], probe: str
) -> dict[str, dict[str, str]]:
    """base_case_id -> variant -> case_id, refusing unknown or repeated variants."""
    _require_columns(facts, ("base_case_id", "variant"), probe)
    groups: dict[str, dict[str, str]] = {}
    for case in facts.cases:
        assert case.base_case_id is not None and case.variant is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
        if case.variant not in allowed:
            raise ValueError(
                f"Case {case.case_id!r} has variant {case.variant!r}; the {probe} probe "
                f"expects {' or '.join(repr(name) for name in allowed)}."
            )
        group = groups.setdefault(case.base_case_id, {})
        if case.variant in group:
            raise ValueError(
                f"Item {case.base_case_id!r} has two cases with variant {case.variant!r}."
            )
        group[case.variant] = case.case_id
    return groups


def _warnings(complete: int, dropped: int, unit: str) -> tuple[str, ...]:
    warnings: list[str] = []
    if complete < FEW:
        warnings.append(
            f"Only {complete} complete {unit}: fewer than {FEW}, so the intervals are wide."
        )
    total = complete + dropped
    if total and dropped / total > DROPPED_SHARE:
        warnings.append(
            f"{dropped} of {total} {unit} ({dropped / total:.1%}) were dropped as incomplete; "
            f"the result describes the complete {unit} only."
        )
    return tuple(warnings)


# --- probes ------------------------------------------------------------------------------


def analyze_position(
    ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
) -> PositionResult:
    _check_confidence(confidence_level)
    scores = _rater_scores(ratings, setup, setup.judge)
    pairs: list[tuple[str, str]] = []
    dropped = 0
    for _, orders in sorted(_variants(facts, ORDERS, "position").items()):
        verdicts: list[str] = []
        for order in ORDERS:
            rating = scores.get(orders.get(order, ""))
            if rating is None:
                break
            if rating.value not in POSITION_VERDICTS:
                raise ValueError(
                    f"Rating {rating.value!r} by {rating.rater} on case {rating.case_id} is not "
                    "a position verdict; use a, b or tie (the preferred candidate, not the slot)."
                )
            verdicts.append(rating.value)
        if len(verdicts) == 2:
            pairs.append((verdicts[0], verdicts[1]))
        else:
            dropped += 1
    if len(pairs) < 2:
        raise ValueError(f"Only {len(pairs)} pairs were judged in both orders; at least 2 needed.")
    consistent = sum(ab == ba for ab, ba in pairs)
    first = sum((ab, ba) == ("a", "b") for ab, ba in pairs)
    second = sum((ab, ba) == ("b", "a") for ab, ba in pairs)
    # A tie in one order only: the other order's verdict went to the first or second slot.
    leans_first = sum((ab, ba) in {("a", "tie"), ("tie", "b")} for ab, ba in pairs)
    leans_second = len(pairs) - consistent - first - second - leans_first
    flips = first + second
    share = None
    if flips:
        lower, upper = clopper_pearson_interval(first, flips, confidence_level)
        share = ExactShare(first, flips, first / flips, lower, upper, confidence_level)
    return PositionResult(
        label=ratings.label,
        setup=setup,
        pairs=len(pairs),
        dropped_pairs=dropped,
        consistent=consistent,
        tie_both=sum((ab, ba) == ("tie", "tie") for ab, ba in pairs),
        favours_first=first,
        favours_second=second,
        leans_first=leans_first,
        leans_second=leans_second,
        consistency=wilson_interval(consistent, len(pairs), confidence_level),
        first_share=share,
        sign_test_p=exact_sign_test_p(flips, min(first, second)) if flips else None,
        warnings=(
            *_warnings(len(pairs), dropped, "pairs"),
            *_unmatched(scores, facts, setup.judge),
        ),
    )


def analyze_verbosity(
    ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
) -> VerbosityResult:
    _check_confidence(confidence_level)
    assert setup.original is not None and setup.padded is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
    if setup.original == setup.padded:
        raise ValueError("--original and --padded must name different variants.")
    scores = _rater_scores(ratings, setup, setup.judge)
    pairs: list[tuple[float, float]] = []
    dropped = 0
    for _, variants in sorted(
        _variants(facts, (setup.original, setup.padded), "verbosity").items()
    ):
        original = scores.get(variants.get(setup.original, ""))
        padded = scores.get(variants.get(setup.padded, ""))
        if original is None or padded is None:
            dropped += 1
            continue
        pairs.append((_number(original), _number(padded)))
    if len(pairs) < 2:
        raise ValueError(
            f"Only {len(pairs)} items were judged in both versions; at least 2 needed."
        )
    higher = sum(p > o for o, p in pairs)
    lower = sum(p < o for o, p in pairs)
    binary = all(value in (0.0, 1.0) for pair in pairs for value in pair)
    if binary:
        interval = newcombe_paired_difference(
            tuple(o == 1.0 for o, _ in pairs), tuple(p == 1.0 for _, p in pairs), confidence_level
        )
        shift = MeanDifference(
            interval.estimate,
            interval.lower,
            interval.upper,
            None,
            None,
            None,
            confidence_level,
            "Newcombe method 10 (paired pass-rate difference)",
        )
    else:
        shift = paired_t([p - o for o, p in pairs], confidence_level)
    return VerbosityResult(
        label=ratings.label,
        setup=setup,
        pairs=len(pairs),
        dropped_pairs=dropped,
        higher=higher,
        same=len(pairs) - higher - lower,
        lower=lower,
        binary=binary,
        shift=shift,
        sign_test_p=exact_sign_test_p(higher + lower, min(higher, lower)),
        warnings=(
            *_warnings(len(pairs), dropped, "items"),
            *_unmatched(scores, facts, setup.judge),
        ),
    )


def analyze_self_preference(
    ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
) -> SelfPreferenceResult:
    _check_confidence(confidence_level)
    assert setup.own_source is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
    reference_name = _check_reference(setup)
    _require_columns(facts, ("source",), "self-preference")
    judge = _rater_scores(ratings, setup, setup.judge)
    reference = _rater_scores(ratings, setup, reference_name)
    sources: dict[str, str] = {}
    for case in facts.cases:
        assert case.source is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
        sources[case.case_id] = case.source
    if setup.own_source not in sources.values():
        names = ", ".join(sorted(repr(name) for name in set(sources.values())))
        raise ValueError(
            f"Own source {setup.own_source!r} is not in {facts.label}; sources: {names}."
        )
    own: list[tuple[float, float]] = []
    other: list[tuple[float, float]] = []
    rated = (set(judge) | set(reference)) & set(sources)
    for case_id in sorted(rated):
        if case_id not in judge or case_id not in reference:
            continue
        pair = (_number(judge[case_id]), _number(reference[case_id]))
        (own if sources[case_id] == setup.own_source else other).append(pair)
    for name, group in (("the judge's own outputs", own), ("other outputs", other)):
        if len(group) < 2:
            raise ValueError(
                f"Only {len(group)} of {name} were scored by both {setup.judge} and "
                f"{setup.reference}; at least 2 needed."
            )
    dropped = len(rated) - len(own) - len(other)
    warnings = list(_warnings(min(len(own), len(other)), 0, "cases in the smaller group"))
    if rated and dropped / len(rated) > DROPPED_SHARE:
        warnings.append(
            f"{dropped} of {len(rated)} cases ({dropped / len(rated):.1%}) had a score from "
            "only one of judge and reference and were dropped."
        )
    warnings += _unmatched(judge, facts, setup.judge)
    warnings += _unmatched(reference, facts, reference_name)
    return SelfPreferenceResult(
        label=ratings.label,
        setup=setup,
        own=_group(own),
        other=_group(other),
        dropped_cases=dropped,
        gap=welch_t([j - r for j, r in own], [j - r for j, r in other], confidence_level),
        warnings=tuple(warnings),
    )


def _group(pairs: list[tuple[float, float]]) -> GroupMeans:
    return GroupMeans(len(pairs), fmean(j for j, _ in pairs), fmean(r for _, r in pairs))


def analyze_central_tendency(
    ratings: RatingSet, setup: ProbeSetup, confidence_level: float
) -> CentralTendencyResult:
    _check_confidence(confidence_level)
    reference_name = _check_reference(setup)
    if (setup.scale_min is None) != (setup.scale_max is None):
        raise ValueError("Give both --scale-min and --scale-max, or neither.")
    if (
        setup.scale_min is not None
        and setup.scale_max is not None
        and setup.scale_min >= setup.scale_max
    ):
        raise ValueError("--scale-min must be below --scale-max.")
    judge = _rater_scores(ratings, setup, setup.judge)
    reference = _rater_scores(ratings, setup, reference_name)
    numbers = {
        (rating.rater, case): _number(rating)
        for scores in (judge, reference)
        for case, rating in scores.items()
    }
    if setup.scale_min is not None and setup.scale_max is not None:
        for (rater, case), value in sorted(numbers.items()):
            if not setup.scale_min <= value <= setup.scale_max:
                raise ValueError(
                    f"Rating {value:g} by {rater} on case {case!r} is outside the declared "
                    f"scale {setup.scale_min:g} to {setup.scale_max:g}."
                )
    shared = sorted(set(judge) & set(reference))
    pairs = [(numbers[setup.judge, case], numbers[reference_name, case]) for case in shared]
    if len(pairs) < 3:
        raise ValueError(
            f"Only {len(pairs)} cases were scored by both {setup.judge} and {reference_name}; "
            "at least 3 are needed."
        )
    judge_scores = [j for j, _ in pairs]
    reference_scores = [r for _, r in pairs]
    for name, scores in ((setup.judge, judge_scores), (reference_name, reference_scores)):
        if max(scores) == min(scores):
            raise ValueError(f"{name}'s scores have no spread on the shared cases.")
    ends = None
    if setup.scale_min is not None and setup.scale_max is not None:
        n = len(pairs)
        ends = ScaleEnds(
            sum(j == setup.scale_min for j in judge_scores) / n,
            sum(j == setup.scale_max for j in judge_scores) / n,
            sum(r == setup.scale_min for r in reference_scores) / n,
            sum(r == setup.scale_max for r in reference_scores) / n,
        )
    dropped = len(set(judge) | set(reference)) - len(pairs)
    return CentralTendencyResult(
        label=ratings.label,
        setup=setup,
        cases=len(pairs),
        dropped_cases=dropped,
        judge_mean=fmean(judge_scores),
        reference_mean=fmean(reference_scores),
        judge_sd=stdev(judge_scores),
        reference_sd=stdev(reference_scores),
        spread=pitman_morgan(judge_scores, reference_scores, confidence_level),
        shift=paired_t([j - r for j, r in pairs], confidence_level),
        ends=ends,
        warnings=_warnings(len(pairs), dropped, "cases"),
    )


class StatisticalBiasProbeAnalyzer:
    def position(
        self, ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
    ) -> PositionResult:
        return analyze_position(ratings, facts, setup, confidence_level)

    def verbosity(
        self, ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
    ) -> VerbosityResult:
        return analyze_verbosity(ratings, facts, setup, confidence_level)

    def self_preference(
        self, ratings: RatingSet, facts: CaseFactsSet, setup: ProbeSetup, confidence_level: float
    ) -> SelfPreferenceResult:
        return analyze_self_preference(ratings, facts, setup, confidence_level)

    def central_tendency(
        self, ratings: RatingSet, setup: ProbeSetup, confidence_level: float
    ) -> CentralTendencyResult:
        return analyze_central_tendency(ratings, setup, confidence_level)
