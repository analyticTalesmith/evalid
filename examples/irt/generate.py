"""Generate the synthetic IRT example (DR-0025). Run: uv run python examples/irt/generate.py

500 support answers scored 0/1 on 10 rubric checks, drawn from a 2PL model with known
discrimination a and difficulty b. polite-tone barely depends on answer quality, and
no-personal-data is passed by almost every answer.
"""

import csv
import random
from math import exp
from pathlib import Path

SEED = 20261224
HERE = Path(__file__).parent
CHECKS = {  # check: (a, b)
    "answers-question": (1.6, -1.2),
    "correct-amount": (2.0, -0.2),
    "correct-dates": (1.4, 0.1),
    "cites-policy": (1.2, 0.6),
    "names-next-step": (1.0, -0.6),
    "right-escalation": (1.8, 1.0),
    "asks-for-missing-info": (0.9, 1.4),
    "plain-language": (0.8, -0.3),
    "polite-tone": (0.2, -1.5),
    "no-personal-data": (1.0, -3.4),
}
SUBJECTS = 500


def main() -> None:
    rng = random.Random(SEED)
    rows: list[tuple[str, str, int]] = []
    for index in range(1, SUBJECTS + 1):
        theta = rng.gauss(0, 1)
        for check, (a, b) in CHECKS.items():
            p = 1 / (1 + exp(-a * (theta - b)))
            rows.append((f"answer-{index:03d}", check, int(rng.random() < p)))
    with (HERE / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("subject_id", "item_id", "score"))
        writer.writerows(rows)


if __name__ == "__main__":
    main()
