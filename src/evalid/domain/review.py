"""Blind hand review of two versions' outputs, and the runs `compare` reads from it (DR-0060)."""

import hashlib
from collections.abc import Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass

from evalid.domain.agreement import Rating
from evalid.domain.labelling import LabelCase

VERSIONS = ("baseline", "candidate")


@dataclass(frozen=True, slots=True)
class KeyEntry:
    """Which case and version an item shows. Kept from raters."""

    item_id: str
    case_id: str
    version: str


@dataclass(frozen=True, slots=True)
class VerdictRules:
    pass_labels: frozenset[str]
    fail_labels: frozenset[str]
    reference: str
    excluded_raters: frozenset[str]
    dimension: str | None


@dataclass(frozen=True, slots=True)
class Verdicts:
    """`pass` or `fail` per case for each version, and how the items were decided."""

    baseline: dict[str, str]
    candidate: dict[str, str]
    items: int
    by_reference: int
    by_one_person: int


def mix_outputs(
    baseline: Sequence[LabelCase], candidate: Sequence[LabelCase], seed: int
) -> tuple[tuple[LabelCase, ...], tuple[KeyEntry, ...]]:
    """One shuffled set of items to label, named so that neither case nor version shows.

    A case whose two outputs are identical becomes one item, so it cannot be judged two ways.
    """
    before = {case.case_id: case for case in baseline}
    after = {case.case_id: case for case in candidate}
    unmatched = sorted(before.keys() ^ after.keys())
    if unmatched:
        raise ValueError(
            f"Both versions need the same cases; only one of them has {_listed(unmatched)}."
        )
    formulas = sorted(case_id for case_id in before if case_id.startswith(("=", "+", "-", "@")))
    if formulas:
        raise ValueError(f"Case IDs may not start with =, +, - or @: {_listed(formulas)}.")
    items: list[tuple[LabelCase, tuple[str, ...]]] = []
    for case_id, old in before.items():
        new = after[case_id]
        if old.content == new.content:
            items.append((old, VERSIONS))
        else:
            items += [(old, VERSIONS[:1]), (new, VERSIONS[1:])]
    items.sort(
        key=lambda item: hashlib.sha256(
            f"{seed}\0{item[0].case_id}\0{item[1][0]}".encode()
        ).digest()
    )
    width = max(3, len(str(len(items))))
    mixed: list[LabelCase] = []
    key: list[KeyEntry] = []
    for number, (case, versions) in enumerate(items, start=1):
        item_id = f"item-{number:0{width}d}"
        mixed.append(LabelCase(item_id, case.content, case.case_type))
        key += [KeyEntry(item_id, case.case_id, version) for version in versions]
    return tuple(mixed), tuple(key)


def decide_verdicts(
    ratings: Sequence[Rating], key: Sequence[KeyEntry], rules: VerdictRules
) -> Verdicts:
    """Turn ratings into one verdict per item: the reference rating where there is one,
    otherwise what every person who rated it agrees on. Nothing is guessed or dropped."""
    _check_rules(ratings, rules)
    item_ids = dict.fromkeys(entry.item_id for entry in key)
    by_item: dict[str, dict[str, str]] = {item_id: {} for item_id in item_ids}
    for rating in ratings:
        if rating.case_id not in by_item:
            raise ValueError(
                f"{rating.case_id!r} is not in the key; give the ratings and the key from "
                "the same `review prepare`."
            )
        if rating.dimension == rules.dimension and rating.rater not in rules.excluded_raters:
            by_item[rating.case_id][rating.rater] = rating.value
    unrated = [item_id for item_id, given in by_item.items() if not given]
    if unrated:
        raise ValueError(
            f"{len(unrated)} item(s) have no rating: {_listed(unrated)}. Label them first; "
            "leaving cases out could favor either version."
        )
    passed: dict[str, str] = {}
    disagreed: list[str] = []
    by_reference = by_one_person = 0
    for item_id, given in by_item.items():
        if rules.reference in given:
            by_reference += 1
            labels = [given[rules.reference]]
        else:
            by_one_person += len(given) == 1
            labels = list(given.values())
        meanings = {_meaning(label, rules) for label in labels}
        if len(meanings) > 1:
            disagreed.append(item_id)
            continue
        meaning = meanings.pop()
        if meaning not in ("pass", "fail"):
            raise ValueError(
                f"A rating of {item_id} is in neither --pass nor --fail; say which it means, "
                "or settle that item on the Adjudicate page."
            )
        passed[item_id] = meaning
    if disagreed:
        raise ValueError(
            f"Raters disagree on {len(disagreed)} item(s): {_listed(disagreed)}. Settle each "
            "on the labeling tool's Adjudicate page, then run this again."
        )
    baseline, candidate = (
        {entry.case_id: passed[entry.item_id] for entry in key if entry.version == version}
        for version in VERSIONS
    )
    return Verdicts(baseline, candidate, len(item_ids), by_reference, by_one_person)


def _check_rules(ratings: Sequence[Rating], rules: VerdictRules) -> None:
    both = sorted(rules.pass_labels & rules.fail_labels)
    if both:
        raise ValueError(f"A label cannot mean both pass and fail: {_listed(both)}.")
    absent = sorted(rules.excluded_raters - {rating.rater for rating in ratings})
    if absent:
        raise ValueError(f"--exclude-rater {_listed(absent)} has no ratings.")
    dimensions: AbstractSet[str | None] = {rating.dimension for rating in ratings}
    if rules.dimension not in dimensions:
        named = sorted(name for name in dimensions if name is not None)
        raise ValueError(
            f"Pass --dimension with one of: {_listed(named)}."
            if named
            else "The ratings have no dimension column; omit --dimension."
        )


def _meaning(label: str, rules: VerdictRules) -> str:
    """`pass`, `fail`, or the label itself in a form that is neither."""
    if label in rules.pass_labels:
        return "pass"
    if label in rules.fail_labels:
        return "fail"
    return f"rated {label}"


def _listed(names: Sequence[str]) -> str:
    more = f" and {len(names) - 10} more" if len(names) > 10 else ""
    return ", ".join(names[:10]) + more
