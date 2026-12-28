"""Item response theory results (rung 5f, DR-0025). Pure data."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class IrtSetup:
    excluded_items: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ItemEstimate:
    """Standard errors are None when the Hessian could not be inverted."""

    item: str
    share: float  # share of subjects with a response who scored 1
    discrimination: float
    discrimination_se: float | None
    difficulty: float
    difficulty_se: float | None
    flags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class InformationPoint:
    theta: float
    information: float
    theta_se: float


@dataclass(frozen=True, slots=True)
class ModelFit:
    name: str
    items: tuple[ItemEstimate, ...]
    log_likelihood: float
    parameters: int
    aic: float
    bic: float
    converged: bool
    max_gradient: float
    reliability: float  # empirical reliability of empirical Bayes scores
    difficulties_defined: bool  # False when the Rasch common slope is indistinguishable from 0
    information: tuple[InformationPoint, ...]


@dataclass(frozen=True, slots=True)
class IrtResult:
    label: str
    subjects: int
    partial_subjects: int  # subjects missing at least one item
    dropped_subjects: int  # subjects with no scores on the analysed items
    blank_scores: int
    excluded_scores: int  # scores on --exclude-item items
    rasch: ModelFit
    two_pl: ModelFit
    lrt_chi2: float
    lrt_df: int
    lrt_p: float
    lrt_trustworthy: bool  # both fits converged, stable, and 2PL at least as likely as Rasch
    notes: tuple[str, ...] = field(default=())
    warnings: tuple[str, ...] = field(default=())
