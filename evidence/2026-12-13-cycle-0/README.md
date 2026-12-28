# Cycle 0 evidence — 2026-12-13

**Claim:** Cycle 0 (local evidence workbench: US-01–04, US-06) works locally with no API key, hosted service or spend.
**State:** verified locally on one Windows machine. Linux not yet exercised (no CI runs; Actions stay off until the maintainer decides to go public).

## What was run

| Check | Command | Result | File |
|---|---|---|---|
| Unit and story tests | `uv run --offline pytest -q` | 32 passed | [checks.txt](checks.txt) |
| Lint and format | `uv run --offline ruff check .` / `ruff format --check .` | clean | [checks.txt](checks.txt) |
| Types (strict) | `uv run --offline pyright` | 0 errors | [checks.txt](checks.txt) |
| Deterministic suite | `uv run --offline eval-platform run` | 2/2 passed, 0 errors | [deterministic-run.txt](deterministic-run.txt) |
| Paired comparison snapshot | `eval-platform compare` on `evals/fixtures/{baseline,candidate}.json` | report written | [comparison-report.md](comparison-report.md) |
| Classification snapshots | `eval-platform compare-classification` on the binary and multiclass fixtures | reports written | [binary](classification-binary-report.md), [multiclass](classification-multiclass-report.md) |

Environment: Windows 11, uv 0.12.5, Python 3.14.7, Node 26.14.0, Promptfoo 0.127.0 (pinned by `package-lock.json`), ruff 0.17.7, pyright 1.1.414. Machine paths are redacted to `<repo>`.

## Metric snapshot (synthetic fixtures, n = 12 paired cases)

| Measure | Baseline | Candidate | Difference (95% CI) |
|---|---|---|---|
| Pass rate (Wilson 95%) | 66.7% [39.1, 86.2] | 75.0% [46.8, 91.1] | +8.3 pp, paired bootstrap [−16.7, +33.3]; exact McNemar p = 1 (1 vs 2 discordant) |
| Mean score | — | — | +0.046, paired bootstrap [−0.092, +0.183] |

The 8/12 Wilson interval matches the closed-form value [0.3906, 0.8619]. The fixtures are synthetic and say nothing about any real system; the snapshot shows the report shape and that an under-powered comparison is reported as uncertain rather than as a win.

## Limits

- Wilson, McNemar and bootstrap are checked by unit tests (edge cases, alignment, repeatability), not yet against a published worked-example table per method. That cross-check is part of rung 1 completion.
- No real consumer suite has been run yet.

Links: [cycle 0 plan](../../docs/cycles/cycle-00-local-evidence-workbench.md), [ADR-0001](../../docs/decisions/ADR-0001-modular-monolith-and-dependency-injection.md), [DR-0002](../../docs/decisions/DR-0002-classification-metrics-and-label-contract.md).
