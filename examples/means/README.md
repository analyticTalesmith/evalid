# Example: comparing means between two groups

Synthetic data for `evalid means` (US-35, [DR-0029](../../docs/decisions/DR-0029-two-group-mean-comparison.md)). Regenerate with `uv run python examples/means/generate.py` (seed 20261228).

## Two runs of the same cases (paired)

`baseline.json` and `candidate.json` are minimal Promptfoo exports of a support assistant before and after a prompt change, on the same 60 cases. One candidate row errored; three candidate rows came from Promptfoo's cache.

```
uv run evalid means --baseline examples/means/baseline.json --candidate examples/means/candidate.json --metric score
uv run evalid means --baseline examples/means/baseline.json --candidate examples/means/candidate.json --metric latency
```

**Score (rubric, 0 to 1):** 59 pairs; the errored case is left out of both runs.
- The candidate scores higher: candidate − baseline = 0.044, 95% interval [0.015, 0.073], paired t-test p 0.004.
- Hedges' g (the mean difference over the SD of the differences, corrected) is 0.39 [0.12, 0.65].

**Latency (ms):** 56 pairs; the three cached responses are left out too, because their latency is not a real call's.
- The mean rises by 249 ms, 95% interval [10, 488], p 0.041.
- **Both groups are skewed** (skewness +1.80 and +1.54), and the report warns that the means are pulled by the long tail. The medians rise by only 74 ms (1,624 to 1,698): most of the mean difference comes from a few slow cases. A median or rank-based comparison is ticketed.

**Cost:** `--metric cost` gives +0.000115 per case [0.000099, 0.000131], Hedges' g 1.89.

## Two separate sets of conversations (independent)

`ratings.csv` holds human 1–5 helpfulness ratings: 40 conversations from new users and 45 from returning users, each conversation rated once.

```
uv run evalid means --data examples/means/ratings.csv --group new-users --group returning-users --design independent --metric "helpfulness rating"
```

- **No difference was detected:** returning − new = 0.09, 95% interval [−0.37, 0.55], Welch's t-test p 0.70 on 83.0 df. The report says this does not mean the segments match: the difference could be as large as 0.55 rating points.
- Hedges' g is 0.08 [−0.34, 0.50].
- **The report warns** that the values look like a 5-level rating scale, so a mean difference treats every step as equal.
