# Example: JSONL as input

The smallest input any harness can write: one JSON object per line, one line per case run ([DR-0047](../../docs/decisions/DR-0047-jsonl-and-inspect-inputs.md)). `baseline.jsonl` and `candidate.jsonl` are the [getting-started](../getting-started/README.md) Promptfoo exports rewritten as JSONL, so every result below matches that walkthrough exactly; a test checks it.

```json
{"case_id": "ticket-01", "outcome": "pass", "score": 1, "latency_ms": 1775, "cost": 0, "expected": "billing", "predicted": "billing"}
```

| Field | Needed for |
|---|---|
| `case_id` | always |
| `outcome`: `pass`, `fail` or `error` | `compare`, `gate` |
| `case_version` | `gate`, to notice an edited case; change it when the case's inputs or checks change |
| `score`, `latency_ms`, `cost` | `means --metric score`, `latency`, `cost` |
| `expected`, `predicted` | `classification compare` and `report` |
| `expected` | also `gate`, which refuses a case whose expected answer changed |
| `tags` (list of strings) | the case and tag drill-down |
| `checks` (object of names to `true`, `false` or `null`) | `critical_checks` in the gate |

Other fields are ignored and never read, so prompts and outputs can stay in the file without reaching a report. A repeated `case_id` means the case was run more than once.

```
uv run evalid compare --baseline examples/jsonl/baseline.jsonl --candidate examples/jsonl/candidate.jsonl --output reports/jsonl-compare.md
uv run evalid means --baseline examples/jsonl/baseline.jsonl --candidate examples/jsonl/candidate.jsonl --metric score --output reports/jsonl-means.md
uv run evalid classification compare --baseline examples/jsonl/baseline.jsonl --candidate examples/jsonl/candidate.jsonl --task multiclass --classes billing,technical,account,shipping --output reports/jsonl-classification.md
```

- **compare:** 45 of 60 pass before, 59 of 60 after; +23.3 points [+12.1, +35.5]. **Improved.**
- **classification compare:** accuracy 75.0% to 98.3%, the same difference; exact McNemar p 0.0001.

A baseline in one format and a candidate in another also work, as long as the case IDs match.
