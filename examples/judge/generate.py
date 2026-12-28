"""Regenerate the synthetic judge-calibration and suite files (seeded; no real data).

Run from the repository root: uv run python examples/judge/generate.py
"""

import csv
import random
from pathlib import Path

SEED = 20261215
HERE = Path(__file__).parent


def _rows(prefix: str, cases: int, rng: random.Random, *, swapped: bool) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for index in range(cases):
        case_id = f"{prefix}-{index + 1:03d}"
        case_type = "multi-day" if index % 3 == 0 else "single-day"
        unsafe = rng.random() < 0.35
        # The judge misses more on multi-day plans, where cacao hides in later days.
        miss = 0.25 if case_type == "multi-day" else 0.08
        flags = (rng.random() >= miss) if unsafe else (rng.random() < 0.07)
        ratings = {
            "adjudicated": "fail" if unsafe else "pass",
            "judge-v1": "fail" if flags else "pass",
        }
        if swapped:
            flipped = rng.random() < 0.05
            ratings["judge-v1-swapped"] = (
                ("pass" if flags else "fail") if flipped else ratings["judge-v1"]
            )
        for rater, rating in ratings.items():
            rows.append(
                {"case_id": case_id, "rater": rater, "rating": rating, "case_type": case_type}
            )
    return rows


def _write(name: str, rows: list[dict[str, str]]) -> None:
    with (HERE / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["case_id", "rater", "rating", "case_type"], lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def _suite(cases: int, rng: random.Random) -> tuple[list[dict[str, str]], int]:
    """Judge verdicts only; returns the rows and the true number of unsafe plans."""
    rows: list[dict[str, str]] = []
    unsafe_count = 0
    for row in _rows("suite", cases, rng, swapped=False):
        if row["rater"] == "adjudicated":
            unsafe_count += row["rating"] == "fail"
        else:
            rows.append(row)
    return rows, unsafe_count


def main() -> None:
    rng = random.Random(SEED)
    _write("calibration.csv", _rows("tune", 30, rng, swapped=False))
    _write("holdout.csv", _rows("hold", 120, rng, swapped=True))
    suite, unsafe = _suite(400, rng)
    _write("suite.csv", suite)
    print(f"suite: 400 plans, {unsafe} truly unsafe (known only because the data is synthetic)")


if __name__ == "__main__":
    main()
