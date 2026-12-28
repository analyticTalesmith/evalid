"""Confusion-matrix, agreement and one-vs-rest measures for a declared classification task.

The task, its classes and (for a binary task) its positive class are declared (DR-0032). A
prediction outside the declared classes is an invalid prediction: incorrect, and counted in a
column of its own. Run errors are excluded and counted.
"""

from collections.abc import Sequence
from math import sqrt
from statistics import NormalDist

from evalid.domain.analysis import (
    AveragedMeasures,
    ClassEstimates,
    ClassificationComparisonResult,
    ClassificationSummary,
    ClassMetrics,
    ClassMetricsComparison,
    OpenSetSummary,
    RateDifference,
    RateEstimate,
    RejectSummary,
)
from evalid.domain.classification import (
    ClassificationCase,
    ClassificationDesign,
    ClassificationRun,
)
from evalid.statistics.agreement import kappa_with_standard_error
from evalid.statistics.bounds import (
    binomial_upper_tail,
    clopper_pearson_interval,
    failure_rate_upper_bound,
)
from evalid.statistics.decision import margin_verdict, newcombe_paired_difference
from evalid.statistics.paired import exact_mcnemar, paired_bootstrap_interval

_INVALID = object()
"""Stands for every invalid prediction in agreement measures: a category of its own."""


def classification_summary(
    run: ClassificationRun, design: ClassificationDesign, confidence_level: float
) -> ClassificationSummary:
    """Measures for one run: every non-error case, against the declared task."""
    _check_confidence(confidence_level)
    _check_references(run, design)
    evaluated = tuple(case for case in run.cases if case.status == "ok")
    return _summarize(run, evaluated, design, confidence_level, _masks_negatives(evaluated, design))


def compare_classification_runs(
    baseline: ClassificationRun,
    candidate: ClassificationRun,
    design: ClassificationDesign,
    confidence_level: float,
    bootstrap_iterations: int,
    seed: int,
    margin: float | None = None,
) -> ClassificationComparisonResult:
    """Two runs on the same cases: each run's measures over the cases both evaluated; the
    accuracy difference is read against `margin`, a fraction declared before the run."""
    baseline_by_id = {case.case_id: case for case in baseline.cases}
    candidate_by_id = {case.case_id: case for case in candidate.cases}
    if baseline_by_id.keys() != candidate_by_id.keys():
        missing_candidate = baseline_by_id.keys() - candidate_by_id.keys()
        missing_baseline = candidate_by_id.keys() - baseline_by_id.keys()
        raise ValueError(
            "Classification runs have different case IDs. "
            f"Missing from candidate: {len(missing_candidate)}; "
            f"missing from baseline: {len(missing_baseline)}."
        )
    _check_confidence(confidence_level)
    if bootstrap_iterations < 1:
        raise ValueError("Bootstrap iterations must be positive.")
    _check_references(baseline, design)
    _check_references(candidate, design)

    all_case_ids = sorted(baseline_by_id)
    for case_id in all_case_ids:
        if baseline_by_id[case_id].actual_label != candidate_by_id[case_id].actual_label:
            raise ValueError(
                "Reference labels differ between baseline and candidate for one or more "
                "aligned cases. Use identical labels for a paired comparison."
            )

    complete_pairs = tuple(
        (baseline_by_id[case_id], candidate_by_id[case_id])
        for case_id in all_case_ids
        if baseline_by_id[case_id].status == "ok" and candidate_by_id[case_id].status == "ok"
    )
    if len(complete_pairs) < 2:
        raise ValueError("At least two aligned non-error classification pairs are required.")

    baseline_cases = tuple(old for old, _ in complete_pairs)
    candidate_cases = tuple(new for _, new in complete_pairs)
    # Both runs show the same class rows: the negative class's too if either run's output
    # could hide errors on negative cases.
    both_rows = _masks_negatives(baseline_cases, design) or _masks_negatives(
        candidate_cases, design
    )
    baseline_summary = _summarize(baseline, baseline_cases, design, confidence_level, both_rows)
    candidate_summary = _summarize(candidate, candidate_cases, design, confidence_level, both_rows)
    baseline_correct = tuple(old.predicted_label == old.actual_label for old, _ in complete_pairs)
    candidate_correct = tuple(new.predicted_label == new.actual_label for _, new in complete_pairs)
    baseline_classes = {item.metrics.label: item.metrics for item in baseline_summary.classes}
    candidate_classes = {item.metrics.label: item.metrics for item in candidate_summary.classes}

    class_comparisons = tuple(
        ClassMetricsComparison(
            label=label,
            baseline=baseline_classes[label],
            candidate=candidate_classes[label],
            sensitivity=_compare_class_rate(
                complete_pairs,
                label,
                is_positive=True,
                confidence_level=confidence_level,
                bootstrap_iterations=bootstrap_iterations,
                seed=seed,
            ),
            false_alarm_rate=_compare_class_rate(
                complete_pairs,
                label,
                is_positive=False,
                confidence_level=confidence_level,
                bootstrap_iterations=bootstrap_iterations,
                seed=seed,
            ),
            candidate_miss_bound=(
                failure_rate_upper_bound(
                    candidate_classes[label].false_negatives,
                    candidate_classes[label].support,
                    confidence_level,
                )
                if candidate_classes[label].support
                else None
            ),
        )
        for label in (design.classes if both_rows else _reported_classes(design))
    )
    accuracy_difference = newcombe_paired_difference(
        baseline_correct, candidate_correct, confidence_level
    )
    return ClassificationComparisonResult(
        design=design,
        baseline=baseline_summary,
        candidate=candidate_summary,
        paired_count=len(complete_pairs),
        excluded_error_pairs=len(all_case_ids) - len(complete_pairs),
        accuracy_test=exact_mcnemar(baseline_correct, candidate_correct),
        accuracy_difference=accuracy_difference,
        confidence_level=confidence_level,
        bootstrap_iterations=bootstrap_iterations,
        seed=seed,
        classes=class_comparisons,
        decision=margin_verdict(accuracy_difference, margin),
    )


