"""A binary automated judge compared with a human reference (US-25, DR-0015)."""

from collections import defaultdict
from collections.abc import Sequence
from math import isfinite, sqrt
from statistics import NormalDist

from evalid.domain.agreement import Estimate, Rating, RatingSet
from evalid.domain.judge import (
    CaseTypeAccuracy,
    Confusion,
    JudgeAccuracy,
    JudgeCalibrationResult,
    JudgeSetup,
    OrderCheck,
)
from evalid.statistics.agreement import NO_CASE_TYPE, kappa_estimate, parse_number
from evalid.statistics.counterfactual import confidence_label
from evalid.statistics.paired import exact_mcnemar
from evalid.statistics.pass_rate import wilson_interval

# DR-0013 plans about 120 held-out labels with both classes well represented.
FEW_HOLDOUT_CASES = 100
FEW_IN_CLASS = 30

Cases = dict[str, dict[str, Rating]]


def calibrate_judge(
    holdout: RatingSet,
    setup: JudgeSetup,
    *,
    calibration: RatingSet | None = None,
    confidence_level: float = 0.95,
) -> JudgeCalibrationResult:
    """Held-out accuracy of the judge against the reference; calibration shown separately."""
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")
    if setup.judge == setup.reference:
        raise ValueError("--judge and --reference must differ.")
    if setup.order_rater in (setup.judge, setup.reference):
        raise ValueError("--order-check must name a rater other than the judge and reference.")
    if setup.judge_threshold is not None and not isfinite(setup.judge_threshold):
        raise ValueError("--judge-threshold must be a finite number.")
    held = group_cases(select_dimension(holdout, setup.dimension))
    require_raters(held, (setup.reference, setup.judge, setup.order_rater), holdout.label)
    known_labels = reference_labels(held, setup)
    tuned: Cases | None = None
    if calibration is not None:
        tuned = group_cases(select_dimension(calibration, setup.dimension))
        require_same_dimension(holdout, calibration, setup.dimension, "calibration")
        require_no_shared_cases(holdout, calibration, "calibration")
        require_raters(tuned, (setup.reference, setup.judge), calibration.label)
        known_labels |= reference_labels(tuned, setup)
    if setup.positive_label not in reference_labels(held, setup):
        raise ValueError(
            f"No reference rating in {holdout.label} equals --positive "
            f"{setup.positive_label!r}; reference labels: {_listed(known_labels)}."
        )
    if reference_labels(held, setup) == {setup.positive_label}:
        raise ValueError(
            f"Every reference rating in {holdout.label} is {setup.positive_label!r}; the "
            "holdout needs reference negatives too, or the false-alarm rate is undefined."
        )
    for cases, label in ((held, holdout.label), (tuned, calibration.label if calibration else "")):
        if cases is None:
            continue
        for rater in (setup.judge, setup.order_rater):
            if rater is not None:
                check_judge_labels(cases, rater, setup, known_labels, label)
    accuracy = _accuracy(held, setup, confidence_level, holdout.label)
    named = {setup.judge, setup.reference, setup.order_rater}
    return JudgeCalibrationResult(
        setup=setup,
        confidence_level=confidence_level,
        holdout_label=holdout.label,
        holdout=accuracy,
        by_case_type=_by_case_type(held, setup, confidence_level),
        order_check=_order_check(held, setup, confidence_level),
        calibration_label=None if calibration is None else calibration.label,
        calibration=None
        if tuned is None or calibration is None
        else _accuracy(tuned, setup, confidence_level, calibration.label),
        other_raters=tuple(
            sorted({rater for ratings in held.values() for rater in ratings} - named)
        ),
        warnings=_warnings(accuracy, confidence_level),
    )


class StatisticalJudgeAnalyzer:
    def analyze(
        self,
        holdout: RatingSet,
        setup: JudgeSetup,
        *,
        calibration: RatingSet | None = None,
        confidence_level: float = 0.95,
    ) -> JudgeCalibrationResult:
        return calibrate_judge(
            holdout, setup, calibration=calibration, confidence_level=confidence_level
        )


def select_dimension(ratings: RatingSet, dimension: str | None) -> list[Rating]:
    present = {rating.dimension for rating in ratings.ratings}
    if dimension is None:
        if len(present) > 1:
            names = ", ".join(sorted(repr(name) for name in present))
            raise ValueError(
                f"{ratings.label} has several dimensions ({names}); choose one with --dimension."
            )
        return list(ratings.ratings)
    if dimension not in present:
        raise ValueError(f"Dimension {dimension!r} is not in {ratings.label}.")
    return [rating for rating in ratings.ratings if rating.dimension == dimension]


def group_cases(ratings: list[Rating]) -> Cases:
    cases: Cases = defaultdict(dict)
    for rating in ratings:
        cases[rating.case_id][rating.rater] = rating
    return dict(cases)


