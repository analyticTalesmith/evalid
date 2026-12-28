# CARD-US-04 — Add statistical methods without rewiring the application (P1)

**Cycle:** [Cycle 00](../cycles/cycle-00-local-evidence-workbench.md)  
**User story and acceptance criteria:** [US-04](../discovery/stories.md#us-04--add-statistical-methods-without-rewiring-the-application-p1)

## Outcome

Keep readers, analyzers, and report writers replaceable through typed application ports and composition.

## Evidence and completion

Verified locally. `tests/test_cycle_zero.py` exercises `ComparisonService` with injected reader, analyzer, and writer implementations, and checks that the statistics package imports no runtime adapters, Promptfoo, filesystem, or Markdown-report module. The actual local fixture compare command also traverses the production composition root and writes an aggregate report.

Command: `uv run --offline --no-sync python -m pytest tests/test_cycle_zero.py -q`.
