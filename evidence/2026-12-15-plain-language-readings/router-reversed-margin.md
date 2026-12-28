# Classification comparison

- **Task:** multiclass classification (4 classes, one per case)
- **Classes:** billing, technical, sales, legal

- **Baseline:** router-candidate
- **Candidate:** router-baseline
- **Cases both runs evaluated:** 240
- **Margin:** 10.0 percentage points of accuracy, declared for this run
- **Cases excluded because either run errored:** 0
- **Invalid predictions:** baseline 4, candidate 4 (counted as incorrect)

## In plain language

**Not worse by more than the margin: candidate is at most 7.8 percentage points worse than baseline on accuracy, inside the predeclared margin of 10.0 percentage points (95% interval -7.8 percentage points to -1.8 percentage points). The interval also excludes no change, so there is a decline, but smaller than the margin.**

- **What it means:** A loss larger than the margin you said would matter is ruled out at this confidence level. Per class, the candidate finds fewer legal cases than the baseline (paired intervals that exclude no change, unadjusted for the number of classes: places to look, not confirmed changes).
- **What it does not mean:** It does not show candidate is better, and it relies on the margin having been declared before looking at the results. It describes these cases; it does not show the result holds for cases unlike these.

*About this method:* Two runs are compared on the same cases. The reading comes from Newcombe's interval for the paired accuracy difference, against the margin when one was declared, the same rule `compare` applies to a pass rate; when the exact McNemar test (from the cases one run got right and the other wrong) points the other way, the reading is borderline, while the verdict printed by the command still follows the interval. It assumes the cases are independent. The tests, formulas and full output follow.

## Accuracy

| Run | Correct | Accuracy | 95% interval |
|---|---:|---:|---:|
| Baseline | 215 of 240 | 89.6% | [85.0%, 93.1%] |
| Candidate | 204 of 240 | 85.0% | [79.8%, 89.3%] |

Difference (candidate minus baseline): -4.6%, 95% interval [-7.8%, -1.8%] (Newcombe paired score interval). Exact McNemar test: p = 0.0009766, from 0 cases only the candidate got right and 11 only the baseline got right.

## Agreement beyond chance

| Run | Cohen's kappa | 95% interval | MCC |
|---|---:|---:|---:|
| Baseline | 0.853 | [0.799, 0.906] | 0.855 |
| Candidate | 0.783 | [0.720, 0.847] | 0.784 |

## Confusion matrices

### Baseline: router-candidate

Rows are reference labels; columns are predicted labels.

| Reference \ Predicted | billing | technical | sales | legal | Invalid prediction |
|---|---:|---:|---:|---:|---:|
| billing | 88 | 3 | 1 | 5 | 0 |
| technical | 1 | 69 | 2 | 2 | 2 |
| sales | 1 | 2 | 37 | 4 | 2 |
| legal | 0 | 0 | 0 | 21 | 0 |

### Candidate: router-baseline

Rows are reference labels; columns are predicted labels.

| Reference \ Predicted | billing | technical | sales | legal | Invalid prediction |
|---|---:|---:|---:|---:|---:|
| billing | 88 | 3 | 1 | 5 | 0 |
| technical | 1 | 69 | 2 | 2 | 2 |
| sales | 1 | 2 | 37 | 4 | 2 |
| legal | 11 | 0 | 0 | 10 | 0 |

## Class measures: baseline

Each class is treated as positive and every other class as negative. Intervals are exact (Clopper-Pearson), 95%.

| Class | Prevalence | Detection prevalence | Sensitivity | Specificity | PPV | NPV |
|---|---:|---:|---:|---:|---:|---:|
| billing | 40.4% | 37.5% | 90.7% [83.1%, 95.7%] | 98.6% [95.0%, 99.8%] | 97.8% [92.2%, 99.7%] | 94.0% [88.9%, 97.2%] |
| technical | 31.7% | 30.8% | 90.8% [81.9%, 96.2%] | 97.0% [93.0%, 99.0%] | 93.2% [84.9%, 97.8%] | 95.8% [91.5%, 98.3%] |
| sales | 19.2% | 16.7% | 80.4% [66.1%, 90.6%] | 98.5% [95.5%, 99.7%] | 92.5% [79.6%, 98.4%] | 95.5% [91.6%, 97.9%] |
| legal | 8.8% | 13.3% | 100.0% [83.9%, 100.0%] | 95.0% [91.2%, 97.5%] | 65.6% [46.8%, 81.4%] | 100.0% [98.2%, 100.0%] |

