# CARD-US-06 — Evaluate binary and multi-class classifiers (P1)

**Cycle:** [Cycle 00](../cycles/cycle-00-local-evidence-workbench.md)  
**User story and acceptance criteria:** [US-06 in the product stories](../discovery/stories.md#us-06--evaluate-binary-and-multi-class-classifiers-p1)

## Outcome

Deliver the hard-label binary and multi-class classification behavior described by US-06. This card covers confusion counts, class-level signal detection, paired comparisons, and privacy-preserving aggregate reporting as one classification evaluation capability.

## Done when

- Every Given/When/Then scenario in US-06 has an implementation and observable local evidence.
- Tests cover class counts, binary and multi-class summaries, paired comparisons, error exclusion, and invalid or unpaired input handling.
- Reports state the correction, assumptions, support, and limits of d′ and criterion c, and omit prompts and free-form outputs.
- The implementation preserves local-only, zero-incremental-spend boundaries and accepted module seams.

## Current evidence

Verified locally. `tests/test_cycle_zero.py` exercises the Promptfoo classification reader, paired binary report, error-pair exclusion, and report privacy. `tests/test_statistics.py` verifies multi-class confusion counts, one-vs-rest measures, corrected signal-detection outputs, paired comparisons, and reference-label mismatch handling.

Focused verification command: `uv run --offline --no-sync python -m pytest tests/test_cycle_zero.py tests/test_statistics.py -q`.

**Extended 2026-12-15 (DR-0032):** declared binary and multiclass tasks, `classification report` and `classification compare`. `uv run pytest tests/test_classification_task.py tests/test_classification_example.py -q` passes; full suite 1,348 passed. Evidence: [US-06 classification tasks](../../evidence/2026-12-15-us-06-classification-tasks/README.md).
