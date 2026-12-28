# Judge bias probe: central-tendency

**Ratings:** scores
**Judge:** judge-x
**Reference:** human

## What was probed

Judge and reference scored the same 120 cases. A judge that keeps to the middle of the scale has a smaller spread of scores than the reference; one that is lenient or harsh has a shifted mean.

| Rater | Mean | SD |
|---|---:|---:|
| judge-x (judge) | 3.408 | 0.692 |
| human (reference) | 3.125 | 1.042 |

## Spread

- **SD ratio (judge / reference):** 0.664 [0.571, 0.772] (95%, Pitman-Morgan test for paired variances, p = 2.197e-07).
- Compression was detected: the judge's scores are less spread out.

| Share of ratings at | judge-x | human |
|---|---:|---:|
| Scale minimum (1) | 0.0% | 5.8% |
| Scale maximum (5) | 5.0% | 10.0% |

## Level

| Quantity | Estimate | 95% interval | p | Method |
|---|---:|---|---:|---|
| Mean shift (judge − reference) | +0.283 | [+0.126, +0.441] | 0.0005309 | paired t |

- A mean shift was detected: the data are consistent with +0.126 to +0.441 score points.
- Scores are treated as interval numbers; the intervals assume roughly normal scores.

## Interpretation limits

- No bias cutoff is applied: how much bias is acceptable depends on what the judge decides. Compare the interval with your own tolerance.
- Each case was judged once, so the result includes the judge's run-to-run noise.
- Intervals assume independent items; probes are separate analyses and are not adjusted for each other.
