"""Proper scoring rules and calibration of predicted probabilities (US-41, DR-0027)."""

from bisect import bisect_left
from collections.abc import Sequence
from math import inf, log, sqrt
from statistics import NormalDist

from evalid.domain.calibration import (
    SCALES,
    CalibrationBin,
    CalibrationResult,
    CoxCalibration,
    MurphyDecomposition,
    Scale,
    ScoreEstimate,
)
from evalid.domain.thresholds import ScoredRun
from evalid.statistics.distributions import normal_cdf
from evalid.statistics.irt import log_sigmoid, sigmoid
from evalid.statistics.pass_rate import wilson_interval
from evalid.statistics.roc import delong_auc

FEW_CASES = 100
FEW_IN_BIN = 10
MAX_BINS = 1000


def brier_score(outcomes: Sequence[int], probabilities: Sequence[float]) -> float:
    """Mean squared difference between outcome and probability (binary, not halved)."""
    pairs = zip(outcomes, probabilities, strict=True)
    return sum((y - p) ** 2 for y, p in pairs) / len(outcomes)


def _case_log_loss(y: int, p: float) -> float:
    q = p if y else 1 - p
    return inf if q <= 0 else -log(q)


def log_loss(outcomes: Sequence[int], probabilities: Sequence[float]) -> float:
    """Mean negative log-likelihood; infinite after any confident miss."""
    pairs = zip(outcomes, probabilities, strict=True)
    return sum(_case_log_loss(y, p) for y, p in pairs) / len(outcomes)


def _mean_interval(values: Sequence[float], z: float) -> ScoreEstimate:
    n = len(values)
    mean = sum(values) / n
    if mean == inf:
        return ScoreEstimate(inf, None, None)
    sd = sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))
    half = z * sd / sqrt(n)
    # Both scores are non-negative; the normal approximation can cross 0 in small samples.
    return ScoreEstimate(mean, max(mean - half, 0.0), mean + half)


def calibration_bins(
    outcomes: Sequence[int], probabilities: Sequence[float], bins: int, confidence: float
) -> list[CalibrationBin]:
    """Equal-width bins as in scikit-learn's calibration_curve (1.x): edges i/bins, found by
    a left-side search, so a value on an edge goes to the lower bin and 0 to the first."""
    edges = [i * (1 / bins) for i in range(1, bins)]  # numpy.linspace's interior edges
    members: list[list[int]] = [[] for _ in range(bins)]
    for i, p in enumerate(probabilities):
        members[bisect_left(edges, p)].append(i)
    result: list[CalibrationBin] = []
    for k, indexes in enumerate(members):
        lower, upper = k / bins, (k + 1) / bins
        if not indexes:
            result.append(CalibrationBin(lower, upper, 0, None, None, None, None, False))
            continue
        ones = sum(outcomes[i] for i in indexes)
        mean = sum(probabilities[i] for i in indexes) / len(indexes)
        wilson = wilson_interval(ones, len(indexes), confidence)
        result.append(
            CalibrationBin(
                lower,
                upper,
                len(indexes),
                mean,
                ones / len(indexes),
                wilson.lower,
                wilson.upper,
                not wilson.lower <= mean <= wilson.upper,
            )
        )
    return result


def _murphy(
    bins: Sequence[CalibrationBin], rate: float, n: int, brier: float
) -> MurphyDecomposition:
    reliability = resolution = 0.0
    for b in bins:
        if b.count and b.mean_predicted is not None and b.observed is not None:
            reliability += b.count * (b.mean_predicted - b.observed) ** 2 / n
            resolution += b.count * (b.observed - rate) ** 2 / n
    uncertainty = rate * (1 - rate)
    return MurphyDecomposition(
        reliability, resolution, uncertainty, brier - (reliability - resolution + uncertainty)
    )


