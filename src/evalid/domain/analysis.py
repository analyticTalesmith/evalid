"""Analysis results passed between application and presentation modules."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.classification import ClassificationDesign


@dataclass(frozen=True, slots=True)
class WilsonInterval:
    successes: int
    trials: int
    confidence_level: float
    estimate: float
    lower: float
    upper: float


@dataclass(frozen=True, slots=True)
class RunSummary:
    label: str
    case_count: int
    evaluated_count: int
    passes: int
    failures: int
    errors: int
    pass_rate: WilsonInterval | None


@dataclass(frozen=True, slots=True)
class McNemarResult:
    baseline_pass_candidate_fail: int
    baseline_fail_candidate_pass: int
    discordant_count: int
    p_value: float
    pass_rate_difference: float


@dataclass(frozen=True, slots=True)
class PairedBootstrapInterval:
    pair_count: int
    mean_difference: float
    confidence_level: float
    lower: float
    upper: float
    iterations: int
    seed: int


@dataclass(frozen=True, slots=True)
class DifferenceInterval:
    """Interval for a candidate-minus-baseline difference, with the method that produced it."""

    estimate: float
    lower: float
    upper: float
    confidence_level: float
    method: str


@dataclass(frozen=True, slots=True)
class RatioInterval:
    """Interval for a ratio of two rates, with the method that produced it."""

    estimate: float
    lower: float
    upper: float
    confidence_level: float
    method: str


@dataclass(frozen=True, slots=True)
class FailureBound:
    """Upper confidence bound on a failure or miss rate from a finite sample."""

    failures: int
    trials: int
    confidence_level: float
    upper: float
    rule_of_three: float | None


@dataclass(frozen=True, slots=True)
class SamplePlan:
    """Planned number of cases with the method and assumptions behind it."""

    cases: int
    method: str
    assumptions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RepeatSummary:
    """Units and flakiness for a design that ran every case more than once."""

    case_count: int
    excluded_cases: int
    baseline_observations: int
    candidate_observations: int
    baseline_flaky_case_ids: tuple[str, ...]
    candidate_flaky_case_ids: tuple[str, ...]
    baseline_flaky_rate: float | None
    candidate_flaky_rate: float | None


@dataclass(frozen=True, slots=True)
class CaseChange:
    """A case whose pass rate changed between runs (0 or 1 for single runs)."""

    case_id: str
    tags: tuple[str, ...]
    baseline_rate: float
    candidate_rate: float


@dataclass(frozen=True, slots=True)
class TagChange:
    """Pass-rate change for the cases that carry one tag."""

    tag: str
    cases: int
    regressions: int
    improvements: int
    baseline_rate: float
    candidate_rate: float


@dataclass(frozen=True, slots=True)
class Drilldown:
    """Where a comparison changed: cases that moved and tags ordered worst first."""

    regressed: tuple[CaseChange, ...]
    improved: tuple[CaseChange, ...]
    by_tag: tuple[TagChange, ...]


Verdict = Literal["improved", "non_inferior", "regressed", "inconclusive"]


@dataclass(frozen=True, slots=True)
class MarginDecision:
    """Decision read from a difference interval and an optional predeclared margin."""

    verdict: Verdict
    margin: float | None
    interval: DifferenceInterval
    explanation: str
    no_verdict: bool = False
    """Inconclusive because the data can't support any verdict, whatever the interval says."""


@dataclass(frozen=True, slots=True)
class ComparisonResult:
    baseline: RunSummary
    candidate: RunSummary
    paired_count: int
    excluded_error_pairs: int
    mcnemar: McNemarResult | None
    pass_rate_difference_interval: DifferenceInterval
    decision: MarginDecision
    candidate_failure_bound: FailureBound
    score_interval: PairedBootstrapInterval | None
    score_unavailable_reason: str | None
    repeats: RepeatSummary | None = None
    drilldown: Drilldown | None = None


@dataclass(frozen=True, slots=True)
class ClassMetrics:
    label: str
    support: int
    true_positives: int
    false_positives: int
    true_negatives: int
    false_negatives: int
    sensitivity: float | None
    false_alarm_rate: float | None
    specificity: float | None
    precision: float | None
    negative_predictive_value: float | None
    accuracy: float
    f1: float | None
    balanced_accuracy: float | None
    d_prime: float | None
    criterion_c: float | None


@dataclass(frozen=True, slots=True)
class RateEstimate:
    """A proportion with its exact interval; None when its denominator is zero."""

    count: int
    total: int
    estimate: float | None
    lower: float | None
    upper: float | None


@dataclass(frozen=True, slots=True)
class ClassEstimates:
    """One class treated as positive and every other class as negative (one-vs-rest)."""

    metrics: ClassMetrics
    sensitivity: RateEstimate
    specificity: RateEstimate
    ppv: RateEstimate
    npv: RateEstimate
    prevalence: float
    detection_prevalence: float


@dataclass(frozen=True, slots=True)
class AveragedMeasures:
    sensitivity: float
    ppv: float
    f1: float


@dataclass(frozen=True, slots=True)
class RejectSummary:
    """The reject option: how often the classifier answered, and how well when it did."""

    coverage: RateEstimate
    selective_accuracy: RateEstimate
    rejected_by_class: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class OpenSetSummary:
    """Known-versus-unknown detection, and accuracy on cases with a declared class."""

    detection: RateEstimate
    """Cases whose reference is the unknown label that were predicted unknown."""
    specificity: RateEstimate
    """Cases with a declared class that were not predicted unknown."""
    detection_ppv: RateEstimate
    known_accuracy: RateEstimate


@dataclass(frozen=True, slots=True)
class ClassificationSummary:
    """One run's measures for a declared classification task (DR-0032)."""

    label: str
    design: ClassificationDesign
    confidence_level: float
    case_count: int
    error_count: int
    evaluated_count: int
    invalid_count: int
    confusion_matrix: tuple[tuple[int, ...], ...]
    """Rows: reference labels. Columns: prediction labels, then invalid predictions."""
    accuracy: RateEstimate
    no_information_rate: float
    accuracy_above_nir_p: float
    kappa: float | None
    kappa_interval: tuple[float, float] | None
    mcc: float | None
    classes: tuple[ClassEstimates, ...]
    macro: AveragedMeasures
    weighted: AveragedMeasures
    undefined: tuple[str, ...]
    """Per-class values with a zero denominator, which count as 0 in the averages."""
    reject: RejectSummary | None = None
    open_set: OpenSetSummary | None = None


@dataclass(frozen=True, slots=True)
class RateDifference:
    pair_count: int
    baseline_rate: float | None
    candidate_rate: float | None
    difference: float | None
    interval: PairedBootstrapInterval | None
    interval_unavailable_reason: str | None


@dataclass(frozen=True, slots=True)
class ClassMetricsComparison:
    label: str
    baseline: ClassMetrics
    candidate: ClassMetrics
    sensitivity: RateDifference
    false_alarm_rate: RateDifference
    candidate_miss_bound: FailureBound | None


@dataclass(frozen=True, slots=True)
class ClassificationComparisonResult:
    design: ClassificationDesign
    baseline: ClassificationSummary
    candidate: ClassificationSummary
    paired_count: int
    excluded_error_pairs: int
    accuracy_test: McNemarResult
    accuracy_difference: DifferenceInterval
    confidence_level: float
    bootstrap_iterations: int
    seed: int
    classes: tuple[ClassMetricsComparison, ...]
    decision: MarginDecision
    """The accuracy difference read against the predeclared margin, as `compare` reads a pass
    rate."""
