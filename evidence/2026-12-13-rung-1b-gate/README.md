# Rung 1b evidence: gate command, reusable workflow, consumer contract (2026-12-13)

**Claim:** A consumer project can commit `eval-gate.toml` (with a required margin) and get a ship/block decision from one command, locally now and through a reusable GitHub workflow later, without copying any statistics code.
**State:** verified locally on Windows (Python 3.14.7, Git Bash for the workflow-script test). **Not run on GitHub:** Actions stay disabled until the repository is public (DR-0004). Linux not exercised.

## Checks

[checks.txt](checks.txt): 217 tests pass; ruff and pyright strict clean. New tests cover:

- Config contract: required margin, unknown keys rejected, BOM tolerated, control characters rejected, outputs that overlap inputs/config/each other rejected.
- Exit codes 0/1/2; on exit 2 no outputs exist (including after a failed write, and stale outputs from an earlier run are removed).
- GitHub hooks: `verdict`, `passed`, report paths in `GITHUB_OUTPUT`; job summary carries no case IDs; line breaks refused.
- Workflow hygiene for every workflow file: `contents: read`, no secrets, SHA-pinned actions, credentials not persisted, inputs reach shell only through `env:`; `platform-ref` required.
- The workflow's own gate step, executed with bash against a synthetic consumer (exit 0 and exit 1).
- US-22: both example consumers give their documented verdicts; a missing `case_id` is rejected; no network connection during a gate run.

## Demonstrations

- [consumer-runs.txt](consumer-runs.txt): `recipe-checks` (80 single-run cases) passes as **improved**; `support-triage` (30 cases x 4 repeats, escalation broken) is blocked as **regressed**, interval [-31.7%, -8.3%]. Report and summary: [support-triage-report.md](support-triage-report.md), [support-triage-summary.json](support-triage-summary.json).
- [rejected-config.txt](rejected-config.txt): a config whose report path is the baseline export is refused with exit 2; before review this overwrote the baseline and exited 0.

## Review

A fresh-eyes reviewer found 11 issues, four reproduced (input overwrite; partial outputs on exit 2; non-ASCII console turning a written verdict into exit 2; unpinned gate code via `platform-ref: main`). All fix-now items fixed with tests; three tickets in the [journal](../../docs/architecture-journal.md). See the [AI review log](../ai-review-log.md).

## Limits

- No GitHub run: artifact upload, job summary rendering and free-tier eligibility are unverified.
- Synthetic consumers only. The first real consumer is blocked: it writes its own report format (not Promptfoo JSON) and 11 fixtures run once, which `plan detectable` shows cannot detect a difference reliably.
- The gate's integrity depends on code review: a pull request can change its own baseline, config or suite.
