"""Generate the synthetic multi-group mean comparison example (DR-0030).

Run: uv run python examples/anova/generate.py

`scores.csv` holds rubric quality scores (0 to 1) for four prompt variants of a support
assistant. Each variant answered its own 50 tickets, so the groups are independent. The
`terse` variant is planted to score lower and to vary more. A fifth, retired variant
(`legacy`, 12 tickets) is in the file but not compared.

`pilot.csv` holds minutes to resolution for a small pilot of three routing rules, 8 tickets
each: few units, with resolution time's usual long right tail.
"""

import csv
import random
from pathlib import Path

SEED = 20261230
HERE = Path(__file__).parent


def _write(path: Path, rows: list[tuple[str, str, float]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["unit_id", "group", "value"])
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(SEED)
    scores: list[tuple[str, str, float]] = []
    for variant, size, centre, spread in (
        ("baseline", 50, 0.72, 0.10),
        ("friendly", 50, 0.74, 0.10),
        ("structured", 50, 0.75, 0.09),
        ("terse", 50, 0.66, 0.16),
        ("legacy", 12, 0.60, 0.10),
    ):
        for index in range(size):
            value = min(1.0, max(0.0, rng.gauss(centre, spread)))
            scores.append((f"{variant}-{index:03d}", variant, round(value, 3)))
    _write(HERE / "scores.csv", scores)
    pilot: list[tuple[str, str, float]] = []
    for rule in ("round-robin", "skills-based", "load-aware"):
        for index in range(8):
            minutes = 35 * rng.lognormvariate(0, 0.6)
            pilot.append((f"{rule}-{index:02d}", rule, round(minutes, 1)))
    _write(HERE / "pilot.csv", pilot)


if __name__ == "__main__":
    main()
