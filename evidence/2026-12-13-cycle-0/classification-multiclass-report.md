# Local classification comparison

**Baseline:** classification-multiclass-baseline
**Candidate:** classification-multiclass-candidate
**Aligned, non-error cases:** 9
**Pairs excluded because either run errored:** 0
**Paired-bootstrap settings:** 95% intervals; 10,000 iterations; seed 0

## Confusion matrices

### classification-multiclass-baseline confusion matrix

Evaluated in paired comparison: 9/9; errors in this run: 0; excluded from paired sample: 0; overall accuracy: 55.6%

| Actual \ Predicted | bird | cat | dog | unrecognized |
|---|---:|---:|---:|---:|
| bird | 2 | 0 | 1 | 0 |
| cat | 0 | 1 | 1 | 1 |
| dog | 0 | 1 | 2 | 0 |

### classification-multiclass-candidate confusion matrix

Evaluated in paired comparison: 9/9; errors in this run: 0; excluded from paired sample: 0; overall accuracy: 88.9%

| Actual \ Predicted | bird | cat | dog |
|---|---:|---:|---:|
| bird | 3 | 0 | 0 |
| cat | 0 | 3 | 0 |
| dog | 0 | 1 | 2 |

## Per-class one-vs-rest metrics

Each class is treated as positive and all other reference classes as negative. Counts and observed rates are uncorrected.

| Class | Run | Support | TP | FP | TN | FN | Sensitivity | False alarm | Specificity | Precision | NPV | Accuracy | F1 | Balanced accuracy | d′ | Criterion c |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bird | Baseline | 3 | 2 | 0 | 6 | 1 | 66.7% | 0.0% | 100.0% | 100.0% | 85.7% | 88.9% | 80.0% | 83.3% | 1.784 | 0.573 |
| bird | Candidate | 3 | 3 | 0 | 6 | 0 | 100.0% | 0.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 2.616 | 0.157 |
| cat | Baseline | 3 | 1 | 1 | 5 | 2 | 33.3% | 16.7% | 83.3% | 50.0% | 71.4% | 66.7% | 40.0% | 58.3% | 0.473 | 0.555 |
| cat | Candidate | 3 | 3 | 1 | 5 | 0 | 100.0% | 16.7% | 83.3% | 75.0% | 100.0% | 88.9% | 85.7% | 91.7% | 1.942 | -0.179 |
| dog | Baseline | 3 | 2 | 2 | 4 | 1 | 66.7% | 33.3% | 66.7% | 50.0% | 80.0% | 66.7% | 57.1% | 66.7% | 0.685 | 0.024 |
| dog | Candidate | 3 | 2 | 0 | 6 | 1 | 66.7% | 0.0% | 100.0% | 100.0% | 85.7% | 88.9% | 80.0% | 83.3% | 1.784 | 0.573 |

## Paired rate differences

Differences are candidate minus baseline; intervals resample case pairs within each class stratum.

| Class | Measure | Pairs | Baseline | Candidate | Difference | Paired-bootstrap interval |
|---|---|---:|---:|---:|---:|---:|
| bird | Sensitivity | 3 | 66.7% | 100.0% | +33.3% | 95% [+0.0%, +100.0%] |
| bird | False-alarm rate | 6 | 0.0% | 0.0% | +0.0% | 95% [+0.0%, +0.0%] |
| cat | Sensitivity | 3 | 33.3% | 100.0% | +66.7% | 95% [+0.0%, +100.0%] |
| cat | False-alarm rate | 6 | 16.7% | 16.7% | +0.0% | 95% [-50.0%, +50.0%] |
| dog | Sensitivity | 3 | 66.7% | 66.7% | +0.0% | 95% [-100.0%, +100.0%] |
| dog | False-alarm rate | 6 | 33.3% | 0.0% | -33.3% | 95% [-66.7%, +0.0%] |

## Method and limits

- d′ = z(hit rate) − z(false-alarm rate); criterion c = −0.5 × [z(hit rate) + z(false-alarm rate)].
- The d′ and c calculations use a log-linear correction: add 0.5 to each one-vs-rest confusion cell before converting the two rates to z scores. Displayed counts and rates remain uncorrected.
- d′ and c assume equal-variance normal signal and noise distributions. Per-class one-vs-rest values do not combine into an omnibus multi-class SDT score.
- With the displayed class treated as positive, c below zero indicates a more liberal tendency to predict that class and c above zero a more conservative tendency, under the stated model.
- The bootstrap interval describes uncertainty in the paired per-class rate difference under the observed case-pair sampling scheme; it does not establish representativeness, practical value, validity, fairness, or causality.
- d′ and criterion c are point estimates here; the report does not calculate uncertainty intervals for them.
- Cases with errors in either run are excluded from both sides so the comparison uses the same denominator. If errors are systematic, the remaining cases may be biased.
- A prediction outside the reference-label set is grouped under the `unrecognized` matrix column and counts as a miss for its reference class. Free-form response text is not written to this report.
