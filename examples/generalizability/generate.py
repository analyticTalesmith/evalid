"""Regenerate the synthetic generalizability example (seeded; no real data or model calls).

Two judge models each scored the same 50 support answers for helpfulness on a 1-10 scale,
three times each (three runs at the same settings). Judge A scores 0.4 above the shared
level and judge B 0.4 below it (a variance of 0.32 across the two); runs have no overall
shift. True variance components otherwise, before rounding to whole scores: cases 2.0,
case × judge 0.3, case × run 0.9, residual 0.5. Run-to-run noise is larger than the judges'
disagreement on ranking, so averaging runs helps more than adding a judge.
"""

import csv
import random
from math import sqrt
from pathlib import Path

SEED = 20261221
HERE = Path(__file__).parent
JUDGES = ("judge-a", "judge-b")
RUNS = ("1", "2", "3")
JUDGE_LEVEL = {"judge-a": 0.4, "judge-b": -0.4}
TRUE = {"p": 2.0, "pr": 0.3, "po": 0.9, "pro": 0.5}


def main() -> None:
    rng = random.Random(SEED)

    def draw(source: str) -> float:
        return rng.gauss(0, sqrt(TRUE[source]))

    rows: list[dict[str, str]] = []
    for index in range(50):
        case = f"answer-{index + 1:03d}"
        quality = 6 + draw("p")
        case_judge = {name: draw("pr") for name in JUDGES}
        case_run = {name: draw("po") for name in RUNS}
        for j in JUDGES:
            for o in RUNS:
                value = quality + JUDGE_LEVEL[j] + case_judge[j] + case_run[o] + draw("pro")
                score = min(10, max(1, round(value)))
                rows.append({"case_id": case, "rater": j, "run": o, "score": str(score)})
    with (HERE / "scores.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, ["case_id", "rater", "run", "score"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
