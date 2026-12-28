# Probability calibration and scoring

**Run:** judge-probabilities. **Positive class:** correct. **Scale:** probability.
**Cases used:** 400 (252 positive). **Left out:** 2 provider errors, 2 outputs that are not numbers, 1 outside the probability scale. Nothing is converted to a label or clipped.

## Scoring rules

Lower is better for both. Intervals are 95%, over 400 cases.

| Score | Value | 95% interval |
|---|---:|---|
| Brier score | 0.2212 | [0.1975, 0.2448] |
| Log loss | 0.6562 | [0.5899, 0.7225] |

Brier skill score against always predicting the observed rate (0.630): +0.051 (above 0 is better than that constant forecast).

## Calibration

Do stated probabilities match how often the positive class actually occurs?

Mean predicted probability 0.549 against an observed rate of 0.630 (252 of 400).

| Measure (logistic fit over 400 cases) | Estimate | 95% interval | Ideal |
|---|---:|---|---:|
| Calibration slope | 0.507 | [0.350, 0.663] | 1 |
| Calibration intercept | 0.463 | [0.247, 0.679] | 0 |
| Calibration-in-the-large (slope fixed at 1) | 0.481 | [0.239, 0.722] | 0 |

Slope: the probabilities are too extreme (overconfident). A positive calibration-in-the-large means the positive class occurs more often than predicted overall; negative, less often.

Spiegelhalter's test over 400 cases: z +5.21, p 1.91e-07. Evidence of miscalibration at the 0.05 level (z > 0: the Brier score is larger than calibrated probabilities would give).

### By predicted probability (10 equal-width bins)

| Predicted | Cases | Mean predicted | Observed rate | 95% interval | Outside |
|---|---:|---:|---:|---|---|
| 0.00–0.10 | 22 | 0.058 | 0.409 | [0.233, 0.613] | yes |
| 0.10–0.20 | 40 | 0.159 | 0.375 | [0.242, 0.530] | yes |
| 0.20–0.30 | 34 | 0.261 | 0.235 | [0.124, 0.400] | no |
| 0.30–0.40 | 32 | 0.355 | 0.688 | [0.514, 0.820] | yes |
| 0.40–0.50 | 45 | 0.452 | 0.600 | [0.455, 0.730] | yes |
| 0.50–0.60 | 40 | 0.558 | 0.600 | [0.446, 0.737] | no |
| 0.60–0.70 | 49 | 0.655 | 0.673 | [0.534, 0.788] | no |
| 0.70–0.80 | 48 | 0.753 | 0.854 | [0.728, 0.928] | no |
| 0.80–0.90 | 48 | 0.852 | 0.792 | [0.657, 0.883] | no |
| 0.90–1.00 | 42 | 0.946 | 0.833 | [0.694, 0.917] | yes |

Murphy decomposition of the Brier score over these bins: reliability 0.0260 (miscalibration, lower is better) − resolution 0.0366 (how much predictions sort outcomes, higher is better) + uncertainty 0.2331 (the base rate's own) + within-bin -0.0014. Expected calibration error 0.1241; it depends on the bins and is biased upward when bins are small.

## Discrimination

Do positives get higher probabilities than negatives? This is about ranking, not about whether the numbers are right.

ROC AUC 0.710, 95% interval [0.655, 0.760], from 252 positives and 148 negatives (0.5 is chance).

## Notes

- Calibration asks whether stated probabilities match observed frequencies; discrimination asks whether positives get higher probabilities than negatives. Either can be good while the other is poor.
- The calibration table and the expected calibration error depend on the bins; the Cox intercept and slope and Spiegelhalter's test do not.
- The Brier skill score compares with always predicting this sample's own positive rate, which flatters that reference slightly.

## Method

Brier score and log loss with normal intervals for the mean; equal-width bins (an edge value to the lower bin, as in scikit-learn) with Wilson intervals; lower score bounds truncated at 0; Murphy (1973) decomposition; logistic recalibration (Cox 1958) by Newton-Raphson with Wald intervals; Spiegelhalter (1986) z-test; DeLong AUC (DR-0011). This report gives evidence, not a verdict. DR-0027 records the reference checks.
