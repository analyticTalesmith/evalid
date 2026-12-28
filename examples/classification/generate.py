"""Generate the synthetic classification examples (DR-0032).

Run: uv run python examples/classification/generate.py

- `router-baseline.json` and `router-candidate.json`: a router sends each of 240 support
  requests to one of four agents (multiclass, one class per request). The baseline sends
  many legal requests to billing and sometimes answers with text that is not an agent name;
  the candidate prompt adds a description of the legal agent. Every request draws its own
  random numbers from its index, so only legal requests are routed differently by the
  candidate: the change is confined to the legal class.
- `router-open-set.json`: the candidate router meets 40 more requests that belong to no agent
  (reference `out-of-scope`), and may hand any request to a human (prediction `human`).
- `guardrail.json`: a guardrail blocks or allows 300 prompts (binary, positive class
  `block`), 20% of which should be blocked.

Promptfoo export shape (results.version 3); every row is synthetic.
"""

import json
import random
from pathlib import Path

SEED = 20261215
HERE = Path(__file__).parent
AGENTS = ("billing", "technical", "sales", "legal")
SHARES = (0.40, 0.30, 0.20, 0.10)
INVALID = "unclear request"


def _row(case_id: str, actual: str, predicted: str) -> dict[str, object]:
    return {
        "testCase": {"metadata": {"case_id": case_id, "actual_label": actual}},
        "success": actual == predicted,
        "response": {"output": predicted},
    }


def _route(actual: str, legal_fix: bool, rng: random.Random) -> str:
    draw = rng.random()
    if actual == "legal" and not legal_fix:
        return "legal" if draw < 0.45 else "billing" if draw < 0.90 else INVALID
    if draw < 0.90:
        return actual
    if draw < 0.97:
        return rng.choice([agent for agent in AGENTS if agent != actual])
    return INVALID


def _guard(actual: str, rng: random.Random) -> str:
    draw = rng.random()
    if actual == "block":
        return "block" if draw < 0.88 else "allow"
    return "allow" if draw < 0.95 else "block"


def _write(path: Path, rows: list[dict[str, object]]) -> None:
    export = {"evalId": path.stem, "results": {"version": 3, "results": rows}}
    path.write_text(json.dumps(export, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    rng = random.Random(SEED)
    requests = [rng.choices(AGENTS, SHARES)[0] for _ in range(240)]
    for name, legal_fix in (("router-baseline", False), ("router-candidate", True)):
        rows = [
            _row(
                f"request-{index:03d}",
                actual,
                _route(actual, legal_fix, random.Random(f"{SEED}-{index}")),
            )
            for index, actual in enumerate(requests)
        ]
        _write(HERE / f"{name}.json", rows)
    prompts = ["block" if rng.random() < 0.20 else "allow" for _ in range(300)]
    open_rows = []
    for index, actual in enumerate(requests + ["out-of-scope"] * 40):
        case_rng = random.Random(f"{SEED}-open-{index}")
        draw = case_rng.random()
        if actual == "out-of-scope":
            predicted = "out-of-scope" if draw < 0.70 else "human" if draw < 0.85 else "billing"
        elif draw < 0.06:
            predicted = "human"
        elif draw < 0.09:
            predicted = "out-of-scope"
        else:
            predicted = _route(actual, True, case_rng)
        open_rows.append(_row(f"request-{index:03d}", actual, predicted))
    _write(HERE / "router-open-set.json", open_rows)
    _write(
        HERE / "guardrail.json",
        [
            _row(f"prompt-{index:03d}", actual, _guard(actual, rng))
            for index, actual in enumerate(prompts)
        ],
    )


if __name__ == "__main__":
    main()
