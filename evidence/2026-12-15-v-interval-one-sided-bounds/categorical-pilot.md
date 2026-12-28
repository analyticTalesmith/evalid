# Categorical outcomes across independent groups

**Data:** pilot. **Compared groups (pre-specified):** **baseline**, **terse**. **Units:** 16; 0 units in other groups left out.

## In plain language

**Inconclusive: a difference in outcome shares between the groups was not detected (Cramér's V 0.00; the exact test, p 1).**

- **What it means:** The data are too few to say how large a difference they still allow.
- **What it does not mean:** This is not evidence of no difference between the groups: the data still allow differences that may matter. Add units to narrow the interval. It describes these cases; it does not show the result holds for cases unlike these.

*About this method:* Pearson's χ² test (or an exact test when expected counts are small) asks whether the share of each outcome differs between independent groups of units; Cramér's V measures how strongly the outcome depends on the group, from 0 (not at all) to 1. It assumes each unit is independent of the others and belongs to one group. The tests, formulas and full output follow.

## Result

No difference in outcome distribution was detected at the 0.05 level (the exact test, p 1). That does not mean the groups match: the data are too few to say how large a difference they still allow (see the interval for Cramér's V).

| Measure | Value |
|---|---|
| Test | Fisher-Freeman-Halton exact (χ² approximation unreliable with these expected counts) |
| Pearson χ² | 0.000 on 2 df |
| p-value | 1 |
| Expected counts below 5 | 6 of 6 |
| Cramér's V | 0.000, 90% interval [0.000, 0.354] |

Cramér's V runs from 0 (no association) to 1 (each group has its own outcome). The interval is at 90% so that its lower end is a one-sided 95% bound, above zero exactly when the one-tailed χ² test (not the exact test, which gives this report's verdict) detects a difference (Steiger 2004). This time the upper end, 0.35, is not a confidence bound but this method's floor, √(df / (n (k − 1))): the χ² statistic is smaller than chance alone usually gives, so the interval cannot be inverted at that end. The interval for V relies on the χ² approximation, which these sparse expected counts make rough.

## Outcome shares by group

| Group | Units | refused (95% interval) | resolved (95% interval) | wrong-answer (95% interval) |
|---|---:|---|---|---|
| baseline | 8 | 1 (12.5%) [2.2%, 47.1%] | 3 (37.5%) [13.7%, 69.4%] | 4 (50.0%) [21.5%, 78.5%] |
| terse | 8 | 1 (12.5%) [2.2%, 47.1%] | 3 (37.5%) [13.7%, 69.4%] | 4 (50.0%) [21.5%, 78.5%] |

## Cells

Observed and expected counts (if the groups did not differ), with the adjusted standardised residual (Agresti 2007), which is about standard normal for a cell that fits.

| Group | Outcome | Observed | Expected | Adjusted residual |
|---|---|---:|---:|---:|
| baseline | refused | 1 | 1.00 | +0.00 |
| baseline | resolved | 3 | 3.00 | +0.00 |
| baseline | wrong-answer | 4 | 4.00 | +0.00 |
| terse | refused | 1 | 1.00 | +0.00 |
| terse | resolved | 3 | 3.00 | +0.00 |
| terse | wrong-answer | 4 | 4.00 | +0.00 |

## Notes

- Units are treated as independent, as declared: each compared unit appears once. The file declares no clusters, so units that share a source (one user, conversation or document) cannot be detected here.
- Adjusted residuals beyond about ±2 show which cells drive a difference; they are descriptive and not adjusted for multiple comparisons.
- A test that does not detect a difference does not show that the groups match: the interval for Cramer's V shows how large a difference the data still allow.

## Method

Pearson's χ² test of independence without continuity correction; when any expected count is below 1 or more than 20% are below 5, the Fisher-Freeman-Halton exact test (network enumeration; a seeded Monte Carlo permutation estimate if the enumeration is too large). Cramér's V with an interval from the noncentral χ² (Smithson 2003), two-sided at 1 − 2α so that each end is a one-sided bound at 1 − α (Steiger 2004; the R package effectsize gives the lower one by default); Wilson intervals for shares at 1 − α. DR-0028 and its amendment record the reference checks.