| Class | TP | FP | TN | FN | F1 | Balanced accuracy | d′ | c |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| billing | 88 | 2 | 141 | 9 | 0.941 | 94.7% | 3.411 | 0.406 |
| technical | 69 | 5 | 159 | 7 | 0.920 | 93.9% | 3.130 | 0.269 |
| sales | 37 | 3 | 191 | 9 | 0.860 | 89.4% | 2.932 | 0.632 |
| legal | 21 | 11 | 208 | 0 | 0.792 | 97.5% | 3.624 | -0.189 |

## Class measures: candidate

Each class is treated as positive and every other class as negative. Intervals are exact (Clopper-Pearson), 95%.

| Class | Prevalence | Detection prevalence | Sensitivity | Specificity | PPV | NPV |
|---|---:|---:|---:|---:|---:|---:|
| billing | 40.4% | 42.1% | 90.7% [83.1%, 95.7%] | 90.9% [85.0%, 95.1%] | 87.1% [79.0%, 93.0%] | 93.5% [88.1%, 97.0%] |
| technical | 31.7% | 30.8% | 90.8% [81.9%, 96.2%] | 97.0% [93.0%, 99.0%] | 93.2% [84.9%, 97.8%] | 95.8% [91.5%, 98.3%] |
| sales | 19.2% | 16.7% | 80.4% [66.1%, 90.6%] | 98.5% [95.5%, 99.7%] | 92.5% [79.6%, 98.4%] | 95.5% [91.6%, 97.9%] |
| legal | 8.8% | 8.8% | 47.6% [25.7%, 70.2%] | 95.0% [91.2%, 97.5%] | 47.6% [25.7%, 70.2%] | 95.0% [91.2%, 97.5%] |

| Class | TP | FP | TN | FN | F1 | Balanced accuracy | d′ | c |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| billing | 88 | 13 | 130 | 9 | 0.889 | 90.8% | 2.617 | 0.009 |
| technical | 69 | 5 | 159 | 7 | 0.920 | 93.9% | 3.130 | 0.269 |
| sales | 37 | 3 | 191 | 9 | 0.860 | 89.4% | 2.932 | 0.632 |
| legal | 10 | 11 | 208 | 11 | 0.476 | 71.3% | 1.566 | 0.840 |

## Paired rate differences by class

Candidate minus baseline. Each class is treated as positive and every other class as negative; intervals resample case pairs within the class's reference cases (sensitivity) or the other cases (false-positive rate), 10,000 iterations, seed 0.

| Class | Measure | Cases | Baseline | Candidate | Difference | Interval |
|---|---|---:|---:|---:|---:|---:|
| billing | Sensitivity | 97 | 90.7% | 90.7% | +0.0% | [+0.0%, +0.0%] |
| billing | False-positive rate | 143 | 1.4% | 9.1% | +7.7% | [+3.5%, +11.9%] |
| technical | Sensitivity | 76 | 90.8% | 90.8% | +0.0% | [+0.0%, +0.0%] |
| technical | False-positive rate | 164 | 3.0% | 3.0% | +0.0% | [+0.0%, +0.0%] |
| sales | Sensitivity | 46 | 80.4% | 80.4% | +0.0% | [+0.0%, +0.0%] |
| sales | False-positive rate | 194 | 1.5% | 1.5% | +0.0% | [+0.0%, +0.0%] |
| legal | Sensitivity | 21 | 100.0% | 47.6% | -52.4% | [-71.4%, -33.3%] |
| legal | False-positive rate | 219 | 5.0% | 5.0% | +0.0% | [+0.0%, +0.0%] |

## Averages

| Run | Macro F1 | Weighted F1 | Macro sensitivity | Macro PPV |
|---|---:|---:|---:|---:|
| Baseline | 0.879 | 0.906 | 90.5% | 87.3% |
| Candidate | 0.786 | 0.857 | 77.4% | 80.1% |

## Miss-rate bounds (candidate)

Upper bound on how often the candidate misses each class, from its reference cases.

- billing: 9 of 97 reference cases were missed. With 95% confidence the true rate is at most 15.6% (exact one-sided Clopper-Pearson bound).
- technical: 7 of 76 reference cases were missed. With 95% confidence the true rate is at most 16.6% (exact one-sided Clopper-Pearson bound).
- sales: 9 of 46 reference cases were missed. With 95% confidence the true rate is at most 31.7% (exact one-sided Clopper-Pearson bound).
- legal: 11 of 21 reference cases were missed. With 95% confidence the true rate is at most 71.4% (exact one-sided Clopper-Pearson bound).

## Method and limits

- Both runs are measured on the cases both evaluated, so they share a denominator. If run errors are systematic, the remaining cases may be biased.
- An invalid prediction (output that is not a declared class, reject label or unknown label) is incorrect and counted in its own column; its text is not written to this report.
- Kappa and MCC are reported for each run; no test of their difference is made. The intervals describe sampling of cases, not representativeness, validity or fairness.
