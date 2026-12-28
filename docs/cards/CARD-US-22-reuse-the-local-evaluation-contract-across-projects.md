# CARD-US-22 — Reuse the local evaluation contract across projects (P1)

**Cycle:** [Cycle 05](../cycles/cycle-05-reusable-observability.md)  
**User story and acceptance criteria:** [US-22 in the product stories](../discovery/stories.md#us-22--reuse-the-local-evaluation-contract-across-projects-p1)

## Outcome

Deliver the single capability described by US-22. Keep this card limited to that story; split any newly discovered independent capability into another story and card.

## Done when

- Every Given/When/Then scenario in US-22 has an implementation and observable local evidence.
- The implementation follows accepted decisions and the local-only, zero-incremental-spend boundary.
- Tests cover each observable behavior, including relevant invalid or missing inputs.
- User-facing output names the measure, design assumptions, uncertainty, and limits required by the story.
- Documentation and module boundaries describe the shipped capability accurately.

## Dependencies and evidence

Review the story's scenario inputs, outputs, and explicit non-claims before implementation. Record unresolved design choices in this card and stop at that choice before adding dependencies, persistent schemas, external services, or public interfaces. Attach commands and results for the focused tests and full relevant local suite when done.
