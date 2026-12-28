# CARD-US-02 — Understand what the evidence supports (P0)

**Cycle:** [Cycle 00](../cycles/cycle-00-local-evidence-workbench.md)  
**User story and acceptance criteria:** [US-02](../discovery/stories.md#us-02--understand-what-the-evidence-supports-p0)

## Outcome

Report assumptions, denominators, uncertainty, execution errors, and interpretation limits without turning sampling evidence into validity or generalization claims.

## Evidence and completion

Verified locally. `tests/test_cycle_zero.py` checks Wilson intervals in the report, pass/fail/error counts, evaluated coverage, paired exclusions, and the interpretation text. `tests/test_statistics.py` checks Wilson edge and center values. The fixture report explicitly states that these cases may not represent future use and that errors may bias comparisons.

Command: `uv run --offline --no-sync python -m pytest tests/test_cycle_zero.py tests/test_statistics.py -q`.
