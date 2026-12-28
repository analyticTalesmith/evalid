"""Regenerate the synthetic rubric-score example (seeded; no real data).

Sixty meal plans scored 1 to 5 for "helpfulness" by three judges. Each plan has a true
quality; judge-b is lenient (+0.6) and judge-c keeps to the middle of the scale.
"""

import csv
import random
from pathlib import Path

SEED = 20261218
HERE = Path(__file__).parent


def _clip(value: float) -> int:
    return max(1, min(5, round(value)))


def main() -> None:
    rng = random.Random(SEED)
    rows: list[dict[str, str]] = []
    for index in range(60):
        quality = rng.gauss(3.0, 0.9)
        case_id = f"plan-{index + 1:03d}"
        scores = {
            "judge-a": quality + rng.gauss(0, 0.5),
            "judge-b": quality + 0.6 + rng.gauss(0, 0.5),
            "judge-c": 3 + 0.5 * (quality - 3) + rng.gauss(0, 0.4),
        }
        for rater, value in scores.items():
            rows.append(
                {
                    "case_id": case_id,
                    "rater": rater,
                    "rating": str(_clip(value)),
                    "dimension": "helpfulness",
                }
            )
    rows.append(
        {"case_id": "plan-061", "rater": "judge-a", "rating": "4", "dimension": "helpfulness"}
    )
    with (HERE / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, ["case_id", "rater", "rating", "dimension"], lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
