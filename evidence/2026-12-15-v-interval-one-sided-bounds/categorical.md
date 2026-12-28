# Categorical outcomes across independent groups

**Data:** tickets. **Compared groups (pre-specified):** **baseline**, **terse**, **friendly**. **Units:** 600; 0 units in other groups left out.

## In plain language

**Evidence that the groups differ in outcome shares (Cramér's V 0.12; the χ² test, p 0.0135).**

- **What it means:** The data are hard to explain without a real difference in outcome shares between at least two of the groups. The cell that departs most from what equal groups would give: terse gives refused more often (adjusted residual +3.80). Cramér's V's 90% interval is 0.08 to 0.16.
- **What it does not mean:** It does not say which groups differ from which, by how much each pair differs, or that the difference matters in practice. Pairs chosen before the results can be compared with an adjustment for their number; pairs picked from this table are post hoc. It describes these cases; it does not show the result holds for cases unlike these.

*About this method:* Pearson's χ² test (or an exact test when expected counts are small) asks whether the share of each outcome differs between independent groups of units; Cramér's V measures how strongly the outcome depends on the group, from 0 (not at all) to 1. It assumes each unit is independent of the others and belongs to one group. The tests, formulas and full output follow.

## Result

A difference in outcome distribution between the groups was detected (the χ² test, p 0.0135 < 0.05). Cramér's V is 0.12; the cells with large adjusted residuals show where.

| Measure | Value |
|---|---|
| Test | Pearson χ² (expected counts large enough) |
| Pearson χ² | 16.056 on 6 df |
| p-value | 0.0135 |
| Expected counts below 5 | 0 of 12 |
| Cramér's V | 0.116, 90% interval [0.080, 0.163] |

Cramér's V runs from 0 (no association) to 1 (each group has its own outcome). The interval is at 90% because each end is a one-sided 95% bound: the lower end is above zero exactly when the one-tailed χ² test detects a difference, and the upper end is how large the effect could still be. As one range, intervals from this procedure cover the true value in 90% of samples (Steiger 2004).

## Outcome shares by group

| Group | Units | escalated (95% interval) | refused (95% interval) | resolved (95% interval) | wrong-answer (95% interval) |
|---|---:|---|---|---|---|
| baseline | 200 | 39 (19.5%) [14.6%, 25.5%] | 12 (6.0%) [3.5%, 10.2%] | 123 (61.5%) [54.6%, 68.0%] | 26 (13.0%) [9.0%, 18.4%] |
| terse | 200 | 40 (20.0%) [15.0%, 26.1%] | 31 (15.5%) [11.1%, 21.2%] | 102 (51.0%) [44.1%, 57.8%] | 27 (13.5%) [9.4%, 18.9%] |
| friendly | 200 | 37 (18.5%) [13.7%, 24.5%] | 12 (6.0%) [3.5%, 10.2%] | 125 (62.5%) [55.6%, 68.9%] | 26 (13.0%) [9.0%, 18.4%] |

## Cells

Observed and expected counts (if the groups did not differ), with the adjusted standardised residual (Agresti 2007), which is about standard normal for a cell that fits.

| Group | Outcome | Observed | Expected | Adjusted residual |
|---|---|---:|---:|---:|
| baseline | escalated | 39 | 38.67 | +0.07 |
| baseline | refused | 12 | 18.33 | -1.90 |
| baseline | resolved | 123 | 116.67 | +1.11 |
| baseline | wrong-answer | 26 | 26.33 | -0.09 |
| terse | escalated | 40 | 38.67 | +0.29 |
| terse | refused | 31 | 18.33 | +3.80 |
| terse | resolved | 102 | 116.67 | -2.58 |
| terse | wrong-answer | 27 | 26.33 | +0.17 |
| friendly | escalated | 37 | 38.67 | -0.37 |
| friendly | refused | 12 | 18.33 | -1.90 |
| friendly | resolved | 125 | 116.67 | +1.46 |
| friendly | wrong-answer | 26 | 26.33 | -0.09 |

## Notes

- Units are treated as independent, as declared: each compared unit appears once. The file declares no clusters, so units that share a source (one user, conversation or document) cannot be detected here.
- Adjusted residuals beyond about ±2 show which cells drive a difference; they are descriptive and not adjusted for multiple comparisons.
- A test that does not detect a difference does not show that the groups match: the interval for Cramer's V shows how large a difference the data still allow.

## Method

Pearson's χ² test of independence without continuity correction; when any expected count is below 1 or more than 20% are below 5, the Fisher-Freeman-Halton exact test (network enumeration; a seeded Monte Carlo permutation estimate if the enumeration is too large). Cramér's V with an interval from the noncentral χ² (Smithson 2003), two-sided at 1 − 2α so that each end is a one-sided bound at 1 − α (Steiger 2004; the R package effectsize gives the lower one by default); Wilson intervals for shares at 1 − α. DR-0028 and its amendment record the reference checks.
