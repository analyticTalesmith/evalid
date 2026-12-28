# Classification report: router-open-set

- **Task:** multiclass classification (4 classes, one per case)
- **Classes:** billing, technical, sales, legal
- **Reject label:** human (the classifier abstained; never correct)
- **Unknown label:** out-of-scope (the case belongs to none of the classes; correct when the reference is also unknown)

- **Cases:** 280
- **Run errors (excluded):** 0
- **Evaluated:** 280
- **Invalid predictions:** 9 (output that is not a declared class, reject label or unknown label; counted as incorrect, text not shown)

## In plain language

**Accuracy is 76.8% (95% interval 71.4% to 81.6%) on 280 cases; always predicting the most common class would score 34.6%. The data show it beats that baseline (exact one-sided test, p 5.35e-47).**

- **What it means:** It misses legal most often: it finds 71.4% (95% interval 47.8% to 88.7%) of those cases, against 82.6% for sales. It answers 91.1% (95% interval 87.1% to 94.1%) of cases (coverage) and is correct on 84.3% (95% interval 79.3% to 88.6%) of those it answers. It flags 65.0% (95% interval 48.3% to 79.4%) of the out-of-scope cases as unknown.
- **What it does not mean:** Accuracy counts every case equally, so a rare class can fail while accuracy stays high: read the per-class table before relying on it. It does not compare this classifier with another; classification compare on the same cases does. It describes these cases; it does not show the result holds for cases unlike these.

*About this method:* Accuracy is the share of cases classified correctly, with an exact interval; it is compared with always predicting the most common class by an exact one-sided binomial test. Sensitivity is the share of a class's cases the classifier finds. It assumes the cases are independent and like those the classifier will meet. The tests, formulas and full output follow.


## Overall

| Measure | Estimate | 95% interval |
|---|---:|---:|
| Accuracy | 76.8% | [71.4%, 81.6%] |
| No-information rate (share of the most prevalent reference label) | 34.6% | |
| P(accuracy > no-information rate), exact | 5.345e-47 | |
| Cohen's kappa | 0.703 | [0.643, 0.764] |
| Matthews correlation coefficient (MCC) | 0.710 | not computed |

## Confusion matrix

Rows are reference labels; columns are predicted labels.

| Reference \ Predicted | billing | technical | sales | legal | out-of-scope | human | Invalid prediction |
|---|---:|---:|---:|---:|---:|---:|---:|
| billing | 78 | 1 | 1 | 4 | 3 | 7 | 3 |
| technical | 3 | 58 | 1 | 2 | 2 | 6 | 4 |
| sales | 0 | 0 | 38 | 0 | 3 | 4 | 1 |
| legal | 2 | 0 | 0 | 15 | 0 | 3 | 1 |
| out-of-scope | 9 | 0 | 0 | 0 | 26 | 5 | 0 |

## By class (one-vs-rest)

Each class is treated as positive and every other class as negative. Intervals are exact (Clopper-Pearson), 95%.

| Class | Prevalence | Detection prevalence | Sensitivity | Specificity | PPV | NPV |
|---|---:|---:|---:|---:|---:|---:|
| billing | 34.6% | 32.9% | 80.4% [71.1%, 87.8%] | 92.3% [87.5%, 95.8%] | 84.8% [75.8%, 91.4%] | 89.9% [84.7%, 93.8%] |
| technical | 27.1% | 21.1% | 76.3% [65.2%, 85.3%] | 99.5% [97.3%, 100.0%] | 98.3% [90.9%, 100.0%] | 91.9% [87.4%, 95.1%] |
| sales | 16.4% | 14.3% | 82.6% [68.6%, 92.2%] | 99.1% [96.9%, 99.9%] | 95.0% [83.1%, 99.4%] | 96.7% [93.5%, 98.6%] |
| legal | 7.5% | 7.5% | 71.4% [47.8%, 88.7%] | 97.7% [95.0%, 99.1%] | 71.4% [47.8%, 88.7%] | 97.7% [95.0%, 99.1%] |

| Class | TP | FP | TN | FN | F1 | Balanced accuracy | d′ | c |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| billing | 78 | 14 | 169 | 19 | 0.825 | 86.4% | 2.258 | 0.284 |
| technical | 58 | 1 | 203 | 18 | 0.859 | 87.9% | 3.147 | 0.868 |
| sales | 38 | 2 | 232 | 8 | 0.884 | 90.9% | 3.215 | 0.695 |
| legal | 15 | 6 | 253 | 6 | 0.714 | 84.6% | 2.497 | 0.711 |

## Averages over the declared classes

| Average | Sensitivity | PPV | F1 |
|---|---:|---:|---:|
| Macro average | 77.7% | 87.4% | 0.821 |
| Weighted average (by reference count) | 78.8% | 89.9% | 0.838 |

A per-class value with a zero denominator counts as 0 in both averages, as scikit-learn does with `zero_division=0`. None was undefined.

## Reject option

A prediction of `human` means the classifier abstained (DR-0033). Coverage is the share of cases it answered; selective accuracy is its accuracy on those. Accuracy over all cases equals coverage times selective accuracy, so read them together. Intervals are exact, 95%.

| Run | Coverage | Selective accuracy | Rejected, by reference class |
|---|---:|---:|---|
| This run | 91.1% [87.1%, 94.1%] | 84.3% [79.3%, 88.6%] | billing 7, technical 6, sales 4, legal 3, out-of-scope 5 |

## Open set

A reference of `out-of-scope` means the case belongs to none of the declared classes (DR-0033). Unknown detection treats those cases as positive: sensitivity is the share caught, specificity the share of in-scope cases not turned away. Known-class accuracy is the accuracy on cases with a declared class. Intervals are exact, 95%.

| Run | Unknown detection: sensitivity | Specificity | PPV | Known-class accuracy |
|---|---:|---:|---:|---:|
| This run | 65.0% [48.3%, 79.4%] | 96.7% [93.5%, 98.6%] | 76.5% [58.8%, 89.3%] | 78.8% [73.0%, 83.7%] |

## Method and limits

- Accuracy and every per-class rate have an exact (Clopper-Pearson) interval. The no-information test is a one-sided exact binomial test of accuracy against the share of the most prevalent class, as in R's caret.
- Cohen's kappa uses the large-sample standard error of Fleiss, Cohen and Everitt (1969). MCC is Gorodkin's multiclass form (the phi coefficient for two classes); it has no interval here.
- Invalid predictions count as incorrect and form their own category in kappa and MCC. Run errors are excluded; if they are systematic, the remaining cases may be biased.
- A rejection is never correct: it is a category of its own in kappa and MCC, and a false negative for its reference class in the per-class rows.
- The unknown label is a category in kappa, MCC and the no-information rate, and is reported through unknown detection; the per-class rows and averages cover the declared classes only. If one label serves both as a hand-off and as an out-of-scope answer, it is read here as a claim that the case is out of scope.
- d′ = z(sensitivity) − z(false-positive rate) and c = −0.5 × [z(sensitivity) + z(false-positive rate)], with 0.5 added to each one-vs-rest cell first; they assume equal-variance normal distributions and have no interval here.
- The intervals describe sampling of 280 cases; they do not establish representativeness, validity or fairness.
