"""Generate the synthetic categorical comparison example (DR-0028).

Run: uv run python examples/categorical/generate.py

Three prompt variants each handle a separate set of support tickets: one ticket per row,
every ticket seen by one variant only, so the groups are independent. Each outcome is one
of resolved, escalated, wrong answer or refused. Variant `terse` is planted to refuse more
often; `baseline` and `friendly` share one distribution.

A second file, `pilot.csv`, is a small pilot (8 tickets per variant) where expected counts
are too sparse for the chi-square approximation, so the exact test is used.
"""

import csv
import random
from pathlib import Path

SEED = 20261227
HERE = Path(__file__).parent
OUTCOMES = ("resolved", "escalated", "wrong-answer", "refused")
SHARED = (0.62, 0.20, 0.12, 0.06)
TERSE = (0.50, 0.18, 0.12, 0.20)


def _write(path: Path, sizes: dict[str, int], rng: random.Random) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["unit_id", "group", "outcome"])
        for group, size in sizes.items():
            weights = TERSE if group == "terse" else SHARED
            for index in range(size):
                outcome = rng.choices(OUTCOMES, weights)[0]
                writer.writerow([f"{path.stem}-{group}-{index:03d}", group, outcome])


def main() -> None:
    rng = random.Random(SEED)
    _write(HERE / "tickets.csv", {"baseline": 200, "friendly": 200, "terse": 200}, rng)
    _write(HERE / "pilot.csv", {"baseline": 8, "terse": 8}, rng)


if __name__ == "__main__":
    main()