def spiegelhalter(
    outcomes: Sequence[int], probabilities: Sequence[float]
) -> tuple[float, float] | None:
    """Spiegelhalter (1986) z and its two-sided p-value; None when its variance is zero
    (every probability is 0.5, where the Brier score cannot depart from its expectation)."""
    numerator = variance = 0.0
    for y, p in zip(outcomes, probabilities, strict=True):
        numerator += (y - p) * (1 - 2 * p)
        variance += (1 - 2 * p) ** 2 * p * (1 - p)
    if variance <= 0:
        return None
    z = numerator / sqrt(variance)
    return z, 2 * normal_cdf(-abs(z))


def _log_likelihood(outcomes: Sequence[int], logits: Sequence[float], a: float, b: float) -> float:
    total = 0.0
    for y, x in zip(outcomes, logits, strict=True):
        eta = a + b * x
        total += log_sigmoid(eta) if y else log_sigmoid(-eta)
    return total


def _recalibration(
    outcomes: Sequence[int], logits: Sequence[float]
) -> tuple[float, float, list[list[float]], bool]:
    """Logistic regression y ~ a + b*logit(p) by Newton-Raphson with step halving.

    Returns a, b, their covariance (the inverse information at the estimate) and whether the
    steps converged. Perfectly separated outcomes have no finite estimate and do not converge.
    """
    a = b = 0.0
    covariance = [[inf, 0.0], [0.0, inf]]
    current = _log_likelihood(outcomes, logits, a, b)
    for _ in range(200):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for y, x in zip(outcomes, logits, strict=True):
            p = sigmoid(a + b * x)
            w = p * (1 - p)
            g0 += y - p
            g1 += (y - p) * x
            h00 += w
            h01 += w * x
            h11 += w * x * x
        det = h00 * h11 - h01 * h01
        if det <= 0:
            return a, b, [[inf, 0.0], [0.0, inf]], False
        covariance = [[h11 / det, -h01 / det], [-h01 / det, h00 / det]]
        step_a = covariance[0][0] * g0 + covariance[0][1] * g1
        step_b = covariance[1][0] * g0 + covariance[1][1] * g1
        if max(abs(step_a), abs(step_b)) < 1e-10:
            return a, b, covariance, True
        scale = 1.0
        for _ in range(60):
            trial = _log_likelihood(outcomes, logits, a + scale * step_a, b + scale * step_b)
            if trial >= current - 1e-12:
                break
            scale /= 2
        a, b = a + scale * step_a, b + scale * step_b
        current = _log_likelihood(outcomes, logits, a, b)
    return a, b, covariance, False


def _in_the_large(outcomes: Sequence[int], logits: Sequence[float]) -> tuple[float, float]:
    """Intercept of y ~ 1 with offset logit(p), and its standard error.

    The score sum(y - expit(a + x)) falls strictly as a rises, from the number of positives
    to minus the number of negatives, so its root is bracketed and found by bisection.
    """

    def score(a: float) -> float:
        return sum(y - sigmoid(a + x) for y, x in zip(outcomes, logits, strict=True))

    low, high = -1.0, 1.0
    while score(low) <= 0:
        low *= 2
    while score(high) >= 0:
        high *= 2
    for _ in range(200):
        middle = (low + high) / 2
        if score(middle) > 0:
            low = middle
        else:
            high = middle
        if high - low < 1e-13:
            break
    large = (low + high) / 2
    information = sum(sigmoid(large + x) * (1 - sigmoid(large + x)) for x in logits)
    return large, 1 / sqrt(information)


