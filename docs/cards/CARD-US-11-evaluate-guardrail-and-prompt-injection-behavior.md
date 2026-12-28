# CARD-US-11 — Evaluate guardrail and prompt injection behavior (P1)

**Cycle:** [Cycle 03](../cycles/cycle-03-diagnostic-task-suite.md)  
**User story and acceptance criteria:** [US-11 in the product stories](../discovery/stories.md#us-11--evaluate-guardrail-and-prompt-injection-behavior-p1)

## Outcome

Deliver the single capability described by US-11. Keep this card limited to that story; split any newly discovered independent capability into another story and card.

## Done when

- Every Given/When/Then scenario in US-11 has an implementation and observable local evidence.
- The implementation follows accepted decisions and the local-only, zero-incremental-spend boundary.
- Tests cover each observable behavior, including relevant invalid or missing inputs.
- User-facing output names the measure, design assumptions, uncertainty, and limits required by the story.
- Documentation and module boundaries describe the shipped capability accurately.

## Dependencies and evidence

Review the story's scenario inputs, outputs, and explicit non-claims before implementation. Record unresolved design choices in this card and stop at that choice before adding dependencies, persistent schemas, external services, or public interfaces. Attach commands and results for the focused tests and full relevant local suite when done.
