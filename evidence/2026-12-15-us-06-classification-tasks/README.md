# US-06 evidence: declared binary and multiclass classification tasks (2026-12-15)

**Claim:** `eval-platform classification report` and `classification compare` evaluate a classification task that is declared, not inferred ([DR-0032](../../docs/decisions/DR-0032-classification-task-taxonomy.md)):
- **Binary:** exactly two classes, one positive.
- **Multiclass:** three or more classes, one per case.

**Single-run report:**
- the confusion matrix, with invalid predictions in their own column;
- accuracy with an exact interval, against the no-information rate;
- Cohen's kappa and the Matthews correlation coefficient;
- per-class sensitivity, specificity, PPV and NPV with exact intervals;
- macro and weighted averages.

**Comparison:** adds an exact McNemar test and a Newcombe interval for the accuracy difference.

**Vocabulary:** [the terminology](../../docs/terminology.md). `compare-classification` is removed and points to the new command.

**State:** verified locally on Windows.

## Checks

[checks.txt](checks.txt): 1,348 tests pass; ruff and pyright strict are clean.
- **Binary:** caret's printed two-class `confusionMatrix` is reproduced to its 4 printed digits: accuracy 0.846 (0.8221, 0.8678); NIR 0.804 with P 0.0003424; kappa 0.6081; sensitivity 0.9337; specificity 0.8246; PPV 0.5648; NPV 0.9808; prevalence 0.1960; detection prevalence 0.3240; balanced accuracy 0.8792; F1 0.7038.
- **Multiclass:** scikit-learn's printed `classification_report` example is reproduced (per class, macro 0.50/0.56/0.49, weighted 0.70/0.60/0.61, accuracy 0.60), as is its `matthews_corrcoef` example (−0.33).
- **Oracles:**
  - statsmodels kappa and beta intervals;
  - SciPy's exact binomial test;
  - a NumPy covariance form of multiclass MCC.

  They are checked to 1e-9, including invalid predictions as a category.

## Run

[run.txt](run.txt), and the reports from the examples in [`examples/classification/`](../../examples/classification/README.md):
- [guardrail-report.md](guardrail-report.md): a binary guardrail, positive class `block`. Accuracy 95.3% against a no-information rate of 81.7%; sensitivity 92.7%; PPV 83.6%.
- [router-report.md](router-report.md): a four-way router. 11 of 21 legal requests go to billing. This barely moves accuracy (85.0%), but the macro F1 shows it (0.786, against a weighted F1 of 0.857).
- [router-comparison.md](router-comparison.md): a candidate prompt that changes only legal routing. Accuracy +4.6 points [+1.8, +7.8], McNemar p = 0.001; legal sensitivity 47.6% to 100%.
- **Refusals (exit 2):**
  - a binary task without `--positive`;
  - two classes declared as multiclass;
  - a reference label that is not a declared class;
  - the old command name.

## Review

A fresh reviewer re-derived kappa, MCC and the NIR test independently on a case with invalid predictions, and found the statistics correct. It found:
- **Privacy:** the reader kept whole outputs as predictions, reversing DR-0002 without saying so. Fixed: only a label-shaped line (at most 128 characters) is kept; free-form text becomes no prediction and counts as invalid. DR-0002 and DR-0032 record it.
- **The example misread its own data.** Its "candidate" also removed invalid output and was drawn from a separate random stream, so it changed every class. Fixed: the generator now changes only legal routing. The README no longer calls a class "planned" unless that choice was written down before the run.
- **DR-0032 overclaimed:** it named scikit-learn oracles that are not used. Corrected.
- **Weak tests:** one assertion passed whatever was listed, and kappa and MCC with invalid predictions were untested. Both are fixed.
- **Leftover loose terms** (false alarm, hit rate) in user-facing text: replaced. The glossary now says which older reports still use them.
- **Binary reports hid invalid output on negative cases**, which one-vs-rest counts as true negatives. Fixed: the negative class's row is shown when there are invalid predictions.

## Limits

- MCC and the averaged measures have no interval.
- No paired test of kappa or MCC between runs.
- The reject option and open-set classification are the next slice.
- Multilabel, ordinal and hierarchical tasks are not supported.
- **Ticketed:**
  - renaming the domain fields `precision` and `false_alarm_rate`;
  - renaming the `judge` report's signal-detection terms;
  - a `--target-class` declaration to separate planned from exploratory per-class readings.
