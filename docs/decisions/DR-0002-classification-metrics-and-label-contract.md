# DR 0002: classification metrics and label contract

- **Status:** accepted; the prediction mapping in Consequences was amended by [DR-0032](DR-0032-classification-task-taxonomy.md): predictions are matched against declared classes, and only free-form text (not one label-shaped line) is dropped before the domain
- **Date:** 2026-12-12
- **Applies to:** Local binary and multi-class classification analysis

## Decision

Classification exports carry a stable case ID and a reference label in Promptfoo test metadata; the predicted label is the result's string output. The analyzer compares only case-aligned records with matching reference labels. It reports a full confusion matrix and, for each reference class, a one-vs-rest view with true positives, false positives, true negatives, false negatives, sensitivity, false-alarm rate, specificity, precision, and accuracy-related summaries. Multi-class output retains the full matrix and does not collapse per-class discrimination into one d-prime. Predictions outside the reference taxonomy count as misses for their true class and appear only in a constant `unrecognized` output column, so arbitrary response text is not copied into the report.

For each class, report d-prime and criterion c from one-vs-rest hit and false-alarm rates. Apply the log-linear correction by adding 0.5 to each 2x2 cell for these z-score calculations, including when observed rates are not extreme. Keep observed counts and rates uncorrected in the report. State that d-prime and c use the equal-variance normal signal-detection model; they are not direct estimates of business value or model threshold quality.

## Reason

Builders use both conventional predictive models and LLM workflows to classify cases. Confusion counts reveal which error direction changes, while sensitivity, false-alarm rate, d-prime, and criterion distinguish discrimination from response tendency. A single accuracy score hides class-specific misses, false alarms, and class imbalance.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Keep only pass/fail and numeric-score analysis | No new data contract | Cannot distinguish false positives from false negatives in classification tasks |
| Use raw free-form model output as the report input | Minimal fixture changes | Leaks unrelated text into analysis and makes label matching ambiguous |
| **Use explicit reference labels and a string prediction, with one-vs-rest per-class reporting** | Simple, inspectable local input; supports binary and multi-class results | Requires exact label outputs and a log-linear correction for finite d-prime/criterion estimates |
| Add probability/score-based ROC analysis now | Supports threshold sweeps and AUC | Requires calibrated/ordered scores, more assumptions, and a distinct evaluation design |

## Consequences

The Promptfoo adapter reads only `metadata.case_id`, `metadata.actual_label`, run status, and the string at `response.output` for this opt-in workflow. It maps predictions outside the reference-label taxonomy to a missing-prediction marker before creating domain records, so free-form response text does not enter the analysis domain or report. An unrecognized prediction counts as a miss for its reference class and is grouped under a constant `unrecognized` output column; it does not silently become a reference class. Error rows are reported separately and excluded from both sides of a paired comparison.

This supports single-label nominal classification, not multilabel tasks, ordinal classification, probability calibration, ROC/AUC, threshold selection, fairness analysis, or causal claims. Small samples can make class-specific estimates unstable; comparison intervals are based on paired case resampling and must be read with those limits.

## Revisit when

Add probability-based measures when a real consumer supplies class scores and needs threshold analysis. Revisit the correction and interval design if a measurement specialist or an independently checked reference analysis identifies a better fit for the intended task.
