"""Rogan-Gladen corrected pass rate with the Lang-Reiczigel interval (DR-0016)."""

from math import sqrt
from statistics import NormalDist

from evalid.domain.agreement import Estimate, RatingSet
from evalid.domain.corrected_rate import CorrectedRate
from evalid.domain.judge import JudgeSetup
from evalid.statistics.counterfactual import confidence_label
from evalid.statistics.judge import (
    calibrate_judge,
    check_judge_labels,
    group_cases,
    judge_positive,
    reference_labels,
    require_no_shared_cases,
    require_raters,
    require_same_dimension,
    select_dimension,
)
from evalid.statistics.pass_rate import wilson_interval

UNSTABLE_J = 0.5


def lang_reiczigel(
    apparent: float,
    cases: int,
    sensitivity: float,
    positives: int,
    specificity: float,
    negatives: int,
    *,
    confidence_level: float,
) -> tuple[float, float, float]:
    """Rogan-Gladen prevalence (unclipped) and Lang-Reiczigel (2014) limits, each clipped to [0, 1].

    Transcribed from R asht::prevSeSp, including its correction of the paper's equation 4.
    Sensitivity comes from `positives` reference positives, specificity from `negatives`.
    Refuses when the adjusted Youden's J is not above 0 (the formula divides by it).
    """
    point = (apparent + specificity - 1) / (sensitivity + specificity - 1)
    z = NormalDist().inv_cdf(1 - (1 - confidence_level) / 2)
    positives_adjusted = positives + 2
    negatives_adjusted = negatives + 2
    se = (positives * sensitivity + 1) / positives_adjusted
    sp = (negatives * specificity + 1) / negatives_adjusted
    cases_adjusted = cases + z**2
    ap = (cases * apparent + z**2 / 2) / cases_adjusted
    if se + sp - 1 <= 0:
        raise ValueError(
            "After the Lang-Reiczigel adjustment the judge is no better than chance "
            f"(adjusted Youden's J {se + sp - 1:.3f}); more held-out labels are needed."
        )
    prevalence = (ap + sp - 1) / (se + sp - 1)
    shift = (
        2
        * z**2
        * (
            prevalence * se * (1 - se) / positives_adjusted
            - (1 - prevalence) * sp * (1 - sp) / negatives_adjusted
        )
    )
    variance = (
        ap * (1 - ap) / cases_adjusted
        + prevalence**2 * se * (1 - se) / positives_adjusted
        + (1 - prevalence) ** 2 * sp * (1 - sp) / negatives_adjusted
    ) / (se + sp - 1) ** 2
    centre = prevalence + shift
    return (
        point,
        min(1.0, max(0.0, centre - z * sqrt(variance))),
        min(1.0, max(0.0, centre + z * sqrt(variance))),
    )


def correct_pass_rate(
    holdout: RatingSet,
    setup: JudgeSetup,
    suite: RatingSet,
    *,
    calibration: RatingSet | None = None,
    confidence_level: float = 0.95,
) -> CorrectedRate:
    """Suite pass rate corrected for the judge's held-out hit and false-alarm rates."""
    result = calibrate_judge(
        holdout, setup, calibration=calibration, confidence_level=confidence_level
    )
    held = result.holdout
    if held.hit_rate is None or held.false_alarm_rate is None:
        raise ValueError("The holdout must define both the hit and the false-alarm rate.")
    sensitivity = held.hit_rate.estimate
    specificity = 1 - held.false_alarm_rate.estimate
    youden = sensitivity + specificity - 1
    if youden <= 0:
        raise ValueError(
            f"Youden's J is {youden:.3f}: on the holdout the judge is no better than chance, "
            "so its verdicts say nothing about the suite's true rate."
        )
    known = reference_labels(group_cases(select_dimension(holdout, setup.dimension)), setup)
    if calibration is not None:
        known |= reference_labels(
            group_cases(select_dimension(calibration, setup.dimension)), setup
        )
    require_same_dimension(holdout, suite, setup.dimension, "suite")
    for other in (holdout, calibration):
        if other is not None:
            require_no_shared_cases(other, suite, "suite")
    cases = group_cases(select_dimension(suite, setup.dimension))
    require_raters(cases, (setup.judge,), suite.label)
    check_judge_labels(cases, setup.judge, setup, known, suite.label)
    verdicts = [
        judge_positive(ratings[setup.judge], setup)
        for _, ratings in sorted(cases.items())
        if setup.judge in ratings
    ]
    flagged = sum(verdicts)
    total = len(verdicts)
    confusion = held.confusion
    point, lower, upper = lang_reiczigel(
        flagged / total,
        total,
        sensitivity,
        confusion.hits + confusion.misses,
        specificity,
        confusion.false_alarms + confusion.correct_rejections,
        confidence_level=confidence_level,
    )
    clipped = min(1.0, max(0.0, point))
    # The Lang-Reiczigel bias shift can move a tiny suite's interval off the clipped point;
    # the reported interval is widened to contain it, and the note says so (DR-0016).
    widened = not lower <= clipped <= upper
    lower, upper = min(lower, clipped), max(upper, clipped)
    failure_note, pass_note = _notes(point, clipped, lower, upper, widened)
    level = confidence_label(confidence_level)
    method = f"Lang-Reiczigel {level} interval (Rogan-Gladen estimate)"
    apparent = wilson_interval(total - flagged, total, confidence_level)
    return CorrectedRate(
        calibration=result,
        suite_label=suite.label,
        suite_cases=total,
        suite_missing_judge=sum(setup.judge not in ratings for ratings in cases.values()),
        suite_other_raters=tuple(
            sorted({rater for ratings in cases.values() for rater in ratings} - {setup.judge})
        ),
        judge_positives=flagged,
        apparent_pass_rate=Estimate(
            apparent.estimate,
            apparent.lower,
            apparent.upper,
            f"Wilson {level} interval; uncorrected for judge errors",
        ),
        sensitivity=sensitivity,
        specificity=specificity,
        youden_j=youden,
        raw_failure_estimate=point,
        corrected_failure_rate=Estimate(clipped, lower, upper, method, failure_note),
        corrected_pass_rate=Estimate(1 - clipped, 1 - upper, 1 - lower, method, pass_note),
        warnings=result.warnings + _warnings(sensitivity, specificity, youden, confidence_level),
    )


