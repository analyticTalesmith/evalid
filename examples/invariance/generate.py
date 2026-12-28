"""Generate the synthetic invariance example (DR-0026).

Run: uv run python examples/invariance/generate.py

400 English (en) and 400 Spanish (es) support answers scored 0/1 on 8 rubric checks under a
2PL model. Spanish answers are a little weaker overall (mean -0.3 SD), which is not a
measurement problem. Two checks are planted to behave differently for Spanish answers:
- cites-policy is harder for Spanish answers at every quality level (uniform DIF);
- plain-language barely tracks quality for Spanish answers: weak Spanish answers pass it
  more often than weak English ones, strong ones less often (non-uniform DIF).
"""

import csv
import random
from math import exp
from pathlib import Path

SEED = 20261225
HERE = Path(__file__).parent
CHECKS = {  # check: (a, b) for English answers
    "answers-question": (1.6, -1.2),
    "correct-amount": (1.8, -0.3),
    "correct-dates": (1.3, 0.0),
    "cites-policy": (1.2, 0.5),
    "names-next-step": (1.0, -0.6),
    "right-escalation": (1.7, 0.9),
    "plain-language": (1.6, 0.0),
    "asks-for-missing-info": (0.9, 1.2),
}
SPANISH = {"cites-policy": (1.2, 1.5), "plain-language": (0.3, 0.0)}
PER_GROUP = 400


def main() -> None:
    rng = random.Random(SEED)
    scores: list[tuple[str, str, int]] = []
    groups: list[tuple[str, str]] = []
    for group, mean in (("en", 0.0), ("es", -0.3)):
        for index in range(1, PER_GROUP + 1):
            subject = f"{group}-{index:03d}"
            groups.append((subject, group))
            theta = rng.gauss(mean, 1.0)
            for check, (a, b) in CHECKS.items():
                if group == "es":
                    a, b = SPANISH.get(check, (a, b))
                p = 1 / (1 + exp(-a * (theta - b)))
                scores.append((subject, check, int(rng.random() < p)))
    with (HERE / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("subject_id", "item_id", "score"))
        writer.writerows(scores)
    with (HERE / "groups.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("subject_id", "group"))
        writer.writerows(groups)


if __name__ == "__main__":
    main()
