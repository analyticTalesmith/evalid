# Mean score: candidate compared with baseline

**Data:** baseline vs candidate. **Design:** paired, as declared. **Difference:** candidate − baseline. **Analysed:** 59 pairs. **Left out:** error rows: 1; values left without a pair: 1.

## Result

A difference in mean score was detected (paired t-test, p 0.00398 < 0.05): candidate − baseline = 0.04385, 95% interval [0.01458, 0.07311]. Hedges' g is 0.39.

| Measure | Value |
|---|---|
| Test | paired t-test |
| Mean difference (candidate − baseline) | 0.04385, 95% interval [0.01458, 0.07311] |
| Standard error | 0.01462 |
| t | 2.9993 on 58 df |
| p-value (two-sided) | 0.00398 |
| Hedges' g (SD of the differences 0.1123) | 0.385, 95% interval [0.122, 0.645] |
| Cohen's d (uncorrected) | 0.390 |

Hedges' g is the mean difference in units of the SD of the differences, corrected for small-sample bias; its interval inverts the noncentral t distribution.

## Groups

| Group | Pairs | Mean (95% interval) | SD | Median |
|---|---:|---|---:|---:|
| baseline | 59 | 0.6828 [0.6501, 0.7154] | 0.1253 | 0.697 |
| candidate | 59 | 0.7266 [0.6887, 0.7646] | 0.1457 | 0.701 |

## Notes

- Paired design, as declared: each unit was measured in both groups, and the test uses each unit's difference (candidate − baseline). Pairs are treated as independent of each other. The t-test assumes the differences are roughly normal, or numerous enough for their mean to be.
- The data declare no clusters, so units that share a source (one user, conversation or document) cannot be detected here.
- A test that does not detect a difference does not show that the groups match: the interval shows how large a difference the data still allow.

## Method

Paired t-test on the differences (df = pairs − 1), or Welch's t-test with Welch–Satterthwaite df for independent groups; Hedges' g with the exact small-sample correction and a noncentral-t interval (Steiger & Fouladi 1997), as the R package effectsize's cohens_d and hedges_g compute it (for paired data, the d_z form). See DR-0029.
