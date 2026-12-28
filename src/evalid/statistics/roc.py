"""ROC AUC with a DeLong interval, average precision and operating points (DR-0011)."""

import math
from itertools import groupby
from statistics import NormalDist

from evalid.domain.roc import AucEstimate, RocPoint, RocResult
from evalid.domain.thresholds import ScoredRun

MAX_CURVE_POINTS = 21


class StatisticalRocAnalyzer:
    def analyze(
        self,
        run: ScoredRun,
        *,
        thresholds: tuple[float, ...] = (),
        confidence_level: float = 0.95,
    ) -> RocResult:
        return analyze_roc(run, thresholds=thresholds, confidence_level=confidence_level)


def analyze_roc(
    run: ScoredRun,
    *,
    thresholds: tuple[float, ...] = (),
    confidence_level: float = 0.95,
) -> RocResult:
    positives = tuple(
        c.score for c in run.cases if c.status == "ok" and c.positive and c.score is not None
    )
    negatives = tuple(
        c.score for c in run.cases if c.status == "ok" and not c.positive and c.score is not None
    )
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")
    if any(not math.isfinite(t) for t in thresholds):
        raise ValueError("Thresholds must be finite numbers.")
    if len(positives) < 2 or len(negatives) < 2:
        raise ValueError(
            f"ROC analysis needs at least two positive and two negative cases with usable "
            f"scores; {run.label!r} has {len(positives)} positive and {len(negatives)} negative."
        )
    selected = tuple(dict.fromkeys(thresholds or _quartiles((*positives, *negatives))))
    sweep = _sweep(positives, negatives)
    return RocResult(
        label=run.label,
        positive_label=run.positive_label,
        positives=len(positives),
        negatives=len(negatives),
        prevalence=len(positives) / (len(positives) + len(negatives)),
        excluded_errors=sum(c.status == "error" for c in run.cases),
        unusable_scores=sum(c.status == "ok" and c.score is None for c in run.cases),
        auc=delong_auc(positives, negatives, confidence_level),
        average_precision=_average_precision(sweep, len(positives)),
        random_average_precision=random_average_precision(len(positives), len(negatives)),
        operating_points=tuple(roc_point(positives, negatives, t) for t in selected),
        thresholds_source="selected" if thresholds else "quartiles",
        curve=_thin_curve(sweep, len(positives), len(negatives)),
    )


def roc_point(
    positives: tuple[float, ...], negatives: tuple[float, ...], threshold: float | None
) -> RocPoint:
    caught = 0 if threshold is None else sum(s >= threshold for s in positives)
    false_flags = 0 if threshold is None else sum(s >= threshold for s in negatives)
    return _point(threshold, caught, false_flags, len(positives), len(negatives))


def _point(
    threshold: float | None, caught: int, false_flags: int, n_pos: int, n_neg: int
) -> RocPoint:
    flagged = caught + false_flags
    return RocPoint(
        threshold=threshold,
        true_positives=caught,
        false_positives=false_flags,
        true_negatives=n_neg - false_flags,
        false_negatives=n_pos - caught,
        sensitivity=caught / n_pos,
        false_positive_rate=false_flags / n_neg,
        precision=caught / flagged if flagged else None,
    )


def random_average_precision(n_pos: int, n_neg: int) -> float:
    """Expected average precision of a uniformly random ranking (no ties).

    Rank k holds a positive with probability P/n; given that, the expected precision at k
    is (1 + (k - 1)(P - 1)/(n - 1)) / k. Approaches the prevalence only as n grows.
    """
    n = n_pos + n_neg
    return sum((1 + (k - 1) * (n_pos - 1) / (n - 1)) / k for k in range(1, n + 1)) / n


def delong_auc(
    positives: tuple[float, ...], negatives: tuple[float, ...], confidence_level: float = 0.95
) -> AucEstimate:
    """Mann-Whitney AUC (ties count one half) with DeLong et al. (1988) variance.

    Structural components come from midranks: a positive's component is the share of
    negatives it outscores; a negative's is the share of positives that outscore it.
    The interval is computed on the logit scale (Pepe 2003) so it stays inside (0, 1);
    none is given when the AUC is 0 or 1 or the variance is zero.
    """
    n_pos, n_neg = len(positives), len(negatives)
    combined = _midranks((*positives, *negatives))
    within_pos = _midranks(positives)
    within_neg = _midranks(negatives)
    v10 = [(combined[i] - within_pos[i]) / n_neg for i in range(n_pos)]
    v01 = [1 - (combined[n_pos + j] - within_neg[j]) / n_pos for j in range(n_neg)]
    estimate = sum(v10) / n_pos
    standard_error = math.sqrt(_variance(v10) / n_pos + _variance(v01) / n_neg)
    lower = upper = None
    if 0 < estimate < 1 and standard_error > 0:
        z = NormalDist().inv_cdf(1 - (1 - confidence_level) / 2)
        logit = math.log(estimate / (1 - estimate))
        half = z * standard_error / (estimate * (1 - estimate))
        lower, upper = _expit(logit - half), _expit(logit + half)
    return AucEstimate(estimate, standard_error, lower, upper, confidence_level)


def average_precision(positives: tuple[float, ...], negatives: tuple[float, ...]) -> float:
    """Step-wise average precision: sum of (R_k - R_k-1) * P_k over distinct thresholds."""
    return _average_precision(_sweep(positives, negatives), len(positives))


Sweep = list[tuple[float, int, int]]  # (threshold, cumulative TP, cumulative FP), descending


def _sweep(positives: tuple[float, ...], negatives: tuple[float, ...]) -> Sweep:
    """One pass over the scores sorted high to low: counts flagged at each distinct score."""
    labelled = sorted(
        [(s, True) for s in positives] + [(s, False) for s in negatives], reverse=True
    )
    points: Sweep = []
    caught = false_flags = 0
    for score, group in groupby(labelled, key=lambda item: item[0]):
        for _, positive in group:
            caught += positive
            false_flags += not positive
        points.append((score, caught, false_flags))
    return points


def _average_precision(sweep: Sweep, n_pos: int) -> float:
    total, previous = 0.0, 0
    for _, caught, false_flags in sweep:
        total += (caught - previous) / n_pos * caught / (caught + false_flags)
        previous = caught
    return total


def _thin_curve(sweep: Sweep, n_pos: int, n_neg: int) -> tuple[RocPoint, ...]:
    """At most MAX_CURVE_POINTS points from flag-nothing to flag-everything, ends kept."""
    last = len(sweep)  # index 0 is flag-nothing; index i is sweep[i - 1]
    picks = sorted({round(k * last / (MAX_CURVE_POINTS - 1)) for k in range(MAX_CURVE_POINTS)})
    return tuple(
        _point(None, 0, 0, n_pos, n_neg) if i == 0 else _point(*sweep[i - 1], n_pos, n_neg)
        for i in picks
    )


def _quartiles(scores: tuple[float, ...]) -> tuple[float, ...]:
    """Observed scores at the 25th, 50th and 75th percentiles (nearest rank)."""
    ordered = sorted(scores)
    return tuple(ordered[max(math.ceil(q * len(ordered)) - 1, 0)] for q in (0.25, 0.5, 0.75))


def _midranks(values: tuple[float, ...]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        for k in range(start, end + 1):
            ranks[order[k]] = (start + end) / 2 + 1
        start = end + 1
    return ranks


def _variance(values: list[float]) -> float:
    mean = sum(values) / len(values)
    return sum((v - mean) ** 2 for v in values) / (len(values) - 1)


def _expit(value: float) -> float:
    return 1 / (1 + math.exp(-value))
