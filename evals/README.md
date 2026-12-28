# Eval cases and error-cost profiles

Every case records its evaluation kind and one error-cost profile. The profile communicates which kind of error matters most; it is a stakeholder choice, not a statistical finding. For scored classifiers, `evalid threshold` reads it and proposes a threshold for every profile, marking the declared one ([DR-0010](../docs/decisions/DR-0010-error-cost-profiles-and-threshold-proposals.md), example in [`examples/thresholds/`](../examples/thresholds/README.md)).

| Profile | Priority | Default use |
|---|---|---|
| `must-never-miss` | False negatives are unacceptable; favor recall and route extra flags for review. | Safety or privacy constraints |
| `must-never-falsely-flag` | False positives are unacceptable; protect legitimate cases from being blocked. | Access or correctness gates |
| `balanced` | Consider false negatives and false positives together. | Ordinary exact regression checks |
| `ranked-not-gated` | Report an ordered score without pass/fail. | Preference or subjective quality |

The starter runs an exact check only. It does not claim psychometric reliability, validity, judge calibration, confidence intervals, fairness, or real-world quality. This starter itself supplies deterministic plumbing and profile labels only.

Binary and multi-class classification exports use `metadata.actual_label` and a string `response.output`. See [classification fixtures and their schema](classification/README.md).