class StatisticalCorrectedRateAnalyzer:
    def analyze(
        self,
        holdout: RatingSet,
        setup: JudgeSetup,
        suite: RatingSet,
        *,
        calibration: RatingSet | None = None,
        confidence_level: float = 0.95,
    ) -> CorrectedRate:
        return correct_pass_rate(
            holdout, setup, suite, calibration=calibration, confidence_level=confidence_level
        )


def _notes(
    point: float, clipped: float, lower: float, upper: float, widened: bool
) -> tuple[str | None, str | None]:
    """Notes for the failure-rate and pass-rate lines, each naming its own quantity."""
    notes: list[tuple[str, str]] = []
    if clipped != point:
        cause = (
            f"the judge flagged {'fewer' if point < 0 else 'more'} suite cases than its "
            "held-out error rates allow, a sign that its error rates on the suite differ from "
            "the holdout's or that chance moved the counts"
        )
        notes.append(
            (
                f"The Rogan-Gladen failure-rate estimate was {point:.3f}, outside 0 to 1, and "
                f"was set to {clipped:.0%}: {cause}.",
                f"The Rogan-Gladen failure-rate estimate was {point:.3f}, outside 0 to 1, so "
                f"the corrected pass rate was set to {1 - clipped:.0%}: {cause}.",
            )
        )
    if widened:
        text = (
            "The Lang-Reiczigel interval did not contain the point estimate (its bias "
            "correction moves very small suites) and was widened to include it."
        )
        notes.append((text, text))
    if lower == upper:
        notes.append(
            (
                "The interval has zero width after clipping to 0 to 1. That is not certainty: "
                "it only says the data are consistent with the boundary.",
                "The interval has zero width after clipping to 0 to 1. That is not certainty: "
                "it only says the data are consistent with the boundary.",
            )
        )
    if not notes:
        return None, None
    return " ".join(item[0] for item in notes), " ".join(item[1] for item in notes)


def _warnings(
    sensitivity: float, specificity: float, youden: float, confidence_level: float
) -> tuple[str, ...]:
    warnings: list[str] = []
    for name, value in (("hit rate", sensitivity), ("specificity", specificity)):
        if value < 0.5:
            warnings.append(
                f"The held-out {name} is {value:.1%}, below 0.5; the Lang-Reiczigel interval "
                "was developed for values of at least 0.5."
            )
    if youden < UNSTABLE_J:
        warnings.append(
            f"Youden's J is {youden:.3f}: the correction divides by it, so the estimate is "
            "unstable and the interval wide."
        )
    if not 0.90 <= confidence_level <= 0.99:
        warnings.append(
            f"Confidence level {confidence_level:g} is outside 0.90 to 0.99, where the "
            "Lang-Reiczigel interval was checked."
        )
    return tuple(warnings)
