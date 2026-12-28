# Item analysis

**Scores:** item-scores — 7 items summed into one score.
**Complete subjects:** 80 (a score on every item); 0 incomplete subjects left out; 0 blank scores not counted.

## Summary

**Cronbach's α = 0.767**, 95% interval [0.679, 0.837]: how consistently the items rank subjects, as a share of the summed score's variance. No cutoff is applied; what is good enough depends on the use.

Items to look at:

- **length:** correlates below 0.2 with the other items (a common screening level); α is higher without it.
- **safe:** correlates below 0.2 with the other items (a common screening level); α is higher without it; almost every subject scores 1, so it separates subjects little.

## Items

| Item | Mean | SD | Correlation with the rest | 95% interval | α if deleted | Flags |
|---|---:|---:|---:|---|---:|---|
| accuracy | 3.062 | 1.162 | 0.712 | [0.584, 0.806] | 0.680 | — |
| completeness | 3.038 | 1.107 | 0.650 | [0.502, 0.761] | 0.698 | — |
| actionable | 3.087 | 1.138 | 0.671 | [0.529, 0.776] | 0.692 | — |
| clarity | 3.013 | 1.049 | 0.499 | [0.314, 0.648] | 0.735 | — |
| tone | 2.975 | 0.900 | 0.633 | [0.480, 0.749] | 0.708 | — |
| length | 2.913 | 0.750 | 0.052 | [-0.170, 0.268] | 0.806 | weak, raises alpha |
| safe | 0.950 | 0.219 | 0.045 | [-0.177, 0.262] | 0.789 | weak, raises alpha, near ceiling |

The correlation with the rest is each item's Pearson correlation with the sum of the other items (the corrected item-total correlation).

## Notes

- α is a lower bound on the reliability of the summed score when every item measures the same thing equally well and their errors are uncorrelated. Correlated errors, such as one judge scoring every item of an output in one pass, can make α overstate reliability, and a high α does not show that the items measure one thing.
- Flags are screening aids, not tests. Dropping items because α rises when they are deleted capitalises on chance in this sample and can narrow what the score covers; decide on content first.

## Method

Complete subjects only. Cronbach's α with Feldt, Woodruff and Salih's (1987) F-based interval; corrected item-total correlations with Fisher z intervals; α recomputed without each item. DR-0022 records the reference checks.
