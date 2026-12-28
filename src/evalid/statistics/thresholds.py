"""Threshold proposals for each error-cost profile on scored classifications (DR-0010)."""

from evalid.domain.thresholds import (
    ERROR_COST_PROFILES,
    ErrorCostProfile,
    OperatingPoint,
    ProfileRecommendation,
    ScoredRun,
    ThresholdResult,
)
from evalid.statistics.bounds import failure_rate_upper_bound
from evalid.statistics.pass_rate import wilson_interval

Scores = tuple[tuple[float, ...], tuple[float, ...]]  # (positive scores, negative scores)

PROFILE_NOTE = (
    "The profile is a stakeholder choice, not a statistical finding: it records which error "
    "the people affected consider more costly."
)
SELECTION_NOTE = (
    " The threshold was chosen on these cases, so its counts here are optimistic; "
    "apply it to separate cases (--holdout) before relying on it."
)


class StatisticalThresholdAnalyzer:
    def analyze(
        self,
        run: ScoredRun,
        profile: ErrorCostProfile,
        *,
        profile_source: str = "command line",
        holdout: ScoredRun | None = None,
        confidence_level: float = 0.95,
    ) -> ThresholdResult:
        return analyze_thresholds(
            run,
            profile,
            profile_source=profile_source,
            holdout=holdout,
            confidence_level=confidence_level,
        )


def analyze_thresholds(
    run: ScoredRun,
    profile: ErrorCostProfile,
    *,
    profile_source: str = "command line",
    holdout: ScoredRun | None = None,
    confidence_level: float = 0.95,
) -> ThresholdResult:
    scores = _scores(run)
    holdout_scores = None
    if holdout is not None:
        _require_separate(run, holdout)
        holdout_scores = _scores(holdout)
    recommendations = tuple(
        _recommend(name, scores, holdout_scores, confidence_level) for name in ERROR_COST_PROFILES
    )
    return ThresholdResult(
        label=run.label,
        positive_label=run.positive_label,
        profile=profile,
        profile_source=profile_source,
        profile_note=PROFILE_NOTE,
        positives=len(scores[0]),
        negatives=len(scores[1]),
        excluded_errors=_errors(run),
        unusable_scores=_unusable(run),
        recommendations=recommendations,
        holdout_label=holdout.label if holdout is not None else None,
        holdout_excluded_errors=_errors(holdout) if holdout is not None else 0,
        holdout_unusable_scores=_unusable(holdout) if holdout is not None else 0,
        confidence_level=confidence_level,
    )


def operating_point(
    scores: Scores, threshold: float | None, confidence_level: float = 0.95
) -> OperatingPoint:
    positives, negatives = scores
    flagged_positive = 0 if threshold is None else sum(s >= threshold for s in positives)
    flagged_negative = 0 if threshold is None else sum(s >= threshold for s in negatives)
    misses = len(positives) - flagged_positive
    return OperatingPoint(
        threshold=threshold,
        true_positives=flagged_positive,
        false_positives=flagged_negative,
        true_negatives=len(negatives) - flagged_negative,
        false_negatives=misses,
        sensitivity=wilson_interval(flagged_positive, len(positives), confidence_level),
        specificity=wilson_interval(
            len(negatives) - flagged_negative, len(negatives), confidence_level
        ),
        miss_bound=failure_rate_upper_bound(misses, len(positives), confidence_level),
        false_flag_bound=failure_rate_upper_bound(
            flagged_negative, len(negatives), confidence_level
        ),
    )


def youden_threshold(scores: Scores) -> tuple[float | None, tuple[float, ...]]:
    """Threshold with the largest Youden's J, compared exactly in integers.

    J = TP/P + TN/N - 1 is maximised where TP*N + TN*P is. Returns the highest maximiser
    (flags fewest cases) and every tied threshold. None when no threshold beats flagging
    nothing (J <= 0): the scores do not separate the classes.
    """
    positives, negatives = scores
    n_pos, n_neg = len(positives), len(negatives)
    baseline = n_neg * n_pos  # flag nothing: TP = 0, TN = N

    def weight(threshold: float) -> int:
        caught = sum(s >= threshold for s in positives)
        cleared = sum(s < threshold for s in negatives)
        return caught * n_neg + cleared * n_pos

    weights = {t: weight(t) for t in set((*positives, *negatives))}
    best = max(weights.values())
    if best <= baseline:
        return None, ()
    tied = tuple(sorted((t for t, w in weights.items() if w == best), reverse=True))
    return tied[0], tied


