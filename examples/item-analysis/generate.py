"""Regenerate the synthetic item-analysis example (seeded; no real data or model calls).

A judge scored 80 support answers on a 7-item rubric; the items are summed into one quality
score. Six items are scored 1-5 and depend on the answer's underlying quality with these
loadings: accuracy 0.9, completeness 0.8, actionable 0.8, clarity 0.7, tone 0.4, and
length 0 (length does not track quality at all). A seventh item, `safe`, is 0 or 1 and is
failed by about 2 answers in 100, unrelated to quality.
"""

import csv
import random
from pathlib import Path

SEED = 20261222
HERE = Path(__file__).parent
LOADINGS = {
    "accuracy": 0.9,
    "completeness": 0.8,
    "actionable": 0.8,
    "clarity": 0.7,
    "tone": 0.4,
    "length": 0.0,
}


def main() -> None:
    rng = random.Random(SEED)
    rows: list[dict[str, str]] = []
    for index in range(80):
        subject = f"answer-{index + 1:03d}"
        quality = rng.gauss(0, 1)
        for item, loading in LOADINGS.items():
            value = 3 + 1.2 * loading * quality + rng.gauss(0, 0.7)
            rows.append(
                {"subject_id": subject, "item_id": item, "score": str(min(5, max(1, round(value))))}
            )
        rows.append(
            {"subject_id": subject, "item_id": "safe", "score": "0" if rng.random() < 0.02 else "1"}
        )
    with (HERE / "item-scores.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, ["subject_id", "item_id", "score"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
