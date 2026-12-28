"""Draw and seal a holdout split (US-71, DR-0052)."""

import hashlib
import json
import math
import random
from collections.abc import Iterable

from evalid.domain.holdout import SMALL_HOLDOUT, HoldoutManifest, HoldoutSplit

SCHEMA = "evalid.holdout.v1"


def seal(
    seed: int,
    fraction: float,
    max_verdicts: int,
    confidence: float,
    margin: float | None,
    development: Iterable[str],
    holdout: Iterable[str],
) -> str:
    """The SHA-256 of the split's fields in a canonical form. It changes when a case moves,
    or the seed, fraction, verdict limit, confidence or margin changes. It is not a signature:
    anyone can recompute it, so it catches an accidental or casual edit, not a deliberate
    one."""
    fields = {
        "schema": SCHEMA,
        "seed": seed,
        "fraction": fraction,
        "max_verdicts": max_verdicts,
        "confidence": confidence,
        "margin": margin,
        "development": sorted(development),
        "holdout": sorted(holdout),
    }
    canonical = json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def check_settings(
    fraction: float, max_verdicts: int, confidence: float, margin: float | None
) -> None:
    """Refuse settings no split may have; shared by a new split and a manifest read back."""
    if not (math.isfinite(fraction) and 0 < fraction < 1):
        raise ValueError("--fraction must be between 0 and 1, for example 0.3.")
    if max_verdicts < 1:
        raise ValueError("--max-verdicts must be at least 1.")
    if not (math.isfinite(confidence) and 0.5 <= confidence < 1):
        raise ValueError("--confidence must be at least 0.5 and below 1, for example 0.95.")
    if margin is not None and not (math.isfinite(margin) and 0 <= margin < 1):
        raise ValueError("--margin must be a fraction from 0 to below 1, for example 0.05.")


def check_partition(development: tuple[str, ...], holdout: tuple[str, ...]) -> None:
    """Refuse lists that overlap, repeat an id or leave a side empty."""
    if not development or not holdout:
        raise ValueError("A split needs some development cases and some held-out cases.")
    if len(set(development)) != len(development) or len(set(holdout)) != len(holdout):
        raise ValueError("A case id appears twice in one list of the split.")
    if set(development) & set(holdout):
        raise ValueError("A case id is both a development case and a held-out case.")


def split_cases(
    case_ids: Iterable[str],
    fraction: float,
    seed: int,
    max_verdicts: int,
    confidence: float,
    margin: float | None,
) -> HoldoutSplit:
    """Hold out round(fraction x n) distinct cases, drawn uniformly at random with `seed` from
    the sorted ids, so the same cases and seed always give the same split."""
    check_settings(fraction, max_verdicts, confidence, margin)
    cases = sorted(set(case_ids))
    size = round(fraction * len(cases))
    if size < 1 or size >= len(cases):
        raise ValueError(
            f"A fraction of {fraction:g} of {len(cases)} cases leaves no development cases or "
            "no held-out cases; choose a fraction that leaves some of each."
        )
    draw = random.Random(seed)  # noqa: S311 - a seeded, reproducible split, not security (DR-0042)
    held = set(draw.sample(cases, size))
    development = tuple(case for case in cases if case not in held)
    holdout = tuple(case for case in cases if case in held)
    manifest = HoldoutManifest(
        seed,
        fraction,
        max_verdicts,
        confidence,
        margin,
        development,
        holdout,
        seal(seed, fraction, max_verdicts, confidence, margin, development, holdout),
    )
    notes: list[str] = []
    if size < SMALL_HOLDOUT:
        notes.append(
            f"The holdout has {size} cases, fewer than {SMALL_HOLDOUT}: a verdict on it will "
            "have a wide interval and may be inconclusive. More cases make it sharper."
        )
    return HoldoutSplit(manifest, tuple(notes))
