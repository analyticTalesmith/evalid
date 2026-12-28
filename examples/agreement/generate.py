"""Regenerate meal-plan-reviews.csv: synthetic double-reviewed meal plans (seeded, no real data).

Run from the repository root: uv run python examples/agreement/generate.py
"""

import csv
import random
from pathlib import Path

CASES = 150
SEED = 20261214


def main() -> None:
    rng = random.Random(SEED)
    rows: list[dict[str, str]] = []
    for index in range(CASES):
        case_id = f"plan-{index + 1:03d}"
        case_type = "multi-day" if index % 3 == 0 else "single-day"
        # Allergen: clear rule, reviewers rarely differ; 20% of plans truly unsafe.
        unsafe = rng.random() < 0.20
        # Tone: a judgement call; reviewers differ more often, more so on multi-day plans.
        warm = rng.random() < 0.55
        tone_noise = 0.25 if case_type == "multi-day" else 0.12
        for rater in ("reviewer-a", "reviewer-b"):
            allergen = unsafe if rng.random() >= 0.04 else not unsafe
            rows.append(
                {
                    "case_id": case_id,
                    "rater": rater,
                    "rating": "fail" if allergen else "pass",
                    "dimension": "allergen",
                    "case_type": case_type,
                }
            )
            tone = warm if rng.random() >= tone_noise else not warm
            skipped = rater == "reviewer-b" and index % 50 == 7
            rows.append(
                {
                    "case_id": case_id,
                    "rater": rater,
                    "rating": "" if skipped else ("warm" if tone else "flat"),
                    "dimension": "tone",
                    "case_type": case_type,
                }
            )
    target = Path(__file__).with_name("meal-plan-reviews.csv")
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["case_id", "rater", "rating", "dimension", "case_type"],
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
