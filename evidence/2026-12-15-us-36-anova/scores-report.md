# Mean quality score across 4 groups

**Data:** scores. **Design:** independent groups. **Groups:** baseline, friendly, structured, terse. **Analysed:** 200 units. **Left out:** rows in other groups: 12.

## Result

The group means of quality score are not all equal (Welch's ANOVA, F 8.242, p 5.67e-05 < 0.05). η² is 0.19, 90% interval [0.08, 0.29].

This test does not say which groups differ. A follow-up comparison is planned only if its pairs were chosen before seeing these results: compare each with `eval-platform means` and adjust the p-values for the number of planned pairs (Holm). A pair picked because the table makes it look different is post hoc: adjust for all 6 pairs, or wait for Games–Howell comparisons (ticketed).

| Measure | Value |
|---|---|
| Test | Welch's ANOVA |
| F | 8.2423 on 3 and 104.2 df |
| p-value | 5.67e-05 |
| η² (from Welch's F) | 0.192, 90% interval [0.077, 0.290] |
| Sums of squares | between 0.4267, within 2.602 |

## Groups

| Group | Units | Mean (95% interval) | SD | Median |
|---|---:|---|---:|---:|
| baseline | 50 | 0.7319 [0.6989, 0.7649] | 0.1162 | 0.7305 |
| friendly | 50 | 0.7641 [0.7311, 0.7971] | 0.116 | 0.775 |
| structured | 50 | 0.7561 [0.7366, 0.7756] | 0.06862 | 0.7555 |
| terse | 50 | 0.6476 [0.606, 0.6892] | 0.1464 | 0.634 |

Each group's interval uses its own SD; the intervals are not a test of which groups differ.

## Notes

- Independent groups: each unit was measured once, in one group, and units are treated as independent. Welch's ANOVA does not assume equal variances; it assumes each group's values are roughly normal, or numerous enough for their mean to be.
- The data declare no clusters, so units that share a source (one user, conversation or document) cannot be detected here.
- η² estimates the share of the metric's variance that lies between the groups. It is computed from Welch's F and df (F·df₁ / (F·df₁ + df₂)), so it rests on the test's own model, and its interval, at 1 − 2α, excludes 0 exactly when the test detects a difference at α. It overstates the population value in small samples.
- A test that does not detect a difference does not show that the groups match: the η² interval shows how large a difference the data still allow.

## Method

Welch's (1951) one-way ANOVA, as R's oneway.test and statsmodels' anova_oneway with unequal variances compute it. η² = F·df₁ / (F·df₁ + df₂) from Welch's F and df, with an interval from the noncentral F distribution (Steiger 2004), converted as the R package effectsize's F_to_eta2 does; the interval is two-sided at 1 − 2α, which matches effectsize's one-sided interval at 1 − α. See DR-0030.
