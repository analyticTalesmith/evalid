"""Generate the synthetic DIF example (DR-0024). Run: uv run python examples/dif/generate.py

Support answers in English (reference) and Spanish (focal) are scored 0/1 on 12 rubric checks
under a Rasch model. Spanish answers are a little weaker overall, which is not DIF. One check,
cites-policy, is planted to be harder for Spanish answers of the same overall quality, as if
the judge did not recognise translated policy section names.
"""

import csv
import random
from math import exp
from pathlib import Path

SEED = 20261223
HERE = Path(__file__).parent
CHECKS = {
    "answers-question": -1.4,
    "correct-amount": -0.6,
    "correct-dates": -0.3,
    "cites-policy": 0.2,
    "names-next-step": -0.9,
    "no-invented-policy": -1.1,
    "asks-for-missing-info": 0.6,
    "polite-tone": -1.8,
    "plain-language": -0.2,
    "right-escalation": 0.9,
    "no-personal-data": -1.5,
    "concise": 0.4,
}
PLANTED = {"cites-policy": 1.1}
PER_GROUP = 300


def main() -> None:
    rng = random.Random(SEED)
    scores: list[tuple[str, str, int]] = []
    groups: list[tuple[str, str]] = []
    for group, shift in (("en", 0.0), ("es", -0.3)):
        for index in range(1, PER_GROUP + 1):
            subject = f"{group}-{index:03d}"
            groups.append((subject, group))
            theta = rng.gauss(shift, 1.0)
            for check, difficulty in CHECKS.items():
                extra = PLANTED.get(check, 0.0) if group == "es" else 0.0
                p = 1 / (1 + exp(-(theta - difficulty - extra)))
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
