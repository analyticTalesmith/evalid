"""Regenerate the synthetic pairwise example (seeded; no real data or model calls).

Four prompt versions answered the same 60 meal-planning requests; every pair of versions was
judged once per request, by one of two raters. True Bradley-Terry strengths: v1 0 (the
production prompt), v2 +0.5, v3 +0.6, v4 -0.3. About 15% of judgments are ties.
"""

import csv
import math
import random
from pathlib import Path

SEED = 20261220
HERE = Path(__file__).parent
STRENGTH = {"prompt-v1": 0.0, "prompt-v2": 0.5, "prompt-v3": 0.6, "prompt-v4": -0.3}


def main() -> None:
    rng = random.Random(SEED)
    names = list(STRENGTH)
    rows: list[dict[str, str]] = []
    for index in range(60):
        case = f"request-{index + 1:03d}"
        for i, first in enumerate(names):
            for second in names[i + 1 :]:
                a, b = (first, second) if rng.random() < 0.5 else (second, first)
                if rng.random() < 0.15:
                    winner = "tie"
                else:
                    p = 1 / (1 + math.exp(STRENGTH[b] - STRENGTH[a]))
                    winner = a if rng.random() < p else b
                rater = "reviewer-1" if index % 2 else "reviewer-2"
                rows.append(
                    {
                        "case_id": case,
                        "system_a": a,
                        "system_b": b,
                        "winner": winner,
                        "rater": rater,
                    }
                )
    with (HERE / "comparisons.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, ["case_id", "system_a", "system_b", "winner", "rater"], lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
