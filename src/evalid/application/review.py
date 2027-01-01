"""Blind hand review of two versions, ending in the runs `compare` reads (DR-0060)."""

from pathlib import Path

from evalid.domain.ports import CasesReader, RatingsReader, ReviewStore
from evalid.domain.review import VerdictRules, Verdicts, decide_verdicts, mix_outputs


class ReviewService:
    def __init__(self, cases: CasesReader, ratings: RatingsReader, store: ReviewStore) -> None:
        self._cases = cases
        self._ratings = ratings
        self._store = store

    def prepare(self, baseline: Path, candidate: Path, cases: Path, key: Path, *, seed: int) -> int:
        """Write the mixed items and their key; return how many items there are to label."""
        if cases.resolve() == key.resolve():
            raise ValueError("--cases and --key must be different files.")
        items, entries = mix_outputs(self._cases.read(baseline), self._cases.read(candidate), seed)
        self._store.write_items(cases, key, items, entries)
        return len(items)

    def runs(
        self, ratings: Path, key: Path, baseline: Path, candidate: Path, rules: VerdictRules
    ) -> Verdicts:
        """Write one new run file per version, or nothing when any item cannot be decided or
        either file exists."""
        verdicts = decide_verdicts(
            self._ratings.read(ratings).ratings, self._store.read_key(key), rules
        )
        self._store.write_runs({baseline: verdicts.baseline, candidate: verdicts.candidate})
        return verdicts
