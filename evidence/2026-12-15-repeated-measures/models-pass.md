# Pass rate across 4 levels of model, on the same cases

**Data:** opus-5-5 vs opus-5-6 vs vendor-x vs llama-local. **Design:** one within-case factor (model); every level ran on the same cases, so each case is a block. **Analysed:** 118 complete cases. **Left out:** error rows: 2; cases missing a condition: 2. **Cases missing each level:** llama-local: 2.

## In plain language

**Inconclusive: a difference between opus-5-6 and opus-5-5 on pass rate was not detected (95% interval -2.8 points to 14.7 points).**

- **What it means:** The data are compatible with opus-5-6 being up to 2.8 points worse or up to 14.7 points better.
- **What it does not mean:** This is not evidence of no effect: the interval still includes changes that may matter. Declare a margin before the run to test whether it is not worse, or add cases to narrow the interval. It describes these cases; it does not show the result holds for cases unlike these.

**Inconclusive: a difference between vendor-x and opus-5-5 on pass rate was not detected (95% interval -11.6 points to 6.5 points).**

- **What it means:** The data are compatible with vendor-x being up to 11.6 points worse or up to 6.5 points better.
- **What it does not mean:** This is not evidence of no effect: the interval still includes changes that may matter. Declare a margin before the run to test whether it is not worse, or add cases to narrow the interval. It describes these cases; it does not show the result holds for cases unlike these.

**Evidence of degradation: llama-local is worse than opus-5-5 on pass rate, by 27.1 points (95% interval -36.0 points to -17.4 points).**

- **What it means:** The data are hard to explain without a real loss; its size is plausibly between 17.4 points and 36.0 points.
- **What it does not mean:** It does not say why, or whether the loss matters for every use. It describes these cases; it does not show the result holds for cases unlike these.

*About this method:* Cochran's Q tests whether pass rates differ across levels that all ran on the same cases, using only the cases whose outcome changes; each pair is then compared by an exact McNemar test, adjusted for the number of pairs. It assumes the cases are independent of each other. The tests, formulas and full output follow.

## Result

Cochran's Q = 50.629 on 3 df, p = 5.87e-11: the pass rates are not all equal.

| Measure | Value |
|---|---|
| Cochran's Q | 50.6286 on 3 df, p = 5.87e-11 |
| Effect size, η²_Q = Q / (n(k − 1)) | 0.143 |

## Levels

| Level | Pass rate (95% Wilson interval) |
|---|---|
| opus-5-5 | 73.7% [65.1%, 80.8%] |
| opus-5-6 | 79.7% [71.5%, 85.9%] |
| vendor-x | 71.2% [62.4%, 78.6%] |
| llama-local | 46.6% [37.9%, 55.6%] |

## Pairwise comparisons

Each row is the second level minus the first, as a pass-rate difference with a 95% interval. Holm-adjusted p-values control the chance of any false difference across the 3 comparisons; a difference is detected when the adjusted p-value is below 0.05.

| First | Second | Difference (95% interval) | p | Holm-adjusted p | Result |
|---|---|---|---:|---:|---|
| opus-5-5 | opus-5-6 | +5.9% [-2.8%, +14.7%] | 0.248 | 0.496 | no difference detected |
| opus-5-5 | vendor-x | -2.5% [-11.6%, +6.5%] | 0.711 | 0.711 | no difference detected |
| opus-5-5 | llama-local | -27.1% [-36.0%, -17.4%] | 1.86e-07 | 5.57e-07 | difference detected |

## Method and limits

- Pairwise method: exact McNemar; Newcombe interval.
- Pairwise comparisons cover each level against opus-5-5; their p-values are Holm-adjusted across that family. The intervals are not adjusted.
- Cases missing a level are left out (complete-case analysis). If a level fails more often on hard cases, the remaining cases favour it.
- "No difference detected" is not evidence that the levels are the same; the intervals show how large a difference the data still allow.
- The intervals describe sampling of these cases; they do not establish representativeness, validity or fairness.
