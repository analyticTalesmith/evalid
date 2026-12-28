"""Differential item functioning results (rung 5e, DR-0024). Pure data."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class DifSetup:
    reference: str
    focal: str
    excluded_items: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MantelHaenszel:
    """odds_ratio and log_se are None when either sum of the estimator is 0."""

    odds_ratio: float | None
    log_se: float | None
    chi2: float
    p_value: float
    informative_strata: int
    concordant: float  # sum of AD/T; 0 means the item never favours the reference group
    discordant: float  # sum of BC/T; 0 means the item never favours the focal group


@dataclass(frozen=True, slots=True)
class DifItem:
    item: str
    reference_share: float  # share of reference subjects scoring 1
    focal_share: float
    odds_ratio: float | None
    delta: float | None  # ETS delta, -2.35 ln(odds ratio); negative: harder for focal
    delta_se: float | None
    delta_lower: float | None
    delta_upper: float | None
    chi2: float
    p_value: float
    p_holm: float | None
    category: str | None  # ETS A, B or C; None when not estimable
    favours: str | None  # "reference" or "focal"; None when the odds ratio is 1 or undefined
    informative_strata: int


@dataclass(frozen=True, slots=True)
class DifResult:
    label: str
    setup: DifSetup
    confidence_level: float
    reference_subjects: int
    focal_subjects: int
    other_group: int
    without_group: int
    incomplete: int
    without_scores: int  # in the reference or focal group but absent from the scores file
    items: tuple[DifItem, ...]
    notes: tuple[str, ...] = field(default=())
    warnings: tuple[str, ...] = field(default=())