def require_raters(cases: Cases, raters: Sequence[str | None], label: str) -> None:
    present = {rater for ratings in cases.values() for rater in ratings}
    for rater in raters:
        if rater is not None and rater not in present:
            raise ValueError(f"Rater {rater!r} has no ratings in {label}.")


def reference_labels(cases: Cases, setup: JudgeSetup) -> set[str]:
    return {
        ratings[setup.reference].value for ratings in cases.values() if setup.reference in ratings
    }


def _listed(labels: set[str]) -> str:
    return ", ".join(sorted(repr(label) for label in labels)) or "none"


def _dimension_of(ratings: RatingSet, dimension: str | None) -> str | None:
    if dimension is not None:
        return dimension
    return next(iter({rating.dimension for rating in ratings.ratings}))


def require_same_dimension(
    first: RatingSet, second: RatingSet, dimension: str | None, role: str
) -> None:
    """Both files hold the analysed dimension (or the same single one when none is named)."""
    first_dimension = _dimension_of(first, dimension)
    second_dimension = _dimension_of(second, dimension)
    if first_dimension != second_dimension:
        raise ValueError(
            f"The holdout is dimension {first_dimension!r} but the {role} file is "
            f"{second_dimension!r}; pass --dimension or use matching files."
        )


def require_no_shared_cases(first: RatingSet, second: RatingSet, role: str) -> None:
    """No case ID in both files, in any dimension, ignoring letter case."""
    first_ids = {rating.case_id.casefold(): rating.case_id for rating in first.ratings}
    second_ids = {rating.case_id.casefold() for rating in second.ratings}
    shared = sorted(first_ids[key] for key in set(first_ids) & second_ids)
    if shared:
        raise ValueError(
            f"The {role} file shares {len(shared)} case ID(s) with {first.label} (in any "
            f"dimension, ignoring letter case), for example {shared[0]!r}; the cases that "
            "measure the judge must not be reused."
        )


def check_judge_labels(
    cases: Cases, rater: str, setup: JudgeSetup, reference_labels: set[str], label: str
) -> None:
    """Each judge-side rater separately: numbers with a threshold, reference labels without."""
    values = {ratings[rater].value for ratings in cases.values() if rater in ratings}
    if setup.judge_threshold is not None:
        for value in values:
            parse_number(value, f"{rater} in {label}")
        return
    if values and all(_is_number(value) for value in values) and not (values <= reference_labels):
        raise ValueError(
            f"{rater}'s ratings in {label} are numeric scores; pass --judge-threshold to say "
            "which scores count as positive."
        )
    unknown = values - reference_labels - {setup.positive_label}
    if unknown:
        raise ValueError(
            f"{rater} uses label(s) the reference never uses in {label}: {_listed(unknown)}. "
            "Map them to reference labels before calibrating; an abstention or error is not "
            "a negative verdict."
        )


def _is_number(text: str) -> bool:
    try:
        parse_number(text, "")
    except ValueError:
        return False
    return True


def judge_positive(rating: Rating, setup: JudgeSetup) -> bool:
    if setup.judge_threshold is None:
        return rating.value == setup.positive_label
    return parse_number(rating.value, rating.rater) >= setup.judge_threshold


def _labelled(cases: Cases, setup: JudgeSetup) -> list[tuple[str, bool, bool]]:
    """(case ID, reference positive, judge positive) for cases with both ratings."""
    return [
        (
            case,
            ratings[setup.reference].value == setup.positive_label,
            judge_positive(ratings[setup.judge], setup),
        )
        for case, ratings in sorted(cases.items())
        if setup.reference in ratings and setup.judge in ratings
    ]


def _accuracy(
    cases: Cases, setup: JudgeSetup, confidence_level: float, label: str
) -> JudgeAccuracy:
    labelled = _labelled(cases, setup)
    if not labelled:
        raise ValueError(f"No case in {label} has both a judge and a reference rating.")
    confusion = _confusion(labelled)
    hits, misses, alarms, rejections = (
        confusion.hits,
        confusion.misses,
        confusion.false_alarms,
        confusion.correct_rejections,
    )
    hit_rate = _wilson(hits, hits + misses, confidence_level)
    false_alarm_rate = _wilson(alarms, alarms + rejections, confidence_level)
    accuracy = _wilson(hits + rejections, len(labelled), confidence_level)
    assert accuracy is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
    references = [reference for _, reference, _ in labelled]
    verdicts = [judge for _, _, judge in labelled]
    if len(set(references)) == 1 or len(set(verdicts)) == 1:
        kappa, kappa_note = (
            None,
            (
                "Cohen's kappa is not informative here: the reference or the judge gave every "
                "case the same verdict, which makes kappa zero or undefined by construction."
            ),
        )
    else:
        kappa, kappa_note = kappa_estimate(references, verdicts, confidence_level)
    return JudgeAccuracy(
        cases=len(labelled),
        missing_reference=sum(
            setup.judge in ratings and setup.reference not in ratings for ratings in cases.values()
        ),
        missing_judge=sum(
            setup.reference in ratings and setup.judge not in ratings for ratings in cases.values()
        ),
        confusion=confusion,
        hit_rate=hit_rate,
        false_alarm_rate=false_alarm_rate,
        precision=_wilson(hits, hits + alarms, confidence_level),
        accuracy=accuracy,
        kappa=kappa,
        kappa_note=kappa_note,
        youden_j=None
        if hit_rate is None or false_alarm_rate is None
        else hit_rate.estimate - false_alarm_rate.estimate,
        misses=tuple(case for case, reference, judge in labelled if reference and not judge),
        false_alarms=tuple(case for case, reference, judge in labelled if judge and not reference),
    )


