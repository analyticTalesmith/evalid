"""Judge bias probe results (rung 4b, DR-0019). Pure data."""

from dataclasses import dataclass

from evalid.domain.analysis import WilsonInterval


@dataclass(frozen=True, slots=True)
class CaseFacts:
    """One row of the case-facts file; a missing column is None."""

    case_id: str
    base_case_id: str | None
    variant: str | None
    source: str | None


@dataclass(frozen=True, slots=True)
class CaseFactsSet:
    label: str
    columns: tuple[str, ...]
    cases: tuple[CaseFacts, ...]


@dataclass(frozen=True, slots=True)
class MeanDifference:
    """A difference in means; lower and upper are None when no interval can be computed."""

    estimate: float
    lower: float | None
    upper: float | None
    statistic: float | None
    df: float | None
    p_value: float | None
    confidence_level: float
    method: str


@dataclass(frozen=True, slots=True)
class SpreadRatio:
    """Judge SD over reference SD on the same cases (Pitman-Morgan)."""

    estimate: float
    lower: float
    upper: float
    p_value: float
    confidence_level: float


@dataclass(frozen=True, slots=True)
class ExactShare:
    """A binomial share with its two-sided exact (Clopper-Pearson) interval."""

    successes: int
    trials: int
    estimate: float
    lower: float
    upper: float
    confidence_level: float


@dataclass(frozen=True, slots=True)
class ProbeSetup:
    probe: str
    judge: str
    dimension: str | None = None
    reference: str | None = None
    original: str | None = None
    padded: str | None = None
    own_source: str | None = None
    scale_min: float | None = None
    scale_max: float | None = None


@dataclass(frozen=True, slots=True)
class PositionResult:
    label: str
    setup: ProbeSetup
    pairs: int
    dropped_pairs: int
    consistent: int
    tie_both: int
    favours_first: int
    favours_second: int
    leans_first: int
    leans_second: int
    consistency: WilsonInterval
    first_share: ExactShare | None
    sign_test_p: float | None
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VerbosityResult:
    label: str
    setup: ProbeSetup
    pairs: int
    dropped_pairs: int
    higher: int
    same: int
    lower: int
    binary: bool
    shift: MeanDifference
    sign_test_p: float
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GroupMeans:
    cases: int
    judge_mean: float
    reference_mean: float


@dataclass(frozen=True, slots=True)
class SelfPreferenceResult:
    label: str
    setup: ProbeSetup
    own: GroupMeans
    other: GroupMeans
    dropped_cases: int
    gap: MeanDifference
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ScaleEnds:
    judge_low: float
    judge_high: float
    reference_low: float
    reference_high: float


@dataclass(frozen=True, slots=True)
class CentralTendencyResult:
    label: str
    setup: ProbeSetup
    cases: int
    dropped_cases: int
    judge_mean: float
    reference_mean: float
    judge_sd: float
    reference_sd: float
    spread: SpreadRatio
    shift: MeanDifference
    ends: ScaleEnds | None
    warnings: tuple[str, ...]


ProbeResult = PositionResult | VerbosityResult | SelfPreferenceResult | CentralTendencyResult
