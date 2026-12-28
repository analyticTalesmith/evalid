# CARD-US-36 — Compare means across multiple independent groups (P1)

**Cycle:** [Cycle 01](../cycles/cycle-01-inferential-foundations.md)  
**User story and acceptance criteria:** [US-36](../discovery/stories.md#us-36--compare-means-across-multiple-independent-groups-p1)

## Outcome

Deliver only the capability described by US-36. The linked story owns the observable Given/When/Then criteria.

## Done when

- Every scenario in US-36 has working behavior and observable local evidence.
- Tests cover each behavior and relevant missing or unsupported designs.
- Results explain assumptions, sample support, uncertainty, and limits stated by the story.
- The capability uses the shared local statistics contracts and does not add a dependency before the open library decision is resolved.

## Dependencies and evidence

Verify the design information required by US-36. Unsupported or underspecified designs must be explained instead of silently analyzed. Record the focused local test command and result here on completion.

**Completed 2026-12-15:** `uv run pytest tests/test_anova.py tests/test_anova_example.py -q` gives 46 passed; full suite 1,277 passed. Evidence: [US-36 evidence](../../evidence/2026-12-15-us-36-anova/README.md).
