# CARD-US-03 — Run the starter evaluation without paid services (P0)

**Cycle:** [Cycle 00](../cycles/cycle-00-local-evidence-workbench.md)  
**User story and acceptance criteria:** [US-03](../discovery/stories.md#us-03--run-the-starter-evaluation-without-paid-services-p0)

## Outcome

Run the deterministic Promptfoo fixtures locally and fail with setup guidance when local tools are missing.

## Evidence and completion

Verified locally. The actual documented `evalid run` command passed both fixture cases with zero failures or provider errors. Tests cover missing Node.js, missing Promptfoo, and the runner's offline/no-sync environment. The nested provider command and runner both force offline execution; no API key or hosted provider is configured.

Command: `uv run --offline --no-sync evalid run` (2 passed).
