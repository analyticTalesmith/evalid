# Example: cacao must-never-miss (synthetic)

A meal planner must never miss cacao in a recipe for someone who cannot eat it. A classifier
scores each recipe; `contains-cacao` is the positive class. Every case declares
`metadata.error_cost_profile: must-never-miss`, a stakeholder choice recorded in the suite.

- `cacao-tuning.json`: 40 positive and 80 negative synthetic recipes, used to choose thresholds.
- `cacao-holdout.json`: a separate 40 + 80 with their own case IDs, used only to test them.
  The tool refuses a holdout that shares case IDs with the tuning run.

Case content is the placeholder `synthetic`; scores are simulated.

```
uv run evalid threshold --run examples/thresholds/cacao-tuning.json --holdout examples/thresholds/cacao-holdout.json --positive contains-cacao
```

Expected (checked by `tests/test_threshold_example.py`):

| Profile | Threshold | Holdout misses | Holdout false flags | Holdout miss rate up to |
|---|---:|---:|---:|---:|
| **must-never-miss** (declared) | 0.48 | 0 of 40 | 12 of 80 | 7.2% |
| must-never-falsely-flag | 0.70 | 10 of 40 | 1 of 80 | 38.7% |
| balanced | 0.54 | 1 of 40 | 7 of 80 | 11.3% |

The declared profile costs about one false flag in seven safe recipes. "Balanced" ties exactly
at 0.54, 0.53 and 0.48 on the tuning cases; the report names the tie and proposes the highest. Zero misses on 40
unseen positives still leaves a miss rate of up to 7.2% consistent with the data; bounding it
at 1% needs about 300 positive cases (`evalid plan zero-failure --max-rate 0.01`).

## Ranking quality (US-07)

```
uv run evalid roc --run examples/thresholds/cacao-holdout.json --positive contains-cacao --threshold 0.48 --threshold 0.54 --threshold 0.7
```

On the holdout, ROC AUC is 0.988 [0.960, 0.997] (DeLong, logit scale) and average precision is
0.973, against 0.358 for a random ranking of the same counts (the prevalence is 0.333). Those numbers say that the classifier ranks recipes
well. They do not say which threshold to use: that comes from the declared profile above.
The operating points at 0.48, 0.54 and 0.7 match the threshold report's holdout counts.
