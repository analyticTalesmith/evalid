# Judge bias probe: self-preference

**Ratings:** scores
**Judge:** judge-x
**Reference:** human

## What was probed

The judge scored outputs from its own source (`model-x`) and from other sources, and the reference scored the same cases. For each case the gap is the judge's score minus the reference score. Comparing gaps takes out the quality differences the reference sees, provided the judge tracks quality one-for-one (see the last point below).

| Outputs | Cases | Judge mean | Reference mean | Mean gap |
|---|---:|---:|---:|---:|
| Judge's own source | 40 | 3.500 | 3.025 | +0.475 |
| Other sources | 80 | 3.362 | 3.175 | +0.188 |

| Quantity | Estimate | 95% interval | p | Method |
|---|---:|---|---:|---|
| Self-preference (own gap − other gap) | +0.287 | [-0.054, +0.629] | 0.09778 | Welch t |

- Self-preference was not detected at this sample size; values from -0.054 to +0.629 score points are still consistent with the data.
- A positive value means the judge scores its own source more generously, relative to the reference, than it scores other sources.
- A judge that compresses the scale scores above-average outputs too low and below-average ones too high, relative to the reference. If the sources differ in quality (compare the reference means), that alone moves the gaps: a better own source hides self-preference or makes it look negative, a worse one makes it look positive. The central-tendency probe on the same scores shows whether the judge compresses, but not how much of this gap it explains.
- Sources are compared as independent groups; when they answered the same prompts, this ignores the pairing by prompt.

## Interpretation limits

- No bias cutoff is applied: how much bias is acceptable depends on what the judge decides. Compare the interval with your own tolerance.
- Each case was judged once, so the result includes the judge's run-to-run noise.
- Intervals assume independent items; probes are separate analyses and are not adjusted for each other.