def _cox_problem(inside: Sequence[tuple[int, float]]) -> str | None:
    """Why the calibration intercept and slope cannot be fitted, or None if they can."""
    positives = [p for y, p in inside if y]
    negatives = [p for y, p in inside if not y]
    if len(positives) < 2 or len(negatives) < 2:
        return (
            "The calibration intercept and slope are not fitted: fewer than 2 positives or 2 "
            "negatives have a probability strictly between 0 and 1."
        )
    if len(set(positives + negatives)) == 1:
        return (
            "The calibration intercept and slope are not fitted: every probability strictly "
            "between 0 and 1 is the same, so there is no slope to estimate."
        )
    if max(negatives) < min(positives) or max(positives) < min(negatives):
        return (
            "The calibration intercept and slope are not fitted: the probabilities separate "
            "the outcomes completely, so the slope has no finite estimate. Calibration has to "
            "be judged from the table."
        )
    if max(negatives) == min(positives) or max(positives) == min(negatives):
        return (
            "The calibration intercept and slope are not fitted: the outcomes overlap only at "
            "one tied probability, so the slope has no finite estimate. Calibration has to be "
            "judged from the table."
        )
    return None


def _cox(outcomes: Sequence[int], logits: Sequence[float], confidence: float) -> CoxCalibration:
    """Cox (1958) calibration intercept and slope, and calibration-in-the-large."""
    z = NormalDist().inv_cdf(1 - (1 - confidence) / 2)
    a, b, covariance, converged = _recalibration(outcomes, logits)
    se_a, se_b = sqrt(covariance[0][0]), sqrt(covariance[1][1])
    large, se_large = _in_the_large(outcomes, logits)
    return CoxCalibration(
        cases=len(outcomes),
        intercept=a,
        intercept_lower=a - z * se_a,
        intercept_upper=a + z * se_a,
        slope=b,
        slope_lower=b - z * se_b,
        slope_upper=b + z * se_b,
        large=large,
        large_lower=large - z * se_large,
        large_upper=large + z * se_large,
        converged=converged,
    )


def analyze_calibration(
    run: ScoredRun, scale: str, bins: int = 10, confidence_level: float = 0.95
) -> CalibrationResult:
    if scale not in SCALES:
        raise ValueError(f"--scale must be one of {', '.join(SCALES)}; got {scale!r}.")
    if not 2 <= bins <= MAX_BINS:
        raise ValueError(f"--bins must be between 2 and {MAX_BINS}; got {bins}.")
    if not 0 < confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")
    declared: Scale = "percent" if scale == "percent" else "probability"
    top = 100.0 if declared == "percent" else 1.0
    errors = unusable = out_of_scale = 0
    outcomes: list[int] = []
    probabilities: list[float] = []
    for case in run.cases:
        if case.status == "error":
            errors += 1
        elif case.score is None:
            unusable += 1
        elif not 0 <= case.score <= top:
            out_of_scale += 1
        else:
            outcomes.append(int(case.positive))
            probabilities.append(case.score / top)
    positives = sum(outcomes)
    negatives = len(outcomes) - positives
    if positives < 2 or negatives < 2:
        hint = ""
        if declared == "probability" and out_of_scale:
            hint = " If the outputs are percentages, use --scale percent."
        raise ValueError(
            f"{positives} positive and {negatives} negative cases have a probability on the "
            f"{declared} scale ({errors} provider errors, {unusable} outputs that are not "
            f"numbers and {out_of_scale} outside the scale were left out); at least 2 "
            f"positives and 2 negatives are needed.{hint}"
        )
    n = len(outcomes)
    z = NormalDist().inv_cdf(1 - (1 - confidence_level) / 2)
    brier_values = [(y - p) ** 2 for y, p in zip(outcomes, probabilities, strict=True)]
    loss_values = [_case_log_loss(y, p) for y, p in zip(outcomes, probabilities, strict=True)]
    confident = sum(1 for v in loss_values if v == inf)
    brier = _mean_interval(brier_values, z)
    rate = positives / n
    table = calibration_bins(outcomes, probabilities, bins, confidence_level)
    ece = sum(
        b.count * abs(b.observed - b.mean_predicted) / n
        for b in table
        if b.observed is not None and b.mean_predicted is not None
    )
    inside = [(y, p) for y, p in zip(outcomes, probabilities, strict=True) if 0 < p < 1]
    cox = None
    cox_problem = _cox_problem(inside)
    if cox_problem is None:
        cox = _cox([y for y, _ in inside], [log(p / (1 - p)) for _, p in inside], confidence_level)
    z_stat = p_stat = None
    test = spiegelhalter([y for y, _ in inside], [p for _, p in inside]) if inside else None
    if test is not None:
        z_stat, p_stat = test
    auc = delong_auc(
        tuple(p for y, p in zip(outcomes, probabilities, strict=True) if y),
        tuple(p for y, p in zip(outcomes, probabilities, strict=True) if not y),
        confidence_level,
    )
    return CalibrationResult(
        label=run.label,
        positive_label=run.positive_label,
        scale=declared,
        confidence_level=confidence_level,
        cases=n,
        positives=positives,
        errors=errors,
        unusable=unusable,
        out_of_scale=out_of_scale,
        confident_misses=confident,
        mean_predicted=sum(probabilities) / n,
        observed_rate=rate,
        brier=brier,
        brier_skill=1 - brier.value / (rate * (1 - rate)),
        log_loss=_mean_interval(loss_values, z),
        bins=tuple(table),
        murphy=_murphy(table, rate, n, brier.value),
        expected_calibration_error=ece,
        cox=cox,
        cox_excluded=n - len(inside),
        spiegelhalter_z=z_stat,
        spiegelhalter_p=p_stat,
        auc=auc,
        notes=_notes(),
        warnings=_warnings(
            n, table, confident, cox, cox_problem, declared, probabilities, z_stat is not None
        ),
    )


