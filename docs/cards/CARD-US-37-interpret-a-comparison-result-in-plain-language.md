# CARD-US-37 — Interpret a comparison result in plain language (P1)

**Cycle:** [Cycle 01](../cycles/cycle-01-inferential-foundations.md)  
**User story and acceptance criteria:** [US-37](../discovery/stories.md#us-37--interpret-a-comparison-result-in-plain-language-p1)

## Outcome

Deliver only the capability described by US-37. The linked story owns the observable Given/When/Then criteria.

## Current evidence

Partial. The paired comparison report now states the observed pass-rate direction, whether the interval contains no change, the aligned sample and excluded error pairs, and the absence of a practical decision margin. It does not yet accept a predeclared margin or explain the result for the other supported analysis types.

## Done when

- Every scenario in US-37 has working behavior and observable local evidence.
- Tests cover each behavior and relevant missing or unsupported designs.
- Results explain assumptions, sample support, uncertainty, and limits stated by the story.
- The capability uses the shared local statistics contracts and does not add a dependency before the open library decision is resolved.

## Dependencies and evidence

Verify the design information required by US-37. Unsupported or underspecified designs must be explained instead of silently analyzed. Record the focused local test command and result here on completion.
