# Generalizability study

**Scores:** scores — design cases × raters × runs.
**Complete cases:** 50 (scored by every rater in every run); 0 incomplete cases left out; 0 blank scores not counted.
**Raters:** judge-a, judge-b.
**Runs:** 1, 2, 3.

## Summary

Averaging 2 raters × 3 runs as scored here:

- **Generalizability (Eρ²) 0.764 [0.609, 0.850]:** how well the averaged scores rank cases.
- **Dependability (Φ) 0.724 [0.496, 0.834]:** how well they place cases against a fixed threshold, such as a pass mark.
- **Standard error of measurement:** ±0.719 for ranking, ±0.8 against a threshold, in score units.

Φ is never above Eρ²: an absolute decision also suffers when raters or runs shift everyone's score. No cutoff is applied; what is good enough depends on the use.

## Where the variance comes from (G study)

| Source | Meaning | Variance | Share | 95% interval |
|---|---|---:|---:|---|
| Cases (real differences) | How much cases truly differ: the signal. | 1.678 | 46.3% | [1.055, 3.074] |
| Raters | Some raters score higher across the board. | 0.2366 | 6.5% | — |
| Runs | Some runs score higher across the board. | -0.007619 | 0.0% | — |
| Case × rater | Raters rank the cases differently. | 0.3101 | 8.6% | [0.1758, 0.6874] |
| Case × run | A case's score moves from run to run. | 0.801 | 22.1% | [0.5602, 1.239] |
| Rater × run | A rater's overall level shifts between runs. | 0.0234 | 0.6% | — |
| Case × rater × run, with residual | What no simpler source explains. | 0.5733 | 15.8% | [0.4414, 0.7749] |

Shares are of one score's total variance, counting negative estimates as 0. A dash means no interval: the estimate is not positive, or it rests on less than one effective degree of freedom and is too uncertain to bound.

## If you averaged more raters or runs (D study)

Each row projects the coefficients for scores averaged over that many raters and runs. The row marked * is the design scored here.

| Raters | Runs | Eρ² | 95% interval | Φ | 95% interval | SEM ranking | SEM threshold |
|---:|---:|---:|---|---:|---|---:|---:|
| 1 | 1 | 0.499 | [0.330, 0.626] | 0.463 | [0.272, 0.602] | 1.3 | 1.39 |
| 1 | 3 | 0.686 | [0.518, 0.792] | 0.624 | [0.377, 0.772] | 0.876 | 1.01 |
| 1 | 5 | 0.741 | [0.576, 0.843] | 0.670 | [0.403, 0.820] | 0.765 | 0.909 |
| 2 | 1 | 0.574 | [0.393, 0.701] | 0.550 | [0.356, 0.680] | 1.11 | 1.17 |
| 2 * | 3 * | 0.764 | [0.609, 0.850] | 0.724 | [0.496, 0.834] | 0.719 | 0.8 |
| 2 | 5 | 0.818 | [0.684, 0.890] | 0.773 | [0.549, 0.878] | 0.61 | 0.702 |
| 3 | 1 | 0.605 | [0.421, 0.734] | 0.587 | [0.394, 0.715] | 1.05 | 1.09 |
| 3 | 3 | 0.794 | [0.649, 0.874] | 0.765 | [0.561, 0.857] | 0.659 | 0.718 |
| 3 | 5 | 0.848 | [0.727, 0.910] | 0.814 | [0.615, 0.899] | 0.549 | 0.618 |

## Notes

- Some variance estimates are negative (Runs). They are shown as estimated and counted as 0 in shares and the D study; a negative estimate usually means the true component is near 0 and the sample is small.
- With one score per cell, the case × rater × run component also holds residual error; the two cannot be separated.
- Only 2 raters and 3 runs: components for a facet's overall level rest on few degrees of freedom, so their intervals are very wide, and so is the uncertainty in Φ, which depends on them.

## Method

Variance components are estimated from the random-effects ANOVA by expected mean squares on complete cases (Brennan 2001, ch. 3). Component intervals use Satterthwaite's approximation (Brennan 2001, sec. 6.1). D-study coefficients treat raters and runs as random samples and use the components, counting negatives as 0. Their intervals come from a parametric bootstrap (1,000 simulations, seed 20261221) that assumes normal effects. DR-0021 records the reference checks.