def _reported_classes(design: ClassificationDesign) -> tuple[str, ...]:
    """A binary task reports its positive class; a multiclass task every class."""
    return (design.positive,) if design.positive is not None else design.classes


def _masks_negatives(cases: Sequence[ClassificationCase], design: ClassificationDesign) -> bool:
    """True when a binary task's one-vs-rest view could hide errors on negative cases.

    An invalid, rejected or unknown prediction on a negative case counts as a true negative
    for the positive class; the negative class's own row counts it as a false negative.
    """
    if design.task != "binary":
        return False
    negative = next(label for label in design.classes if label != design.positive)
    return any(
        case.actual_label == negative and case.predicted_label not in design.classes
        for case in cases
    )


def _check_confidence(confidence_level: float) -> None:
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")


def _check_references(run: ClassificationRun, design: ClassificationDesign) -> None:
    references = {case.actual_label for case in run.cases}
    if design.reject_label is not None and design.reject_label in references:
        raise ValueError(
            f"A reference label in {run.label} equals the reject label "
            f"{design.reject_label!r}. A rejection is a prediction (the classifier abstained), "
            "never a case's true class. For a case that belongs to no class, declare "
            "--unknown-label (DR-0033)."
        )
    undeclared = sorted(references - set(design.reference_labels))
    if undeclared:
        named = ", ".join(repr(label) for label in undeclared[:5])
        raise ValueError(
            f"Reference label {named} in {run.label} is not a declared class "
            f"({', '.join(design.reference_labels)}). Declare every class with --classes (and "
            "a none-of-the-classes answer with --unknown-label), or correct the reference "
            "labels."
        )


