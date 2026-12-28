# Threshold proposals by error-cost profile

**Run:** cacao-tuning

## Declared error-cost profile

- Declared profile: must-never-miss (suite metadata)
- This is a stakeholder choice, not a statistical finding: it records which error the people affected consider more costly. Every profile's proposal is shown below so the effect of the choice is visible.
- Positive class: contains-cacao; every other reference label is negative. A case is flagged when its score is at or above the threshold.
- Cases in cacao-tuning: 40 positive, 80 negative; 0 errors and 0 missing or non-numeric scores excluded.

## Fit on cacao-tuning (optimistic: thresholds were chosen on these cases)

Counts and rates only. A threshold chosen on these cases fits them by construction, so no bound on unseen cases is given here.

| Profile | Rule | TP | FP | TN | FN | Sensitivity (95%) | Specificity (95%) |
|---|---|---:|---:|---:|---:|---:|---:|
| **must-never-miss** (declared) | flag when score >= 0.48 | 40 | 11 | 69 | 0 | 100.0% [91.2%, 100.0%] | 86.2% [77.0%, 92.1%] |
| must-never-falsely-flag | flag when score >= 0.7 | 28 | 0 | 80 | 12 | 70.0% [54.6%, 81.9%] | 100.0% [95.4%, 100.0%] |
| balanced | flag when score >= 0.54 | 38 | 7 | 73 | 2 | 95.0% [83.5%, 98.6%] | 91.2% [83.0%, 95.7%] |
| ranked-not-gated | no gate: rank cases by score for review | | | | | | |

## Holdout: cacao-holdout (cases not used to choose the thresholds)

The same thresholds, applied unchanged. Only these bounds speak to unseen cases. 0 errors and 0 missing or non-numeric scores excluded; an excluded positive is not counted as a miss here, but would go unflagged in use.

| Profile | Rule | TP | FP | TN | FN | Miss rate up to (95%) | False-flag rate up to (95%) |
|---|---|---:|---:|---:|---:|---:|---:|
| **must-never-miss** (declared) | flag when score >= 0.48 | 40 | 12 | 68 | 0 | 7.2% | 23.2% |
| must-never-falsely-flag | flag when score >= 0.7 | 30 | 1 | 79 | 10 | 38.7% | 5.8% |
| balanced | flag when score >= 0.54 | 39 | 7 | 73 | 1 | 11.3% | 15.8% |
| ranked-not-gated | no gate: rank cases by score for review | | | | | | |

## Why each threshold

- **must-never-miss:** flag when score >= 0.48. The lowest positive score, so every observed positive is flagged; the false flags at this threshold are the review cost of never missing. The threshold was chosen on these cases, so its counts here are optimistic; apply it to separate cases (--holdout) before relying on it.
- **must-never-falsely-flag:** flag when score >= 0.7. The lowest observed score above every negative, so no observed negative is flagged; the misses at this threshold are the cost of never falsely flagging. The threshold was chosen on these cases, so its counts here are optimistic; apply it to separate cases (--holdout) before relying on it.
- **balanced:** flag when score >= 0.54. Maximum Youden's J (sensitivity + specificity - 1): equal weight on the miss rate and the false-flag rate, which is itself a choice. With these counts one miss weighs as much as 2 false flags. J ties at 0.53, 0.48, which flag more cases; the highest tied threshold is proposed. The threshold was chosen on these cases, so its counts here are optimistic; apply it to separate cases (--holdout) before relying on it.
- **ranked-not-gated:** no gate: rank cases by score for review. No threshold is proposed; results are ranked, not gated.

## Interpretation limits

- A must-never-miss threshold shows zero misses on the cases it was chosen on because it was chosen to. Only the holdout shows how it performs on new inputs.
- Holdout bounds are one-sided exact (Clopper-Pearson) 95% upper bounds on the miss and false-flag rates; sensitivity and specificity intervals are Wilson intervals.
- Scores rank cases; they are not treated as calibrated probabilities.
- Zero holdout misses do not establish zero risk. To bound the miss rate more tightly, add positive cases: `eval-platform plan zero-failure --max-rate 0.01` gives how many.