def _require_separate(run: ScoredRun, holdout: ScoredRun) -> None:
    shared = {case.case_id for case in run.cases} & {case.case_id for case in holdout.cases}
    if shared:
        example = sorted(shared)[0]
        raise ValueError(
            f"The holdout shares {len(shared)} case IDs with the run (for example {example!r}). "
            "A holdout must be cases that were not used to choose the threshold."
        )


def _errors(run: ScoredRun) -> int:
    return sum(case.status == "error" for case in run.cases)


def _unusable(run: ScoredRun) -> int:
    return sum(case.status == "ok" and case.score is None for case in run.cases)


def _scores(run: ScoredRun) -> Scores:
    positives = tuple(
        case.score
        for case in run.cases
        if case.status == "ok" and case.positive and case.score is not None
    )
    negatives = tuple(
        case.score
        for case in run.cases
        if case.status == "ok" and not case.positive and case.score is not None
    )
    if not positives or not negatives:
        raise ValueError(
            f"Run {run.label!r} needs both positive and negative cases with usable scores; "
            f"found {len(positives)} positive and {len(negatives)} negative."
        )
    return positives, negatives


def _ungated(profile: ErrorCostProfile, rule: str, rationale: str) -> ProfileRecommendation:
    return ProfileRecommendation(
        profile=profile, rule=rule, rationale=rationale, point=None, holdout=None
    )


def _recommend(
    profile: ErrorCostProfile,
    scores: Scores,
    holdout: Scores | None,
    confidence_level: float,
) -> ProfileRecommendation:
    positives, negatives = scores
    if profile == "ranked-not-gated":
        return _ungated(
            profile,
            "no gate: rank cases by score for review",
            "No threshold is proposed; results are ranked, not gated.",
        )
    if profile == "must-never-miss":
        threshold: float | None = min(positives)
        rule = f"flag when score >= {threshold!r}"
        rationale = (
            "The lowest positive score, so every observed positive is flagged; the false "
            "flags at this threshold are the review cost of never missing."
        )
    elif profile == "must-never-falsely-flag":
        highest_negative = max(negatives)
        above = sorted(s for s in positives if s > highest_negative)
        if above:
            threshold = above[0]
            rule = f"flag when score >= {threshold!r}"
            rationale = (
                "The lowest observed score above every negative, so no observed negative is "
                "flagged; the misses at this threshold are the cost of never falsely flagging."
            )
        else:
            threshold = None
            rule = "flag nothing: no positive scores above every negative"
            rationale = (
                "No observed positive scores above every negative, so any threshold that "
                "flags a positive would also falsely flag a negative."
            )
    else:
        threshold, tied = youden_threshold(scores)
        if threshold is None:
            return _ungated(
                profile,
                "no informative threshold: the scores do not separate the classes",
                "No threshold has a higher sensitivity + specificity than flagging nothing.",
            )
        rule = f"flag when score >= {threshold!r}"
        ratio = len(negatives) / len(positives)
        rationale = (
            "Maximum Youden's J (sensitivity + specificity - 1): equal weight on the miss "
            f"rate and the false-flag rate, which is itself a choice. With these counts one "
            f"miss weighs as much as {ratio:.3g} false flags."
        )
        if len(tied) > 1:
            others = ", ".join(repr(t) for t in tied[1:])
            rationale += (
                f" J ties at {others}, which flag more cases; the highest tied threshold "
                "is proposed."
            )
    return ProfileRecommendation(
        profile=profile,
        rule=rule,
        rationale=rationale + SELECTION_NOTE,
        point=operating_point(scores, threshold, confidence_level),
        holdout=(
            operating_point(holdout, threshold, confidence_level) if holdout is not None else None
        ),
    )