def _summarize(
    run: ClassificationRun,
    cases: tuple[ClassificationCase, ...],
    design: ClassificationDesign,
    confidence_level: float,
    all_class_rows: bool = False,
) -> ClassificationSummary:
    if not cases:
        raise ValueError("Classification measures need at least one case without a run error.")
    n = len(cases)
    classes = design.classes
    rows = design.reference_labels
    columns = design.prediction_labels
    invalid_count = sum(case.predicted_label not in columns for case in cases)
    matrix = tuple(
        tuple(
            sum(c.actual_label == actual and c.predicted_label == predicted for c in cases)
            for predicted in columns
        )
        + (sum(c.actual_label == actual and c.predicted_label not in columns for c in cases),)
        for actual in rows
    )
    correct = sum(case.predicted_label == case.actual_label for case in cases)
    estimates = tuple(_class_estimates(label, cases, confidence_level) for label in classes)
    predictions: list[object] = [
        case.predicted_label if case.predicted_label in columns else _INVALID for case in cases
    ]
    kappa = kappa_with_standard_error([case.actual_label for case in cases], predictions)
    z = NormalDist().inv_cdf(1 - (1 - confidence_level) / 2)
    no_information_rate = max(sum(row) for row in matrix) / n
    undefined = _undefined(estimates)
    reported = set(classes if all_class_rows else _reported_classes(design))
    return ClassificationSummary(
        label=run.label,
        design=design,
        confidence_level=confidence_level,
        case_count=len(run.cases),
        error_count=sum(case.status == "error" for case in run.cases),
        evaluated_count=n,
        invalid_count=invalid_count,
        confusion_matrix=matrix,
        accuracy=_rate(correct, n, confidence_level),
        no_information_rate=no_information_rate,
        accuracy_above_nir_p=binomial_upper_tail(correct, n, no_information_rate),
        kappa=kappa[0] if kappa is not None else None,
        kappa_interval=(
            (kappa[0] - z * kappa[1], kappa[0] + z * kappa[1]) if kappa is not None else None
        ),
        mcc=_matthews(matrix),
        classes=tuple(item for item in estimates if item.metrics.label in reported),
        macro=_average(estimates, weighted=False),
        weighted=_average(estimates, weighted=True),
        undefined=undefined if design.task == "multiclass" else (),
        reject=_reject(cases, design, correct, confidence_level),
        open_set=_open_set(cases, design, confidence_level),
    )


def _reject(
    cases: tuple[ClassificationCase, ...],
    design: ClassificationDesign,
    correct: int,
    confidence_level: float,
) -> RejectSummary | None:
    if design.reject_label is None:
        return None
    reject_label = design.reject_label
    answered = sum(case.predicted_label != reject_label for case in cases)
    return RejectSummary(
        coverage=_rate(answered, len(cases), confidence_level),
        selective_accuracy=_rate(correct, answered, confidence_level),
        rejected_by_class=tuple(
            (
                label,
                sum(
                    c.actual_label == label and c.predicted_label == design.reject_label
                    for c in cases
                ),
            )
            for label in design.reference_labels
        ),
    )


def _open_set(
    cases: tuple[ClassificationCase, ...],
    design: ClassificationDesign,
    confidence_level: float,
) -> OpenSetSummary | None:
    unknown = design.unknown_label
    if unknown is None:
        return None
    unknown_cases = [c for c in cases if c.actual_label == unknown]
    known_cases = [c for c in cases if c.actual_label != unknown]
    caught = sum(c.predicted_label == unknown for c in unknown_cases)
    predicted_unknown = sum(c.predicted_label == unknown for c in cases)
    return OpenSetSummary(
        detection=_rate(caught, len(unknown_cases), confidence_level),
        specificity=_rate(
            sum(c.predicted_label != unknown for c in known_cases),
            len(known_cases),
            confidence_level,
        ),
        detection_ppv=_rate(caught, predicted_unknown, confidence_level),
        known_accuracy=_rate(
            sum(c.predicted_label == c.actual_label for c in known_cases),
            len(known_cases),
            confidence_level,
        ),
    )


