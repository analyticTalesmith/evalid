# Rubric score across 4 levels of model, on the same cases

**Data:** quality. **Design:** one within-case factor (model); every level ran on the same cases, so each case is a block. **Analysed:** 120 complete cases.

## In plain language

**Not worse by more than the margin: opus-5-6 is at most 0.01073 worse than opus-5-5 on mean rubric score, inside the predeclared margin of 0.02 (95% interval -0.01073 to 0.02893).**

- **What it means:** A loss larger than the margin you said would matter is ruled out at this confidence level.
- **What it does not mean:** It does not show opus-5-6 is better, and it relies on the margin having been declared before looking at the results. It describes these cases; it does not show the result holds for cases unlike these.

**Evidence of degradation: vendor-x is worse than opus-5-5 on mean rubric score, by 0.02302 (95% interval -0.04216 to -0.003877).**

- **What it means:** The data are hard to explain without a real loss; its size is plausibly between 0.003877 and 0.04216.
- **What it does not mean:** It does not say why, or whether the loss matters for every use. It describes these cases; it does not show the result holds for cases unlike these.

**Evidence of degradation: llama-local is worse than opus-5-5 on mean rubric score, by 0.1118 (95% interval -0.1325 to -0.09122).**

- **What it means:** The data are hard to explain without a real loss; its size is plausibly between 0.09122 and 0.1325.
- **What it does not mean:** It does not say why, or whether the loss matters for every use. It describes these cases; it does not show the result holds for cases unlike these.

*About this method:* Repeated-measures ANOVA tests whether the means differ across levels that all ran on the same cases, removing the differences between cases; each pair is then compared by a paired t-test, adjusted for the number of pairs. It assumes the cases are independent and the differences roughly normal; Friedman's rank test is shown for when they are not. 'Not worse' readings use each pair's unadjusted interval, so with several pairs the chance that at least one of them is wrong is higher than the stated level. The tests, formulas and full output follow.

## Result

Repeated-measures ANOVA, Greenhouse-Geisser corrected: F = 58.335, p = 3.92e-30: the means are not all equal.

| Measure | Value |
|---|---|
| F | 58.3348 on 3 and 357 df |
| p, Greenhouse-Geisser (ε = 0.979) | 3.92e-30 |
| p, Huynh-Feldt (ε = 1.000) | 1.04e-30 |
| p, uncorrected (assumes sphericity) | 1.04e-30 |
| Generalized η² | 0.102 |
| Partial η² | 0.329 |
| Friedman χ² (rank-based) | 98.4630 on 3 df, p = 3.33e-21 |
| Kendall's W | 0.274 |

## Levels

| Level | Mean (95% t interval) | Median |
|---|---|---:|
| opus-5-5 | 0.7035 [0.6786, 0.7283] | 0.7065 |
| opus-5-6 | 0.7126 [0.6874, 0.7377] | 0.696 |
| vendor-x | 0.6804 [0.6546, 0.7063] | 0.6615 |
| llama-local | 0.5916 [0.5644, 0.6188] | 0.587 |

## Pairwise comparisons

Each row is the second level minus the first, as a mean difference with a 95% interval. Holm-adjusted p-values control the chance of any false difference across the 3 comparisons; a difference is detected when the adjusted p-value is below 0.05.

| First | Second | Difference (95% interval) | p | Holm-adjusted p | Result |
|---|---|---|---:|---:|---|
| opus-5-5 | opus-5-6 | +0.0091 [-0.01073, +0.02893] | 0.365 | 0.365 | no difference detected |
| opus-5-5 | vendor-x | -0.02302 [-0.04216, -0.003877] | 0.0188 | 0.0377 | difference detected |
| opus-5-5 | llama-local | -0.1118 [-0.1325, -0.09122] | 3.22e-19 | 9.65e-19 | difference detected |

## Method and limits

- Pairwise method: paired t-test.
- Pairwise comparisons cover each level against opus-5-5; their p-values are Holm-adjusted across that family. The intervals are not adjusted.
- The F test assumes sphericity; the Greenhouse-Geisser p-value corrects for its violation and is the one to read. Friedman's test assumes neither normality nor sphericity, and uses only each case's ranking of the conditions.
- Cases missing a level are left out (complete-case analysis). If a level fails more often on hard cases, the remaining cases favour it.
- "No difference detected" is not evidence that the levels are the same; the intervals show how large a difference the data still allow.
- The intervals describe sampling of these cases; they do not establish representativeness, validity or fairness.
