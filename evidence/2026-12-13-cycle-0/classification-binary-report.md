# Local classification comparison

**Baseline:** classification-binary-baseline
**Candidate:** classification-binary-candidate
**Aligned, non-error cases:** 8
**Pairs excluded because either run errored:** 0
**Paired-bootstrap settings:** 95% intervals; 10,000 iterations; seed 0

## Confusion matrices

### classification-binary-baseline confusion matrix

Evaluated in paired comparison: 8/8; errors in this run: 0; excluded from paired sample: 0; overall accuracy: 62.5%

| Actual \ Predicted | negative | positive |
|---|---:|---:|
| negative | 3 | 1 |
| positive | 2 | 2 |

### classification-binary-candidate confusion matrix

Evaluated in paired comparison: 8/8; errors in this run: 0; excluded from paired sample: 0; overall accuracy: 75.0%

| Actual \ Predicted | negative | positive |
|---|---:|---:|
| negative | 3 | 1 |
| positive | 1 | 3 |

## Per-class one-vs-rest metrics

Each class is treated as positive and all other reference classes as negative. Counts and observed rates are uncorrected.

| Class | Run | Support | TP | FP | TN | FN | Sensitivity | False alarm | Specificity | Precision | NPV | Accuracy | F1 | Balanced accuracy | d′ | Criterion c |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| negative | Baseline | 4 | 3 | 2 | 2 | 1 | 75.0% | 50.0% | 50.0% | 60.0% | 66.7% | 62.5% | 66.7% | 62.5% | 0.524 | -0.262 |
| negative | Candidate | 4 | 3 | 1 | 3 | 1 | 75.0% | 25.0% | 75.0% | 75.0% | 75.0% | 75.0% | 75.0% | 75.0% | 1.049 | -0.000 |
| positive | Baseline | 4 | 2 | 1 | 3 | 2 | 50.0% | 25.0% | 75.0% | 66.7% | 60.0% | 62.5% | 57.1% | 62.5% | 0.524 | 0.262 |
| positive | Candidate | 4 | 3 | 1 | 3 | 1 | 75.0% | 25.0% | 75.0% | 75.0% | 75.0% | 75.0% | 75.0% | 75.0% | 1.049 | -0.000 |

## Paired rate differences

Differences are candidate minus baseline; intervals resample case pairs within each class stratum.

| Class | Measure | Pairs | Baseline | Candidate | Difference | Paired-bootstrap interval |
|---|---|---:|---:|---:|---:|---:|
| negative | Sensitivity | 4 | 75.0% | 75.0% | +0.0% | 95% [-75.0%, +75.0%] |
| negative | False-alarm rate | 4 | 50.0% | 25.0% | -25.0% | 95% [-75.0%, +0.0%] |
| positive | Sensitivity | 4 | 50.0% | 75.0% | +25.0% | 95% [+0.0%, +75.0%] |
| positive | False-alarm rate | 4 | 25.0% | 25.0% | +0.0% | 95% [-75.0%, +75.0%] |

## Method and limits

- d′ = z(hit rate) − z(false-alarm rate); criterion c = −0.5 × [z(hit rate) + z(false-alarm rate)].
- The d′ and c calculations use a log-linear correction: add 0.5 to each one-vs-rest confusion cell before converting the two rates to z scores. Displayed counts and rates remain uncorrected.
- d′ and c assume equal-variance normal signal and noise distributions. Per-class one-vs-rest values do not combine into an omnibus multi-class SDT score.
- With the displayed class treated as positive, c below zero indicates a more liberal tendency to predict that class and c above zero a more conservative tendency, under the stated model.
- The bootstrap interval describes uncertainty in the paired per-class rate difference under the observed case-pair sampling scheme; it does not establish representativeness, practical value, validity, fairness, or causality.
- d′ and criterion c are point estimates here; the report does not calculate uncertainty intervals for them.
- Cases with errors in either run are excluded from both sides so the comparison uses the same denominator. If errors are systematic, the remaining cases may be biased.
- A prediction outside the reference-label set is grouped under the `unrecognized` matrix column and counts as a miss for its reference class. Free-form response text is not written to this report.