def _confusion(labelled: Sequence[tuple[str, bool, bool]]) -> Confusion:
    return Confusion(
        hits=sum(reference and judge for _, reference, judge in labelled),
        misses=sum(reference and not judge for _, reference, judge in labelled),
        false_alarms=sum(judge and not reference for _, reference, judge in labelled),
        correct_rejections=sum(not reference and not judge for _, reference, judge in labelled),
    )


def _wilson(successes: int, trials: int, confidence_level: float) -> Estimate | None:
    if trials == 0:
        return None
    interval = wilson_interval(successes, trials, confidence_level)
    return Estimate(
        interval.estimate,
        interval.lower,
        interval.upper,
        f"Wilson {confidence_label(confidence_level)} interval",
    )


def _by_case_type(
    cases: Cases, setup: JudgeSetup, confidence_level: float
) -> tuple[CaseTypeAccuracy, ...]:
    labelled = _labelled(cases, setup)
    types = {case: cases[case][setup.reference].case_type for case, _, _ in labelled}
    if all(case_type is None for case_type in types.values()):
        return ()
    groups: dict[str, list[tuple[str, bool, bool]]] = defaultdict(list)
    for item in labelled:
        groups[types[item[0]] or NO_CASE_TYPE].append(item)
    rows: list[CaseTypeAccuracy] = []
    for case_type in sorted(groups, key=lambda name: (name == NO_CASE_TYPE, name)):
        confusion = _confusion(groups[case_type])
        rows.append(
            CaseTypeAccuracy(
                case_type,
                confusion,
                _wilson(confusion.hits, confusion.hits + confusion.misses, confidence_level),
                _wilson(
                    confusion.false_alarms,
                    confusion.false_alarms + confusion.correct_rejections,
                    confidence_level,
                ),
            )
        )
    return tuple(rows)


def _order_check(cases: Cases, setup: JudgeSetup, confidence_level: float) -> OrderCheck | None:
    rater = setup.order_rater
    if rater is None:
        return None
    pairs = [
        (judge_positive(ratings[setup.judge], setup), judge_positive(ratings[rater], setup))
        for _, ratings in sorted(cases.items())
        if setup.judge in ratings and rater in ratings
    ]
    if not pairs:
        raise ValueError(f"No case has ratings from both {setup.judge!r} and {rater!r}.")
    original = tuple(first for first, _ in pairs)
    reordered = tuple(second for _, second in pairs)
    test = exact_mcnemar(original, reordered)
    flips = test.discordant_count
    flip_rate = _wilson(flips, len(pairs), confidence_level)
    assert flip_rate is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
    return OrderCheck(
        rater=rater,
        cases=len(pairs),
        flips=flips,
        flip_rate=flip_rate,
        positive_only_original=test.baseline_pass_candidate_fail,
        positive_only_reordered=test.baseline_fail_candidate_pass,
        p_value=test.p_value,
    )


def _warnings(accuracy: JudgeAccuracy, confidence_level: float) -> tuple[str, ...]:
    confusion = accuracy.confusion
    positives = confusion.hits + confusion.misses
    negatives = confusion.false_alarms + confusion.correct_rejections
    warnings: list[str] = []
    z = NormalDist().inv_cdf(0.5 + confidence_level / 2)
    if accuracy.cases < FEW_HOLDOUT_CASES:
        warnings.append(
            f"Only {accuracy.cases} held-out cases; DR-0013 plans about 120, so every interval "
            "here is wider than planned."
        )
    for count, noun, rate in (
        (positives, "reference positives", "hit rate"),
        (negatives, "reference negatives", "false-alarm rate"),
    ):
        if count < FEW_IN_CLASS:
            width = f" (about ±{100 * z * sqrt(0.25 / count):.0f} points at worst)" if count else ""
            warnings.append(
                f"Only {count} {noun}: the {rate} is "
                + ("undefined." if count == 0 else f"imprecise{width}.")
            )
    return tuple(warnings)
