# Example consumers (synthetic)

Three synthetic consumers show the [consumer gate contract](../../docs/runbooks/consumer-gate.md).
Each holds only configuration, cases and Promptfoo exports; no statistics code.
`recipe-checks` and `support-triage` use the placeholder case content `synthetic`, and
`tests/test_consumer_contract.py` checks their verdicts. `meal-planner` has synthetic case
text, recorded replies and six gate configs; `tests/test_meal_planner_example.py` checks it.

| Consumer | Design | Change | Verdict | Exit |
|---|---|---|---|---:|
| `recipe-checks` | 80 cases, one run each | Fixes most baseline failures | improved | 0 |
| `support-triage` | 30 cases x 4 repeats | Breaks `escalation` cases | regressed | 1 |
| [`meal-planner`](meal-planner/README.md) | 200 constraint + 120 exact cases, real Promptfoo runs over recorded replies | Drops the cacao rule while improving plans | regressed on the constraint gate; passes if pooled, unless the allergy cases are declared critical | 1 |

```
uv run evalid gate --config examples/consumers/recipe-checks/eval-gate.toml
uv run evalid gate --config examples/consumers/support-triage/eval-gate.toml
```

Reports are written to each consumer's `out/` folder (not committed).