def _class_estimates(
    label: str, cases: tuple[ClassificationCase, ...], confidence_level: float
) -> ClassEstimates:
    metrics = _class_metrics(label, cases)
    tp, fp = metrics.true_positives, metrics.false_positives
    tn, fn = metrics.true_negatives, metrics.false_negatives
    n = len(cases)
    return ClassEstimates(
        metrics=metrics,
        sensitivity=_rate(tp, tp + fn, confidence_level),
        specificity=_rate(tn, tn + fp, confidence_level),
        ppv=_rate(tp, tp + fp, confidence_level),
        npv=_rate(tn, tn + fn, confidence_level),
        prevalence=(tp + fn) / n,
        detection_prevalence=(tp + fp) / n,
    )


def _rate(count: int, total: int, confidence_level: float) -> RateEstimate:
    if total == 0:
        return RateEstimate(count, total, None, None, None)
    lower, upper = clopper_pearson_interval(count, total, confidence_level)
    return RateEstimate(count, total, count / total, lower, upper)


def _matthews(matrix: tuple[tuple[int, ...], ...]) -> float | None:
    """Gorodkin's R_K; predicted-only columns (reject, invalid) get empty reference rows."""
    size = len(matrix[0])
    square = [list(row) for row in matrix] + [[0] * size] * (size - len(matrix))
    n = sum(map(sum, square))
    correct = sum(square[k][k] for k in range(size))
    true_totals = [sum(row) for row in square]
    predicted_totals = [sum(row[k] for row in square) for k in range(size)]
    numerator = correct * n - sum(p * t for p, t in zip(predicted_totals, true_totals, strict=True))
    denominator = (n * n - sum(p * p for p in predicted_totals)) * (
        n * n - sum(t * t for t in true_totals)
    )
    return numerator / sqrt(denominator) if denominator > 0 else None


def _average(estimates: Sequence[ClassEstimates], weighted: bool) -> AveragedMeasures:
    """Macro or support-weighted mean; an undefined value counts as 0 (zero_division=0)."""
    weights = [float(item.metrics.support) if weighted else 1.0 for item in estimates]
    total = sum(weights)

    def mean(values: Sequence[float | None]) -> float:
        if total == 0:
            return 0.0
        return sum(w * (v or 0.0) for w, v in zip(weights, values, strict=True)) / total

    return AveragedMeasures(
        sensitivity=mean([item.sensitivity.estimate for item in estimates]),
        ppv=mean([item.ppv.estimate for item in estimates]),
        f1=mean([item.metrics.f1 for item in estimates]),
    )


def _undefined(estimates: Sequence[ClassEstimates]) -> tuple[str, ...]:
    notes: list[str] = []
    for item in estimates:
        label = item.metrics.label
        if item.sensitivity.estimate is None:
            notes.append(f"sensitivity of {label!r} (no reference cases)")
        if item.ppv.estimate is None:
            notes.append(f"PPV of {label!r} (never predicted)")
        if item.metrics.f1 is None:
            notes.append(f"F1 of {label!r} (no reference cases and never predicted)")
    return tuple(notes)


