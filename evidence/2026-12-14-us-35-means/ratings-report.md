# Mean helpfulness rating: returning-users compared with new-users

**Data:** ratings. **Design:** independent, as declared. **Difference:** returning-users − new-users. **Analysed:** 85 units.

## Result

No difference in mean helpfulness rating was detected at the 0.05 level (Welch's t-test, p 0.701). That does not mean the groups match: the 95% interval for returning-users − new-users is [-0.3702, 0.548], so the difference could be as large as 0.548.

- **Warning:** The values are whole numbers on what looks like a rating scale of 5 levels: a mean difference treats every step as equal. A rank-based test is ticketed.

| Measure | Value |
|---|---|
| Test | Welch's t-test |
| Mean difference (returning-users − new-users) | 0.08889, 95% interval [-0.3702, 0.548] |
| Standard error | 0.2308 |
| t | 0.3851 on 82.99 df |
| p-value (two-sided) | 0.701 |
| Hedges' g (pooled SD 1.069) | 0.082, 95% interval [-0.340, 0.504] |
| Cohen's d (uncorrected) | 0.083 |

Hedges' g is the mean difference in units of the pooled SD, corrected for small-sample bias; its interval inverts the noncentral t distribution.

## Groups

| Group | Units | Mean (95% interval) | SD | Median |
|---|---:|---|---:|---:|
| new-users | 40 | 3.4 [3.078, 3.722] | 1.008 | 3 |
| returning-users | 45 | 3.489 [3.152, 3.826] | 1.121 | 4 |

## Notes

- Independent groups, as declared: each unit was measured once, in one group, and units are treated as independent. Welch's test does not assume equal variances; it assumes each group's values are roughly normal, or numerous enough for their mean to be.
- The data declare no clusters, so units that share a source (one user, conversation or document) cannot be detected here.
- A test that does not detect a difference does not show that the groups match: the interval shows how large a difference the data still allow.

## Method

Paired t-test on the differences (df = pairs − 1), or Welch's t-test with Welch–Satterthwaite df for independent groups; Hedges' g with the exact small-sample correction and a noncentral-t interval (Steiger & Fouladi 1997), as the R package effectsize's cohens_d and hedges_g compute it (for paired data, the d_z form). See DR-0029.
