"""Generate the synthetic calibration example (DR-0027).

Run: uv run python examples/calibration/generate.py

A judge states the probability that each of 400 support answers is correct. Against the
reference labels, the judge ranks answers well but is overconfident: its true log-odds are
about 0.6 times its stated log-odds, a little shifted towards "correct". The export also has
two provider errors, two outputs that are not numbers and one probability above 1, so the
report shows how they are counted.
"""

import json
import random
from math import exp, log
from pathlib import Path

SEED = 20261226
HERE = Path(__file__).parent
CASES = 400


def _row(index: int, label: str, output: str, success: bool = True) -> dict[str, object]:
    row: dict[str, object] = {
        "testCase": {
            "metadata": {"case_id": f"answer-{index:03d}", "actual_label": label},
            "vars": {"answer": "synthetic"},
        },
        "promptIdx": 0,
        "provider": {"id": "local-fake"},
        "success": success,
        "score": None,
        "response": {"output": output},
    }
    if not success:
        row["error"] = "synthetic provider error"
        row["response"] = None
    return row


def main() -> None:
    rng = random.Random(SEED)
    rows: list[dict[str, object]] = []
    for index in range(CASES):
        stated = min(max(rng.betavariate(1.2, 1.0), 0.01), 0.99)
        true_logit = 0.3 + 0.6 * log(stated / (1 - stated))
        correct = rng.random() < 1 / (1 + exp(-true_logit))
        rows.append(_row(index, "correct" if correct else "incorrect", f"{stated:.2f}"))
    rows.append(_row(CASES, "correct", "", success=False))
    rows.append(_row(CASES + 1, "incorrect", "", success=False))
    rows.append(_row(CASES + 2, "correct", "probably right"))
    rows.append(_row(CASES + 3, "incorrect", "n/a"))
    rows.append(_row(CASES + 4, "correct", "1.20"))
    export = {"evalId": "local-eval", "results": {"version": 3, "results": rows}}
    (HERE / "judge-probabilities.json").write_text(json.dumps(export) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
