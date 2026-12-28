# Rung 2f evidence: meal-planner example and the gate on a deliberately bad change (2026-12-14)

**Claim:** The gate blocks a deliberately bad change to a meal planner. The change drops the "never include cacao" rule while making plans visibly better, and the gate catches it on the must-never-miss constraint cases. The same evidence shows that a gate pooling every kind into one pass rate would let the change through.

**State:** verified locally on Windows. Synthetic recorded replies; real Promptfoo 0.127 runs (`echo` provider, telemetry off). Linux not exercised.

## Checks

[checks.txt](checks.txt): 454 tests pass; ruff and pyright strict are clean. `tests/test_meal_planner_example.py` checks every verdict and exit code below. It also checks:
- the violation counts in the exports;
- the kind declarations;
- that every export replays `cases.yaml` exactly and fails exactly the cases its rule should;
- that the exports contain no local paths.

## Gate runs

[gate-runs.txt](gate-runs.txt), with the [blocked report](bad-change-gate-report.md) and the [pooled report that passes](bad-change-pooled-report.md):

| Gate | Change | Verdict | Exit |
|---|---|---|---:|
| Constraint, 200 cases | bad | regressed: 12 cacao plans, -6.0% [-10.2%, -2.8%], exact McNemar p = 0.00049 | 1 |
| Quality, 120 cases | bad | improved, +16.7% [+9.1%, +24.6%] | 0 |
| Pooled, 320 cases (same 2-point margin) | bad | **non_inferior** (+2.5% [-1.3%, +6.4%]) | **0** |
| Constraint, 200 cases | fixed | non_inferior (interval ±1.9%) | 0 |
| Quality, 120 cases | fixed | improved | 0 |

`kinds check` on the pooled export warns that the run mixes kinds.

## What it shows

- **Per-kind gate:** gating the constraint cases on their own catches the regression. Gating them pooled hides it, because 22 servings fixes outweigh 12 cacao violations and 2 broken servings cases (net +8 of 320) in one pass rate. This is the concrete case for the high-value per-kind gate ticket in the [journal](../../docs/architecture-journal.md).
- **Case count:** at a 2-point margin, a perfect change passes only with enough cases. With no discordant pairs, the interval's lower end is -1.9% at 200 cases and -4.6% at 80 cases, both computed with the platform's Newcombe interval.

## Limits

- The replies are written to simulate three prompt versions; no model produced them.
- The exports were re-serialized without indentation, and `basePath` is redacted.
- The gate tests a margin on the pass-rate difference, not "no new violations".
- 200 clean cases still allow a violation rate of up to 1.5% (95%, exact one-sided).
- The cacao check is a keyword list; it catches these violations only because the recorded replies use those words.
- In [gate-runs.txt](gate-runs.txt), the `Report: <path>` lines were removed because they hold local paths.
