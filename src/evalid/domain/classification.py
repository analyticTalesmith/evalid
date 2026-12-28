"""Classification records that do not depend on a source export format."""

from dataclasses import dataclass
from typing import Literal

ClassificationStatus = Literal["ok", "error"]
ClassificationTask = Literal["binary", "multiclass"]


@dataclass(frozen=True, slots=True)
class ClassificationDesign:
    """The declared task: its classes and, for a binary task, the positive class (DR-0032)."""

    task: ClassificationTask
    classes: tuple[str, ...]
    positive: str | None
    reject_label: str | None = None
    """A prediction meaning the classifier abstained; never a reference (DR-0033)."""
    unknown_label: str | None = None
    """A reference and a prediction meaning none of the declared classes (DR-0033)."""

    @property
    def reference_labels(self) -> tuple[str, ...]:
        """The declared classes, then the unknown label when declared."""
        return self.classes + ((self.unknown_label,) if self.unknown_label is not None else ())

    @property
    def prediction_labels(self) -> tuple[str, ...]:
        """Every valid prediction: reference labels, then the reject label when declared."""
        return self.reference_labels + (
            (self.reject_label,) if self.reject_label is not None else ()
        )

    def __post_init__(self) -> None:
        if any(not name.strip() for name in self.classes):
            raise ValueError("Class names must not be empty.")
        for kind, label in (("reject", self.reject_label), ("unknown", self.unknown_label)):
            if label is None:
                continue
            if not label.strip():
                raise ValueError(f"The {kind} label must not be empty.")
            if label in self.classes:
                raise ValueError(
                    f"The {kind} label {label!r} is also a declared class; it must differ from "
                    "every class."
                )
        if self.reject_label is not None and self.reject_label == self.unknown_label:
            raise ValueError(
                "The reject label and the unknown label must differ: abstaining is not the "
                "same as answering that a case belongs to no class (DR-0033)."
            )
        repeated = sorted({name for name in self.classes if self.classes.count(name) > 1})
        if repeated:
            raise ValueError(f"Class {repeated[0]!r} is declared more than once.")
        if self.task == "binary":
            if len(self.classes) != 2:
                raise ValueError(
                    "A binary task has exactly two classes; "
                    f"{len(self.classes)} were declared. Use --task multiclass for three or more."
                )
            if self.positive not in self.classes:
                raise ValueError(
                    "A binary task needs its positive class, one of the two declared classes "
                    "(--positive): the class whose detection sensitivity and PPV describe."
                )
        else:
            if len(self.classes) < 3:
                raise ValueError(
                    "A multiclass task has three or more classes. For two classes use "
                    "--task binary and name the positive class with --positive."
                )
            if self.positive is not None:
                raise ValueError(
                    "A multiclass task has no positive class: every class is reported "
                    "one-vs-rest. Remove --positive, or use --task binary for two classes."
                )


@dataclass(frozen=True, slots=True)
class ClassificationCase:
    case_id: str
    actual_label: str
    predicted_label: str | None
    status: ClassificationStatus


@dataclass(frozen=True, slots=True)
class ClassificationRun:
    label: str
    eval_id: str | None
    cases: tuple[ClassificationCase, ...]

    def __post_init__(self) -> None:
        case_ids = tuple(case.case_id for case in self.cases)
        if any(not case_id.strip() for case_id in case_ids):
            raise ValueError("Classification case IDs must not be empty.")
        if len(set(case_ids)) != len(case_ids):
            raise ValueError("Classification case IDs must be unique within a run.")
        if any(not case.actual_label.strip() for case in self.cases):
            raise ValueError("Classification reference labels must not be empty.")
