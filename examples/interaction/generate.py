"""Generate the synthetic interaction example (DR-0036).

Run: uv run python examples/interaction/generate.py

A support skill was tuned on `opus-5-5`. Before switching production to `opus-5-6`, the
team runs its 100-case suite under both models, with and without the skill: every case
under all four combinations. `scores.csv` holds one rubric score per case, model and asset
(`no-skill` or `skill`).

Planted: the skill adds about 0.08 on opus-5-5 and about 0.02 on opus-5-6, whose base
quality is a little higher. Case difficulty is shared by all four combinations.
"""

import csv
import random
from pathlib import Path

SEED = 20261216
HERE = Path(__file__).parent
CASES = 100
BASE = {"opus-5-5": 0.66, "opus-5-6": 0.70}
SKILL = {"opus-5-5": 0.08, "opus-5-6": 0.02}


def main() -> None:
    rng = random.Random(SEED)
    with (HERE / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "model", "asset", "outcome"])
        for index in range(CASES):
            difficulty = rng.gauss(0, 0.12)
            for model in BASE:
                for asset in ("no-skill", "skill"):
                    lift = SKILL[model] if asset == "skill" else 0.0
                    score = BASE[model] + lift + difficulty + rng.gauss(0, 0.07)
                    writer.writerow(
                        [f"support-{index:03d}", model, asset, round(min(1, max(0, score)), 3)]
                    )


if __name__ == "__main__":
    main()
