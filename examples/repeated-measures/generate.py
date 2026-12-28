"""Generate the synthetic repeated-measures example (DR-0034, DR-0035).

Run: uv run python examples/repeated-measures/generate.py

A support assistant's 120-case suite runs under four models through one gateway: the
production model `opus-5-5`, its successor `opus-5-6`, another vendor's `vendor-x` and a
local `llama-local`. Every model answers every case, so each case is a block.

- `opus-5-5.json`, `opus-5-6.json`, `vendor-x.json`, `llama-local.json`: minimal Promptfoo v3
  exports with pass/fail and a rubric score. Case difficulty is shared across models. The
  local model is planted to pass less often; opus-5-6 to differ from opus-5-5 by very little.
  Two llama-local rows errored.
- `quality.csv`: the same design in long format (`case_id`, `model`, `outcome`), with a
  rubric score per case and model, plus a constant `suite` column that is ignored.
"""

import csv
import json
import random
from pathlib import Path

SEED = 20261215
HERE = Path(__file__).parent
CASES = 120
MODELS = {"opus-5-5": 0.0, "opus-5-6": 0.01, "vendor-x": -0.03, "llama-local": -0.12}


def _row(case: str, model: str, score: float) -> dict[str, object]:
    return {
        "testCase": {"metadata": {"case_id": case}},
        "success": score >= 0.6,
        "score": round(score, 3),
        "latencyMs": 1000,
        "promptIdx": 0,
        "provider": {"id": f"gateway:{model}"},
        "response": {"cached": False},
    }


def main() -> None:
    rng = random.Random(SEED)
    difficulty = [rng.gauss(0, 0.12) for _ in range(CASES)]
    scores = {
        model: [
            min(1.0, max(0.0, 0.70 + shift + difficulty[i] + rng.gauss(0, 0.08)))
            for i in range(CASES)
        ]
        for model, shift in MODELS.items()
    }
    for model, values in scores.items():
        rows = [_row(f"support-{i:03d}", model, value) for i, value in enumerate(values)]
        if model == "llama-local":
            for index in (14, 77):
                rows[index].update({"success": False, "failureReason": 2, "error": "timeout"})
        document = {"results": {"version": 3, "results": rows}}
        (HERE / f"{model}.json").write_text(json.dumps(document, indent=1) + "\n", "utf-8")
    with (HERE / "quality.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["case_id", "model", "suite", "outcome"])
        for i in range(CASES):
            for model, values in scores.items():
                writer.writerow([f"support-{i:03d}", model, "support-v3", round(values[i], 3)])


if __name__ == "__main__":
    main()
