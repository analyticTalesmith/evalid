# Mean minutes to resolution across 3 groups

**Data:** pilot. **Design:** independent groups. **Groups:** round-robin, skills-based, load-aware. **Analysed:** 24 units.

## Result

No difference among the group means was detected at the 0.05 level (Welch's ANOVA, F 3.183, p 0.074). That does not mean the groups match: η² is 0.32, 90% interval [0.00, 0.56], so the share of variance between groups could be as large as 0.56.

This test does not say which groups differ. A follow-up comparison is planned only if its pairs were chosen before seeing these results: compare each with `eval-platform means` and adjust the p-values for the number of planned pairs (Holm). A pair picked because the table makes it look different is post hoc: adjust for all 3 pairs, or wait for Games–Howell comparisons (ticketed).

- **Warning:** Only 8 units in group 'round-robin': too few to check whether its values are roughly normal, which the test assumes.
- **Warning:** Only 8 units in group 'skills-based': too few to check whether its values are roughly normal, which the test assumes.
- **Warning:** Only 8 units in group 'load-aware': too few to check whether its values are roughly normal, which the test assumes.
- **Warning:** Group 'skills-based' is skewed (skewness +1.67): its mean is pulled by the long tail, as latency and cost often are, so compare the medians in the table too. A rank-based test (Kruskal-Wallis) is ticketed.

| Measure | Value |
|---|---|
| Test | Welch's ANOVA |
| F | 3.1827 on 2 and 13.38 df |
| p-value | 0.074 |
| η² (from Welch's F) | 0.322, 90% interval [0.000, 0.564] |
| Sums of squares | between 3392, within 1.026e+04 |

## Groups

| Group | Units | Mean (95% interval) | SD | Median |
|---|---:|---|---:|---:|
| round-robin | 8 | 39.59 [24.76, 54.41] | 17.73 | 41.15 |
| skills-based | 8 | 55.04 [30.03, 80.05] | 29.92 | 47.25 |
| load-aware | 8 | 25.94 [12.55, 39.33] | 16.02 | 22.2 |

Each group's interval uses its own SD; the intervals are not a test of which groups differ.

## Notes

- Independent groups: each unit was measured once, in one group, and units are treated as independent. Welch's ANOVA does not assume equal variances; it assumes each group's values are roughly normal, or numerous enough for their mean to be.
- The data declare no clusters, so units that share a source (one user, conversation or document) cannot be detected here.
- η² estimates the share of the metric's variance that lies between the groups. It is computed from Welch's F and df (F·df₁ / (F·df₁ + df₂)), so it rests on the test's own model, and its interval, at 1 − 2α, excludes 0 exactly when the test detects a difference at α. It overstates the population value in small samples.
- A test that does not detect a difference does not show that the groups match: the η² interval shows how large a difference the data still allow.

## Method

Welch's (1951) one-way ANOVA, as R's oneway.test and statsmodels' anova_oneway with unequal variances compute it. η² = F·df₁ / (F·df₁ + df₂) from Welch's F and df, with an interval from the noncentral F distribution (Steiger 2004), converted as the R package effectsize's F_to_eta2 does; the interval is two-sided at 1 − 2α, which matches effectsize's one-sided interval at 1 − α. See DR-0030.
