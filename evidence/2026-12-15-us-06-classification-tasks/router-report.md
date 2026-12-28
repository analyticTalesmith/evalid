# Classification report: router-baseline

- **Task:** multiclass classification (4 classes, one per case)
- **Classes:** billing, technical, sales, legal

- **Cases:** 240
- **Run errors (excluded):** 0
- **Evaluated:** 240
- **Invalid predictions:** 4 (output that is not a declared class; counted as incorrect, text not shown)

## Overall

| Measure | Estimate | 95% interval |
|---|---:|---:|
| Accuracy | 85.0% | [79.8%, 89.3%] |
| No-information rate (most prevalent class) | 40.4% | |
| P(accuracy > no-information rate), exact | 4.111e-46 | |
| Cohen's kappa | 0.783 | [0.720, 0.847] |
| Matthews correlation coefficient (MCC) | 0.784 | not computed |

## Confusion matrix

Rows are reference classes; columns are predicted classes.

| Reference \ Predicted | billing | technical | sales | legal | Invalid prediction |
|---|---:|---:|---:|---:|---:|
| billing | 88 | 3 | 1 | 5 | 0 |
| technical | 1 | 69 | 2 | 2 | 2 |
| sales | 1 | 2 | 37 | 4 | 2 |
| legal | 11 | 0 | 0 | 10 | 0 |

## By class (one-vs-rest)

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

## Averages over the declared classes

| Average | Sensitivity | PPV | F1 |
|---|---:|---:|---:|
| Macro average | 77.4% | 80.1% | 0.786 |
| Weighted average (by reference count) | 85.0% | 86.6% | 0.857 |

A per-class value with a zero denominator counts as 0 in both averages, as scikit-learn does with `zero_division=0`. None was undefined.

## Method and limits

- Accuracy and every per-class rate have an exact (Clopper-Pearson) interval. The no-information test is a one-sided exact binomial test of accuracy against the share of the most prevalent class, as in R's caret.
- Cohen's kappa uses the large-sample standard error of Fleiss, Cohen and Everitt (1969). MCC is Gorodkin's multiclass form (the phi coefficient for two classes); it has no interval here.
- Invalid predictions count as incorrect and form their own category in kappa and MCC. Run errors are excluded; if they are systematic, the remaining cases may be biased.
- d′ = z(sensitivity) − z(false-positive rate) and c = −0.5 × [z(sensitivity) + z(false-positive rate)], with 0.5 added to each one-vs-rest cell first; they assume equal-variance normal distributions and have no interval here.
- The intervals describe sampling of 240 cases; they do not establish representativeness, validity or fairness.
