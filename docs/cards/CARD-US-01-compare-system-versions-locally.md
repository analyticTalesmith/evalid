# CARD-US-01 — Compare system versions locally (P0)

**Cycle:** [Cycle 00](../cycles/cycle-00-local-evidence-workbench.md)  
**User story and acceptance criteria:** [US-01](../discovery/stories.md#us-01--compare-system-versions-locally-p0)

## Outcome

Compare baseline and candidate export outcomes and numeric scores for the same named cases, locally.

## Evidence and completion

Verified locally. `tests/test_cycle_zero.py` covers export reading, paired score and pass-rate reporting, exclusion of errored pairs, report privacy, and service composition. `tests/test_statistics.py` covers Wilson intervals, exact McNemar, deterministic paired bootstrap, mismatched case IDs, and duplicate case IDs. The documented fixture compare command also produced a local report with 12 aligned cases.

Commands: `uv run --offline --no-sync python -m pytest tests/test_cycle_zero.py tests/test_statistics.py -q`; `uv run --offline --no-sync evalid compare --baseline evals/fixtures/baseline.json --candidate evals/fixtures/candidate.json --output evals/runs/comparison.md`.
