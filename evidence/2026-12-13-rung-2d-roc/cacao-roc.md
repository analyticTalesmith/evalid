# ROC and precision-recall evidence

**Run:** cacao-holdout

## Support

- Positive class: contains-cacao; every other reference label is negative.
- Cases: 40 positive, 80 negative (prevalence 33.3%); 0 errors and 0 missing or non-numeric scores excluded.

## Ranking quality

| Measure | Value | Chance level | Meaning |
|---|---:|---:|---|
| ROC AUC (95% interval) | 0.988 [0.960, 0.997] | 0.500 | Probability that a random positive scores above a random negative (ties count half) |
| Average precision | 0.973 (no interval) | 0.358 | Precision averaged over recall levels; chance is the expected value for a random ranking of these counts (above the prevalence in small samples) |

## Operating points

Thresholds you selected. A case is flagged when its score is at or above the threshold.

| Threshold | TP | FP | TN | FN | Sensitivity | False-positive rate | Precision |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.48 | 40 | 12 | 68 | 0 | 100.0% | 15.0% | 76.9% |
| 0.54 | 39 | 7 | 73 | 1 | 97.5% | 8.8% | 84.8% |
| 0.7 | 30 | 1 | 79 | 10 | 75.0% | 1.2% | 96.8% |

## Curve points (ROC and precision-recall)

Up to 21 points from flagging nothing to flagging everything.

| Threshold | TP | FP | TN | FN | Sensitivity | False-positive rate | Precision |
|---:|---:|---:|---:|---:|---:|---:|---:|
| flag nothing | 0 | 0 | 80 | 40 | 0.0% | 0.0% | n/a |
| 0.92 | 8 | 0 | 80 | 32 | 20.0% | 0.0% | 100.0% |
| 0.87 | 14 | 0 | 80 | 26 | 35.0% | 0.0% | 100.0% |
| 0.78 | 21 | 1 | 79 | 19 | 52.5% | 1.2% | 95.5% |
| 0.73 | 26 | 1 | 79 | 14 | 65.0% | 1.2% | 96.3% |
| 0.7 | 30 | 1 | 79 | 10 | 75.0% | 1.2% | 96.8% |
| 0.67 | 37 | 1 | 79 | 3 | 92.5% | 1.2% | 97.4% |
| 0.6 | 37 | 4 | 76 | 3 | 92.5% | 5.0% | 90.2% |
| 0.56 | 38 | 6 | 74 | 2 | 95.0% | 7.5% | 86.4% |
| 0.52 | 40 | 8 | 72 | 0 | 100.0% | 10.0% | 83.3% |
| 0.47 | 40 | 14 | 66 | 0 | 100.0% | 17.5% | 74.1% |
| 0.44 | 40 | 18 | 62 | 0 | 100.0% | 22.5% | 69.0% |
| 0.4 | 40 | 25 | 55 | 0 | 100.0% | 31.2% | 61.5% |
| 0.37 | 40 | 32 | 48 | 0 | 100.0% | 40.0% | 55.6% |
| 0.34 | 40 | 37 | 43 | 0 | 100.0% | 46.2% | 51.9% |
| 0.3 | 40 | 49 | 31 | 0 | 100.0% | 61.3% | 44.9% |
| 0.25 | 40 | 56 | 24 | 0 | 100.0% | 70.0% | 41.7% |
| 0.2 | 40 | 63 | 17 | 0 | 100.0% | 78.8% | 38.8% |
| 0.16 | 40 | 69 | 11 | 0 | 100.0% | 86.2% | 36.7% |
| 0.1 | 40 | 73 | 7 | 0 | 100.0% | 91.2% | 35.4% |
| 0.01 | 40 | 80 | 0 | 0 | 100.0% | 100.0% | 33.3% |

## Interpretation limits

- Ranking metrics (AUC, average precision) do not select a cost-optimal threshold. To choose one, declare an error-cost profile and run `eval-platform threshold`.
- AUC averages over every threshold, including ones nobody would use.
- Precision and average precision depend on this suite's prevalence, which the people who built the suite chose; deployment prevalence may differ.
- Scores are treated as rankings, not calibrated probabilities.
- The AUC interval uses the DeLong variance on the logit scale (95%). Average precision is descriptive, with no interval.
- This describes one run; it does not compare two.
