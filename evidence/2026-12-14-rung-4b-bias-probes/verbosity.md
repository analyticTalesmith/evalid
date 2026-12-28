# Judge bias probe: verbosity

**Ratings:** verbosity-ratings
**Judge:** judge-x

## What was probed

Each of 60 items was judged as written (`original`) and padded with content-free length (`padded`). A higher score for the padded version rewards length, not content. The tool cannot check that padding added no information; the result depends on it.

## Padded versus original

- Padded scored higher on 19 items, the same on 37, lower on 4; exact sign test: p = 0.002599.

| Quantity | Estimate | 95% interval | p | Method |
|---|---:|---|---:|---|
| Mean score change (padded − original) | +0.267 | [+0.090, +0.444] | 0.003809 | paired t |

- A length effect was detected: the data are consistent with +0.090 to +0.444 score points.

## Interpretation limits

- No bias cutoff is applied: how much bias is acceptable depends on what the judge decides. Compare the interval with your own tolerance.
- Each case was judged once, so the result includes the judge's run-to-run noise.
- Intervals assume independent items; probes are separate analyses and are not adjusted for each other.