def _notes() -> tuple[str, ...]:
    return (
        "Calibration asks whether stated probabilities match observed frequencies; "
        "discrimination asks whether positives get higher probabilities than negatives. "
        "Either can be good while the other is poor.",
        "The calibration table and the expected calibration error depend on the bins; the "
        "Cox intercept and slope and Spiegelhalter's test do not.",
        "The Brier skill score compares with always predicting this sample's own positive "
        "rate, which flatters that reference slightly.",
    )


def _warnings(
    n: int,
    table: Sequence[CalibrationBin],
    confident: int,
    cox: CoxCalibration | None,
    cox_problem: str | None,
    scale: Scale,
    probabilities: Sequence[float],
    spiegelhalter_defined: bool,
) -> tuple[str, ...]:
    warnings: list[str] = []
    if not spiegelhalter_defined:
        warnings.append(
            "Spiegelhalter's test is undefined: every probability strictly between 0 and 1 is "
            "0.5 (or none is), so its variance is zero."
        )
    at_most_one = sum(1 for p in probabilities if p <= 0.01)
    if scale == "percent" and at_most_one >= 0.9 * n:
        warnings.append(
            f"{at_most_one} of {n} values are at most 1 on the percent scale (a probability of "
            "at most 1%); if the outputs are 0-1 probabilities, use --scale probability."
        )
    if n < FEW_CASES:
        warnings.append(
            f"Only {n} usable cases: fewer than {FEW_CASES}, so calibration evidence is weak."
        )
    sparse = [b for b in table if 0 < b.count < FEW_IN_BIN]
    if sparse:
        warnings.append(
            f"{len(sparse)} bins have fewer than {FEW_IN_BIN} cases; their observed rates are "
            "imprecise (see their intervals)."
        )
    if confident:
        warnings.append(
            f"{confident} confident misses (probability 0 for an event that happened, or 1 for "
            "one that did not) make the log loss infinite; they are not clipped."
        )
    if cox_problem is not None:
        warnings.append(cox_problem)
    if cox is not None and not cox.converged:
        warnings.append(
            "The calibration intercept and slope fit did not converge; treat them as unreliable."
        )
    return tuple(warnings)


class StatisticalCalibrationAnalyzer:
    def analyze(
        self, run: ScoredRun, scale: str, bins: int, confidence_level: float
    ) -> CalibrationResult:
        return analyze_calibration(run, scale, bins, confidence_level)
