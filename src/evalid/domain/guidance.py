"""Choose an analysis from a described design: a generic matcher over a catalogue of
declared designs (US-18, DR-0031). Adding an analysis is adding an entry, not a branch."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Choice:
    value: str
    # Completes "If ...": e.g. "each group has its own cases".
    meaning: str


@dataclass(frozen=True, slots=True)
class Dimension:
    """One detail of a design, asked as `flag` with these choices."""

    name: str
    flag: str
    question: str
    choices: tuple[Choice, ...]

    def choice(self, value: str) -> Choice:
        return next(c for c in self.choices if c.value == value)


@dataclass(frozen=True, slots=True)
class AnalysisEntry:
    """The designs an analysis fits: on each dimension it names, the values it accepts.
    Dimensions it does not name do not matter to it. A fallback applies only when no other
    entry can."""

    key: str
    title: str
    requires: tuple[tuple[str, frozenset[str]], ...]
    supported: bool
    why: str
    assumptions: tuple[str, ...] = ()
    command: str = ""
    workaround: str = ""
    # CLI subcommands the entry names, checked against the CLI by a test.
    commands: tuple[str, ...] = ()
    stories: str = ""
    fallback: bool = False
    # Unsupported because the design rules it out (a label cannot be ranked), not because a
    # method is missing.
    impossible: bool = False


@dataclass(frozen=True, slots=True)
class Alternative:
    """Another answer (its meaning) and the entry it would lead to. When that answer alone
    does not settle an entry, `entry` is the first supported candidate (else the first), and
    `pending` names the details still needed to settle it."""

    meaning: str
    entry: AnalysisEntry
    pending: tuple[str, ...] = ()


Kind = Literal["recommended", "unsupported", "needs-information"]


@dataclass(frozen=True, slots=True)
class Advice:
    kind: Kind
    entry: AnalysisEntry | None
    # Dimensions to answer next (needs-information only).
    questions: tuple[Dimension, ...] = ()
    alternatives: tuple[Alternative, ...] = ()


def advise(
    design: Mapping[str, str],
    dimensions: Sequence[Dimension],
    entries: Sequence[AnalysisEntry],
) -> Advice:
    """Match an (often partial) design to the catalogue. Unknown dimensions are absent."""
    known = {d.name: d for d in dimensions}
    for name, value in design.items():
        if name not in known:
            raise ValueError(f"Unknown design detail {name!r}.")
        if value not in {c.value for c in known[name].choices}:
            raise ValueError(f"{value!r} is not a choice for {known[name].flag}.")
    entry, candidates = _resolve(design, entries)
    if entry is None:
        return Advice(
            "needs-information", None, questions=_questions(design, dimensions, candidates)
        )
    alternatives = _alternatives(entry, design, dimensions, entries)
    kind: Kind = "recommended" if entry.supported else "unsupported"
    return Advice(kind, entry, alternatives=alternatives)


def _status(entry: AnalysisEntry, design: Mapping[str, str]) -> Literal["match", "open", "no"]:
    status: Literal["match", "open", "no"] = "match"
    for name, accepted in entry.requires:
        value = design.get(name)
        if value is None:
            status = "open"
        elif value not in accepted:
            return "no"
    return status


def _resolve(
    design: Mapping[str, str], entries: Sequence[AnalysisEntry]
) -> tuple[AnalysisEntry | None, list[AnalysisEntry]]:
    """The one entry the design settles, or None with the entries still possible."""
    specific = [e for e in entries if not e.fallback]
    found = [e for e in specific if _status(e, design) == "match"]
    if len(found) > 1:
        raise RuntimeError(f"Catalogue entries overlap: {found[0].key} and {found[1].key}.")
    if found:
        return found[0], []
    open_specific = [e for e in specific if _status(e, design) == "open"]
    fallbacks = [e for e in entries if e.fallback and _status(e, design) != "no"]
    if not open_specific:
        settled = [e for e in fallbacks if _status(e, design) == "match"]
        if len(settled) == 1:
            return settled[0], []
        if not fallbacks:
            raise RuntimeError("No catalogue entry covers this design.")
    # Questions come from the specific entries still possible: a fallback only covers what
    # they leave.
    return None, open_specific or fallbacks


def _questions(
    design: Mapping[str, str], dimensions: Sequence[Dimension], candidates: list[AnalysisEntry]
) -> tuple[Dimension, ...]:
    """The unknown details every candidate depends on; if none, the first one any does."""
    needed = [{name for name, _ in e.requires if name not in design} for e in candidates]
    common = [d for d in dimensions if all(d.name in names for names in needed)]
    if common:
        return tuple(common)
    return tuple(d for d in dimensions if any(d.name in names for names in needed))[:1]


def _alternatives(
    entry: AnalysisEntry,
    design: Mapping[str, str],
    dimensions: Sequence[Dimension],
    entries: Sequence[AnalysisEntry],
) -> tuple[Alternative, ...]:
    """For each answer the entry depends on (other than the question), the other answers
    that would lead to a different entry: settled, or still needing some details."""
    by_name = {d.name: d for d in dimensions}
    found: list[Alternative] = []
    seen = {entry.key}
    for name, _ in entry.requires:
        if name == "question" or name not in design:
            continue
        for choice in by_name[name].choices:
            if choice.value == design[name]:
                continue
            changed = {**design, name: choice.value}
            other, candidates = _resolve(changed, entries)
            if other is not None:
                pending: tuple[str, ...] = ()
            else:
                other = next((c for c in candidates if c.supported), candidates[0])
                pending = tuple(d.flag for d in _questions(changed, dimensions, candidates))
            if other.key not in seen:
                seen.add(other.key)
                found.append(Alternative(choice.meaning, other, pending))
    return tuple(found)
