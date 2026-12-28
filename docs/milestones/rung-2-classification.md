# Rung 2 card — Local classification signal-detection analysis

**Story:** [US-06 — Evaluate binary and multi-class classifiers](../discovery/stories.md#us-06--evaluate-binary-and-multi-class-classifiers-p1)

**Decision:** [DR-0002 — Classification metrics and label contract](../decisions/DR-0002-classification-metrics-and-label-contract.md)

**State:** Complete locally; synthetic binary and three-class comparison reports generated.

**As a builder evaluating a classifier, I need** to compare predicted labels with reference labels and inspect per-class confusion counts and signal-detection measures, **in order to** understand misses, false alarms, discrimination, and response bias for ML and LLM classification workflows.

## Acceptance

```gherkin
Scenario: Compare binary classification runs
  Given baseline and candidate Promptfoo exports with stable case IDs, matching reference labels, and string predictions
  When I compare the runs locally
  Then I see a 2x2 confusion matrix for each run using the same non-error case pairs
  And I see true-positive, false-positive, true-negative, and false-negative counts
  And I see sensitivity, false-alarm rate, specificity, precision, d-prime, and criterion c
  And I see paired-bootstrap intervals for candidate-minus-baseline sensitivity and false-alarm-rate differences when each class stratum has enough pairs

Scenario: Compare multi-class predictions
  Given three or more reference labels in paired exports
  When I compare the runs locally
  Then I see the full confusion matrix and per-class one-vs-rest counts and metrics
  And prediction-only labels appear as output columns without being treated as reference classes
  And the report explains that per-class d-prime and criterion do not provide one omnibus multi-class estimate

Scenario: Reject ambiguous data
  Given a missing label, non-string prediction, duplicate case ID, changed reference label, or unpaired case set
  When I compare the runs
  Then analysis stops with an actionable validation message

Scenario: Separate execution errors
  Given a case has a provider or execution error in either run
  When I compare classification metrics
  Then that case is excluded from both runs' paired metric denominators
  And the report counts the excluded pair separately

Scenario: Keep the result local and aggregate
  Given the Promptfoo export contains private prompts and free-form model output
  When I analyze it
  Then the domain and report contain only case IDs, reference labels, predicted labels, aggregate counts, and statistics
  And no prompt text or unrelated response content is written to the report
```

## Scope

- Add a classification-specific domain contract, Promptfoo reader, pure statistics module, analyzer port, Markdown writer, and CLI composition path.
- Use reference labels from `testCase.metadata.actual_label`; use only the trimmed string at `response.output` as the prediction.
- Include paired candidate-minus-baseline bootstrap intervals for sensitivity and false-alarm-rate differences by class.
- Apply and disclose the log-linear 0.5-cell correction only for d-prime and criterion c; report observed confusion counts and rates without correction.

## Out of scope

Multilabel and ordinal classification, probability scores, ROC/AUC, threshold selection, calibration, fairness analysis, hosted execution, and automatically declaring a winner.
