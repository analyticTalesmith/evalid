"""Local labelling and double review (DR-0017): cases, rows and what each screen shows."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LabelCase:
    case_id: str
    content: str
    case_type: str | None


@dataclass(frozen=True, slots=True)
class RatingRow:
    """One row of the DR-0014 ratings file, notes and blank ratings included."""

    case_id: str
    rater: str
    rating: str
    dimension: str | None
    case_type: str | None
    notes: str


@dataclass(frozen=True, slots=True)
class LabellingSetup:
    labels: tuple[str, ...]
    dimension: str | None
    adjudicator: str
    hidden_raters: frozenset[str]
    seed: int


@dataclass(frozen=True, slots=True)
class RaterQueue:
    """A rater's own case order and their own labels; nothing from anyone else.

    `rater` is the name as stored (an existing rater matched ignoring case); `new` is true
    when no rater of that name has labelled anything yet.
    """

    rater: str
    order: tuple[str, ...]
    labelled: dict[str, str]
    new: bool


@dataclass(frozen=True, slots=True)
class RaterCase:
    case_id: str
    content: str
    case_type: str | None
    label: str | None
    notes: str


@dataclass(frozen=True, slots=True)
class HumanRating:
    rater: str
    label: str
    notes: str


@dataclass(frozen=True, slots=True)
class AdjudicationItem:
    case_id: str
    content: str
    case_type: str | None
    ratings: tuple[HumanRating, ...]
    agreed: bool
    reference: str | None
    reference_notes: str
