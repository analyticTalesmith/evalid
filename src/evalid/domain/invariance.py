"""Measurement invariance as multi-group 2PL (rung 5g, DR-0026). Pure data."""

from dataclasses import dataclass, field

from evalid.domain.dif import DifSetup


@dataclass(frozen=True, slots=True)
class GroupModel:
    name: str
    parameters: int
    log_likelihood: float
    aic: float
    bic: float
    converged: bool


@dataclass(frozen=True, slots=True)
class LevelTest:
    name: str
    chi2: float
    df: int
    p_value: float


@dataclass(frozen=True, slots=True)
class InvarianceItem:
    """One item's test: the scalar model with this item's a and b free in the focal group."""

    item: str
    reference_share: float
    focal_share: float
    reference_a: float
    reference_b: float
    focal_a: float
    focal_b: float
    chi2: float
    p_value: float
    p_holm: float
    signed_difference: float  # focal minus reference P(1), averaged over focal abilities
    unsigned_difference: float  # the same, of the absolute difference
    converged: bool


@dataclass(frozen=True, slots=True)
class InvarianceResult:
    label: str
    setup: DifSetup
    reference_subjects: int
    focal_subjects: int
    other_group: int
    without_group: int
    without_scores: int
    partial_subjects: int
    blank_scores: int
    configural: GroupModel
    metric: GroupModel
    scalar: GroupModel
    metric_test: LevelTest
    scalar_test: LevelTest
    # In reference SDs, scalar model with only the anchors held equal; None with fewer than
    # 2 anchors or when that model did not converge.
    focal_mean: float | None
    focal_mean_se: float | None
    focal_sd: float | None
    focal_sd_se: float | None
    converged: bool  # every fit, including the anchor (base) model
    # Every fit converged, neither level test rejects at 0.05 and no item is flagged.
    comparable: bool
    anchors: tuple[str, ...]  # items not flagged in the first stage
    purified: bool  # item tests are against the purified anchors (stage 2), not stage 1
    items: tuple[InvarianceItem, ...]
    notes: tuple[str, ...] = field(default=())
    warnings: tuple[str, ...] = field(default=())
