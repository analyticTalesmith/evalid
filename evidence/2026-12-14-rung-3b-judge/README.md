# Rung 3b evidence: judge calibration, US-25 (2026-12-14)

**Claim:** A builder can compare a binary automated judge with an independent human reference on held-out cases. The report shows:
- the judge version, and the rubric and prompt by size and SHA-256;
- the held-out sample;
- confusion counts;
- hit rate, false-alarm rate, precision and accuracy, each with a Wilson interval;
- Cohen's κ;
- Youden's J;
- the missed and falsely flagged cases;
- case-type rows;
- an order check.

Calibration examples are kept apart from held-out ones, and the report says agreement is not proof of validity.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 539 tests pass; ruff and pyright strict are clean.

| US-25 scenario step | Evidence |
|---|---|
| Judge and independent human reference ratings on calibration and held-out samples | `--holdout` (required) and `--calibration` (optional; its absence is flagged) in the DR-0014 ratings CSV; the reference is a named rater, for example an adjudicated one |
| Judge version, rubric, prompt, sample, agreement and errors reported | Version text; size and SHA-256 of rubric and prompt, whose text is never copied (tested); held-out counts and exclusions; rates with Wilson intervals; κ; Youden's J; error case IDs |
| Subgroup or order checks | Case-type rows with Wilson intervals; order check gives flip rate, direction and exact McNemar |
| Calibration examples distinct from held-out examples | Refused if any case ID is shared in any dimension, ignoring letter case, or if the files are different dimensions ([runs.txt](runs.txt) shows the refusal) |
| Agreement not presented as proof of validity | First interpretation limit; case-mix caveat on the rates |

Reference checks:
- hit, false-alarm and precision intervals against statsmodels Wilson;
- κ and its standard error against statsmodels `cohens_kappa`;
- the order-check p-value against statsmodels exact McNemar.

## Run

[judge-report.md](judge-report.md), on the synthetic example in `examples/judge/`:

| Measure | Value | 95% interval |
|---|---:|---|
| Hit rate | 88.9% | [74.7%, 95.6%] |
| False-alarm rate | 7.1% | [3.3%, 14.7%] |
| Cohen's κ | 0.805 | [0.689, 0.920] |

Order check: 8 of 120 verdicts changed, p = 0.29.

## Review

A fresh-eyes reviewer found that several realistic inputs were accepted silently and gave wrong held-out rates, the very numbers Rogan-Gladen will use. All are fixed and tested:
- `--positive` was accepted when only the judge used that label.
- Judge labels such as `error` counted as negatives.
- A calibration file from another dimension was accepted, and the report still claimed separation.
- A case shared under another dimension or in different letter case slipped through.
- The calibration file was never validated.
- NaN or infinite thresholds were accepted.
- The order rater's scale was pooled with the judge's.
- κ was shown as 0.000 when one side was constant.
- The warning width ignored `--confidence`.
- The report claimed hit and false-alarm rates are free of case mix.

The reviewer's notes for the Rogan-Gladen step are recorded in DR-0015's consequences.

## Limits

- Synthetic data.
- Binary judges only.
- Choosing a threshold for scored judges stays with `eval-platform threshold` on the calibration set.
- Case-type rows are descriptive.
