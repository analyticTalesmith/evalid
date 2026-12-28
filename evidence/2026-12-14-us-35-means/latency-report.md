# Mean latency (ms): candidate compared with baseline

**Data:** baseline vs candidate. **Design:** paired, as declared. **Difference:** candidate − baseline. **Analysed:** 56 pairs. **Left out:** cached responses: 3; error rows: 1; values left without a pair: 4.

## Result

A difference in mean latency (ms) was detected (paired t-test, p 0.0413 < 0.05): candidate − baseline = 248.9, 95% interval [10.19, 487.6]. Hedges' g is 0.28.

- **Warning:** Group 'baseline' is skewed (skewness +1.80): its mean is pulled by the long tail, as latency and cost often are, so a difference in means may come from a few extreme cases; compare the medians in the table. The test itself relies on the differences. A median or rank-based comparison is ticketed.
- **Warning:** Group 'candidate' is skewed (skewness +1.54): its mean is pulled by the long tail, as latency and cost often are, so a difference in means may come from a few extreme cases; compare the medians in the table. The test itself relies on the differences. A median or rank-based comparison is ticketed.

| Measure | Value |
|---|---|
| Test | paired t-test |
| Mean difference (candidate − baseline) | 248.9, 95% interval [10.19, 487.6] |
| Standard error | 119.1 |
| t | 2.0896 on 55 df |
| p-value (two-sided) | 0.0413 |
| Hedges' g (SD of the differences 891.3) | 0.275, 95% interval [0.011, 0.538] |
| Cohen's d (uncorrected) | 0.279 |

Hedges' g is the mean difference in units of the SD of the differences, corrected for small-sample bias; its interval inverts the noncentral t distribution.

## Groups

| Group | Pairs | Mean (95% interval) | SD | Median |
|---|---:|---|---:|---:|
| baseline | 56 | 1725 [1434, 2017] | 1090 | 1624 |
| candidate | 56 | 1974 [1654, 2295] | 1197 | 1698 |

## Notes

- Paired design, as declared: each unit was measured in both groups, and the test uses each unit's difference (candidate − baseline). Pairs are treated as independent of each other. The t-test assumes the differences are roughly normal, or numerous enough for their mean to be.
- The data declare no clusters, so units that share a source (one user, conversation or document) cannot be detected here.
- A test that does not detect a difference does not show that the groups match: the interval shows how large a difference the data still allow.

## Method

Paired t-test on the differences (df = pairs − 1), or Welch's t-test with Welch–Satterthwaite df for independent groups; Hedges' g with the exact small-sample correction and a noncentral-t interval (Steiger & Fouladi 1997), as the R package effectsize's cohens_d and hedges_g compute it (for paired data, the d_z form). See DR-0029.
