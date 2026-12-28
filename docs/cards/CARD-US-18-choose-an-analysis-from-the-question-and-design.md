# CARD-US-18 — Choose an analysis from the question and design (P1)

**Cycle:** [Cycle 01](../cycles/cycle-01-inferential-foundations.md)  
**User story and acceptance criteria:** [US-18](../discovery/stories.md#us-18--choose-an-analysis-from-the-question-and-design-p1)

## Outcome

Deliver the single capability described by US-18. Keep this card limited to that story; split any newly discovered independent capability into another story and card.

## Done when

- Every Given/When/Then scenario in US-18 has an implementation and observable local evidence.
- The implementation follows accepted decisions and the local-only, zero-incremental-spend boundary.
- Tests cover each observable behavior, including relevant invalid or missing inputs.
- User-facing output names the measure, design assumptions, uncertainty, and limits required by the story.
- Documentation and module boundaries describe the shipped capability accurately.

## Dependencies and evidence

Review the story's scenario inputs, outputs, and explicit non-claims before implementation. Record unresolved design choices in this card and stop at that choice before adding dependencies, persistent schemas, external services, or public interfaces. Attach commands and results for the focused tests and full relevant local suite when done.

**Completed 2026-12-15:** `uv run pytest tests/test_guidance.py tests/test_advise_example.py -q` gives 42 passed; full suite 1,319 passed. Evidence: [US-18 evidence](../../evidence/2026-12-15-us-18-advise/README.md).
