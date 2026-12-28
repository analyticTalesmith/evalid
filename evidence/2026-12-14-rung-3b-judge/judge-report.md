# Judge calibration against a human reference

**Holdout:** holdout

## Judge and reference

| Item | Value |
|---|---|
| Judge rater | judge-v1 |
| Judge version | synthetic judge v1 (example) |
| Rubric | allergen-rubric.md (300 bytes), SHA-256 `8eab8691387c04470741f8603ea065d240f5e406c841ab2fb9c69efff3a6f4d4` |
| Prompt | judge-prompt.txt (221 bytes), SHA-256 `06db7c05962a137fe7cefa68c325bf2fdd418888db84eed32532a2a011d11156` |
| Reference rater | adjudicated |
| Positive label | fail (every other reference label is negative) |
| Judge counts as positive when | rating is fail |
| Dimension | (none) |

Rubric and prompt are identified by size and SHA-256 (CRLF read as LF) only; their text is not copied here.

## Held-out sample

- 120 held-out cases with both a judge and a reference rating: 36 reference positive, 84 negative (prevalence 30.0%).
- Excluded: 0 with no reference rating, 0 with no judge rating.
- The calibration file (calibration, 30 cases) and the holdout share no case ID in this dimension.

## Confusion counts (held-out)

| Reference | Judge positive | Judge negative |
|---|---:|---:|
| fail | 32 | 4 |
| not fail | 6 | 78 |

## Held-out accuracy

| Measure | Value | Interval | Meaning |
|---|---:|---|---|
| Hit rate (sensitivity) | 88.9% | [74.7%, 95.6%] (Wilson 95% interval) | Share of reference positives the judge flags |
| False-alarm rate | 7.1% | [3.3%, 14.7%] (Wilson 95% interval) | Share of reference negatives the judge flags |
| Precision | 84.2% | [69.6%, 92.6%] (Wilson 95% interval) | Share of judge flags that are reference positives; depends on this holdout's prevalence |
| Accuracy | 91.7% | [85.3%, 95.4%] (Wilson 95% interval) | Share of cases where judge and reference agree |
| Cohen's kappa | 0.805 | [0.689, 0.920] (95% large-sample interval (Fleiss, Cohen & Everitt 1969 standard error), clipped to [-1, 1]) | Chance-corrected agreement with the reference |
| Youden's J | 0.817 | none | Hit rate minus false-alarm rate; a corrected pass rate needs it above 0 |

## Errors to review

- Missed (4): hold-020, hold-077, hold-094, hold-097
- False alarms (6): hold-015, hold-027, hold-066, hold-104, hold-118, hold-119

## By case type (descriptive)

| Case type | Hits | Misses | False alarms | Correct rejections | Hit rate | False-alarm rate |
|---|---:|---:|---:|---:|---|---|
| multi-day | 6 | 2 | 1 | 31 | 75.0% [40.9%, 92.9%] | 3.1% [0.6%, 15.7%] |
| single-day | 26 | 2 | 5 | 47 | 92.9% [77.4%, 98.0%] | 9.6% [4.2%, 20.6%] |

## Order check

Against judge-v1-swapped, the judge's verdict changed on 8 of 120 cases (6.7% [3.4%, 12.6%]). Positive only in the original order: 2; only after reordering: 6; exact McNemar p = 0.289 for a one-directional shift.

## Calibration set (optimistic)

30 calibration cases: hits 11, misses 1, false alarms 1, correct rejections 17; hit rate 91.7%, false-alarm rate 5.6%. Point values only: the judge, rubric or prompt may have been tuned on these cases, so they are optimistic.

## Interpretation limits

- Agreement with the reference is not proof of validity. It shows the judge reproduces these reference labels on these cases; the reference may itself be wrong, and the cases may not represent future use. Check the reference's own reliability with `eval-platform agreement` first.
- These figures belong to this judge version, rubric and prompt (identified by the hashes above; CRLF is read as LF). Any change to them needs a new held-out check.
- Precision and accuracy depend on this holdout's prevalence. Hit and false-alarm rates do not, but they can differ with case mix (see the case-type rows); using them elsewhere assumes a similar mix of cases.
- Case-type rows are descriptive; small groups are noisy and no test is made across them.
- The order check covers only the order change that was run.