def _class_metrics(label: str, cases: tuple[ClassificationCase, ...]) -> ClassMetrics:
    positives = sum(case.actual_label == label for case in cases)
    negatives = len(cases) - positives
    true_positives = sum(
        case.actual_label == label and case.predicted_label == label for case in cases
    )
    false_negatives = positives - true_positives
    false_positives = sum(
        case.actual_label != label and case.predicted_label == label for case in cases
    )
    true_negatives = negatives - false_positives
    sensitivity = true_positives / positives if positives else None
    false_alarm_rate = false_positives / negatives if negatives else None
    specificity = 1 - false_alarm_rate if false_alarm_rate is not None else None
    precision_denominator = true_positives + false_positives
    precision = true_positives / precision_denominator if precision_denominator else None
    npv_denominator = true_negatives + false_negatives
    negative_predictive_value = true_negatives / npv_denominator if npv_denominator else None
    accuracy = (true_positives + true_negatives) / len(cases)
    f1_denominator = 2 * true_positives + false_positives + false_negatives
    f1 = 2 * true_positives / f1_denominator if f1_denominator else None
    balanced_accuracy = (
        (sensitivity + specificity) / 2
        if sensitivity is not None and specificity is not None
        else None
    )

    d_prime = None
    criterion_c = None
    if positives and negatives:
        hit_rate_corrected = (true_positives + 0.5) / (positives + 1)
        false_alarm_rate_corrected = (false_positives + 0.5) / (negatives + 1)
        hit_z = NormalDist().inv_cdf(hit_rate_corrected)
        false_alarm_z = NormalDist().inv_cdf(false_alarm_rate_corrected)
        d_prime = hit_z - false_alarm_z
        criterion_c = -0.5 * (hit_z + false_alarm_z)

    return ClassMetrics(
        label=label,
        support=positives,
        true_positives=true_positives,
        false_positives=false_positives,
        true_negatives=true_negatives,
        false_negatives=false_negatives,
        sensitivity=sensitivity,
        false_alarm_rate=false_alarm_rate,
        specificity=specificity,
        precision=precision,
        negative_predictive_value=negative_predictive_value,
        accuracy=accuracy,
        f1=f1,
        balanced_accuracy=balanced_accuracy,
        d_prime=d_prime,
        criterion_c=criterion_c,
    )


def _compare_class_rate(
    pairs: tuple[tuple[ClassificationCase, ClassificationCase], ...],
    class_label: str,
    is_positive: bool,
    confidence_level: float,
    bootstrap_iterations: int,
    seed: int,
) -> RateDifference:
    relevant_pairs = tuple(
        pair for pair in pairs if (pair[0].actual_label == class_label) == is_positive
    )
    baseline_values = tuple(float(old.predicted_label == class_label) for old, _ in relevant_pairs)
    candidate_values = tuple(float(new.predicted_label == class_label) for _, new in relevant_pairs)
    rate_name = "sensitivity" if is_positive else "false-positive rate"
    if not relevant_pairs:
        return RateDifference(
            pair_count=0,
            baseline_rate=None,
            candidate_rate=None,
            difference=None,
            interval=None,
            interval_unavailable_reason=f"No paired cases are available for {rate_name}.",
        )

    baseline_rate = sum(baseline_values) / len(baseline_values)
    candidate_rate = sum(candidate_values) / len(candidate_values)
    difference = candidate_rate - baseline_rate
    interval = None
    reason = None
    if len(relevant_pairs) >= 2:
        interval = paired_bootstrap_interval(
            baseline_values,
            candidate_values,
            confidence_level,
            bootstrap_iterations,
            seed,
        )
    else:
        reason = (
            f"A paired-bootstrap interval for {rate_name} needs at least two "
            f"aligned cases in this class stratum; found {len(relevant_pairs)}."
        )
    return RateDifference(
        pair_count=len(relevant_pairs),
        baseline_rate=baseline_rate,
        candidate_rate=candidate_rate,
        difference=difference,
        interval=interval,
        interval_unavailable_reason=reason,
    )


class StatisticalClassificationAnalyzer:
    def summarize(
        self, run: ClassificationRun, design: ClassificationDesign, confidence_level: float
    ) -> ClassificationSummary:
        return classification_summary(run, design, confidence_level)

    def compare(
        self,
        baseline: ClassificationRun,
        candidate: ClassificationRun,
        design: ClassificationDesign,
        confidence_level: float,
        bootstrap_iterations: int,
        seed: int,
        margin: float | None = None,
    ) -> ClassificationComparisonResult:
        return compare_classification_runs(
            baseline, candidate, design, confidence_level, bootstrap_iterations, seed, margin
        )
