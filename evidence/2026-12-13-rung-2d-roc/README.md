# Rung 2d evidence: ROC and precision-recall, US-07 (2026-12-13)

**Claim:** A builder can analyze a scored classifier's ranking quality separately from hard labels. The report covers:
- ROC AUC with an interval;
- average precision beside its random-ranking value;
- support and prevalence;
- TP, FP, TN and FN at chosen thresholds.

The report also says that ranking metrics do not select a cost-optimal threshold.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 391 tests pass; ruff and pyright strict are clean.

| US-07 scenario step | Evidence |
|---|---|
| ROC and precision-recall evidence, support and prevalence | AUC with a DeLong logit interval, AP, prevalence, counts and exclusions, and a curve table capped at 21 points (`test_roc.py`, `test_roc_cli.py`) |
| Selected threshold operating points with TP, FP, TN, FN | `--threshold` (repeatable, deduplicated); default observed quartiles labelled "not recommendations" |
| Ranking metrics do not select a cost-optimal threshold | Report wording is tested and points to `eval-platform threshold` |

## Reference checks

These follow DR-0006; tolerances are in [statistical-methods.md](../../docs/statistical-methods.md#reference-checks-dr-0006).

- **AUC:**
  - Hanley & McNeil (1982) Table 1: 0.893.
  - scikit-learn's documented example: 0.75.
  - SciPy Mann-Whitney U on 50 random tied datasets.
- **DeLong standard error:**
  - A direct pairwise transcription of the formula.
  - A seeded coverage simulation: 2,000 binormal replicates, with coverage required to be 93–97%.
- **Average precision:**
  - scikit-learn's documented example: 0.8333.
  - The reviewer's transcription of scikit-learn's algorithm agreed to within 1e-16 over 3,000 tied inputs.
  - The random-ranking value was checked against full enumeration.

## Demonstration

[roc-run.txt](roc-run.txt) and [cacao-roc.md](cacao-roc.md) come from the cacao holdout (40 positive, 80 negative):
- AUC is 0.988 [0.960, 0.997].
- AP is 0.973, against 0.358 for a random ranking.
- At thresholds 0.48, 0.54 and 0.7, the counts match the `threshold` report's holdout table.

## Review

A fresh-eyes reviewer confirmed the DeLong and AP maths and found six issues. Two mattered:
- The prevalence was shown as AP's chance level, which understates chance in small suites.
- The run time was quadratic.

All six are fixed, and three tickets are recorded in the [journal](../../docs/architecture-journal.md). See the [AI review log](../ai-review-log.md).

## Limits

- One run only: there is no comparison of two classifiers' AUCs.
- AP has no interval.
- At perfect separation, no AUC interval is given.
- Binary, one-vs-rest only. Scores are treated as rankings, not probabilities.
