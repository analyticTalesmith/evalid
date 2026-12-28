"""Generate the synthetic mean comparison example (DR-0029).

Run: uv run python examples/means/generate.py

`baseline.json` and `candidate.json` are minimal Promptfoo v3 exports of one support
assistant before and after a prompt change, on the same 60 cases. Each row has a rubric
score from 0 to 1, a latency in milliseconds and a cost. The candidate is planted to score a
little higher and to answer more slowly, with latency's usual long right tail. One candidate
row errored, and three candidate rows came from Promptfoo's cache.

`ratings.csv` holds human 1-5 helpfulness ratings for two independent sets of
conversations, one per user segment, 40 and 45 conversations.
"""

import csv
import json
import random
from pathlib import Path

SEED = 20261228
HERE = Path(__file__).parent
CASES = 60


def _row(case: str, score: float, latency: float, cost: float) -> dict[str, object]:
    return {
        "testCase": {"metadata": {"case_id": case}},
        "success": score >= 0.5,
        "score": round(score, 3),
        "latencyMs": round(latency),
        "cost": round(cost, 6),
        "promptIdx": 0,
        "provider": {"id": "local:support-assistant"},
        "response": {"cached": False},
    }


def _export(path: Path, rows: list[dict[str, object]]) -> None:
    document = {"results": {"version": 3, "results": rows}}
    path.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    rng = random.Random(SEED)
    baseline: list[dict[str, object]] = []
    candidate: list[dict[str, object]] = []
    for index in range(CASES):
        case = f"support-{index:03d}"
        difficulty = rng.gauss(0, 0.12)
        base_score = min(1.0, max(0.0, 0.66 + difficulty + rng.gauss(0, 0.08)))
        cand_score = min(1.0, max(0.0, 0.71 + difficulty + rng.gauss(0, 0.08)))
        length = rng.lognormvariate(0, 0.5)
        base_latency = 1400 * length * rng.lognormvariate(0, 0.35)
        cand_latency = 1650 * length * rng.lognormvariate(0, 0.35)
        baseline.append(_row(case, base_score, base_latency, 0.0004 * length))
        candidate.append(_row(case, cand_score, cand_latency, 0.0005 * length))
    errored = candidate[17]
    errored.update({"success": False, "failureReason": 2, "error": "provider timeout"})
    for index in (5, 31, 44):
        candidate[index]["response"] = {"cached": True}
        candidate[index]["latencyMs"] = 0
    _export(HERE / "baseline.json", baseline)
    _export(HERE / "candidate.json", candidate)
    with (HERE / "ratings.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["unit_id", "group", "value"])
        for segment, size, weights in (
            ("new-users", 40, (0.05, 0.12, 0.30, 0.35, 0.18)),
            ("returning-users", 45, (0.04, 0.08, 0.22, 0.38, 0.28)),
        ):
            for index in range(size):
                rating = rng.choices((1, 2, 3, 4, 5), weights)[0]
                writer.writerow([f"{segment}-{index:03d}", segment, rating])


if __name__ == "__main__":
    main()
