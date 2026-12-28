"""Classical item analysis results (rung 5c, DR-0022). Pure data."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ItemScore:
    subject_id: str
    item_id: str
    value: str


@dataclass(frozen=True, slots=True)
class ItemScoreSet:
    label: str
    scores: tuple[ItemScore, ...]
    blank_scores: int
    subjects: tuple[str, ...] = ()  # every subject in the file, including blank-only ones


@dataclass(frozen=True, slots=True)
class ItemSetup:
    excluded_items: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ItemStatistics:
    """One item. item_total and its interval are None when the item or the rest is constant."""

    item: str
    mean: float
    sd: float
    binary: bool
    item_total: float | None
    lower: float | None
    upper: float | None
    alpha_if_deleted: float | None
    flags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ItemAnalysisResult:
    label: str
    setup: ItemSetup
    confidence_level: float
    subjects: int
    dropped_subjects: int
    blank_scores: int
    excluded_scores: int
    alpha: float
    alpha_lower: float
    alpha_upper: float
    items: tuple[ItemStatistics, ...]
    notes: tuple[str, ...] = field(default=())
    warnings: tuple[str, ...] = field(default=())
