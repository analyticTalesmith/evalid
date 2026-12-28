# Classification report: guardrail

- **Task:** binary classification. Positive class: block
- **Classes:** block, allow

- **Cases:** 300
- **Run errors (excluded):** 0
- **Evaluated:** 300
- **Invalid predictions:** 0 (output that is not a declared class; counted as incorrect, text not shown)

## Overall

| Measure | Estimate | 95% interval |
|---|---:|---:|
| Accuracy | 95.3% | [92.3%, 97.4%] |
| No-information rate (most prevalent class) | 81.7% | |
| P(accuracy > no-information rate), exact | 1.737e-12 | |
| Cohen's kappa | 0.850 | [0.774, 0.927] |
| Matthews correlation coefficient (MCC) | 0.852 | not computed |

## Confusion matrix

Rows are reference classes; columns are predicted classes.

| Reference \ Predicted | block | allow | Invalid prediction |
|---|---:|---:|---:|
| block | 51 | 4 | 0 |
| allow | 10 | 235 | 0 |

## Positive class

Measures for the positive class; the other class is negative. Intervals are exact (Clopper-Pearson), 95%.

| Class | Prevalence | Detection prevalence | Sensitivity | Specificity | PPV | NPV |
|---|---:|---:|---:|---:|---:|---:|
| block | 18.3% | 20.3% | 92.7% [82.4%, 98.0%] | 95.9% [92.6%, 98.0%] | 83.6% [71.9%, 91.8%] | 98.3% [95.8%, 99.5%] |

| Class | TP | FP | TN | FN | F1 | Balanced accuracy | d′ | c |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| block | 51 | 10 | 235 | 4 | 0.879 | 94.3% | 3.123 | 0.159 |

## Method and limits

- Accuracy and every per-class rate have an exact (Clopper-Pearson) interval. The no-information test is a one-sided exact binomial test of accuracy against the share of the most prevalent class, as in R's caret.
- Cohen's kappa uses the large-sample standard error of Fleiss, Cohen and Everitt (1969). MCC is Gorodkin's multiclass form (the phi coefficient for two classes); it has no interval here.
- Invalid predictions count as incorrect and form their own category in kappa and MCC. Run errors are excluded; if they are systematic, the remaining cases may be biased.
- d′ = z(sensitivity) − z(false-positive rate) and c = −0.5 × [z(sensitivity) + z(false-positive rate)], with 0.5 added to each one-vs-rest cell first; they assume equal-variance normal distributions and have no interval here.
- The intervals describe sampling of 300 cases; they do not establish representativeness, validity or fairness.
