# DR 0040: Performance for a local release

- **Status:** accepted
- **Date:** 2026-12-16
- **Applies to:** the performance slice of the [local release audit](../quality/2026-12-15-local-release-audit.md) (M8, S1, S3, S7). Amends how DR-0028 computes Cramér's V's interval and runs the exact test, without changing their results.

## Context

The audit measured four costs a user would notice:
- **Cramér's V's interval** summed the whole Poisson series of the noncentral χ² for each of about 84 bisection steps: 0.31 s at X² = 1,000, 2.4 s at 10,000 and 21 s at 100,000.
- **Every command,** `--help` included, spent about 310 ms importing 143 modules, because the composition root imported every adapter, service and analyzer up front. The previous slice's `--version` added another 50 ms (`importlib.metadata`).
- **The Fisher-Freeman-Halton exact test** spent about 5 s exhausting its work budget before falling back to Monte Carlo.
- **Reports** came out with CRLF line endings on Windows and LF on Linux, and the console escaped every non-ASCII character, even on terminals that can show it.

## Decision

- **The noncentral χ² CDF is summed outward from the Poisson mode** with the incomplete-gamma recurrence P(a + 1, z) = P(a, z) − zᵃe⁻ᶻ/Γ(a + 1), as the noncentral F and t already are. Its work grows with the square root of the noncentrality. It agrees with the full series it replaces to about 1e-12, and with SciPy to about 5e-10 for noncentralities up to 1e6 (the central χ² at large degrees of freedom limits that), and the intervals are bit-identical to before.
- **Commands import what they use.** Each composition factory imports its own adapters, service and analyzer; `cli.py` imports the Promptfoo runner, gate config reader and advice renderer inside the commands that need them, and reads the version only for `--version`. Only `composition.py` still chooses adapters. A test checks that importing the CLI loads no adapter or service, and that `compare` loads exactly its reader, its report writer and their two text helpers.
- **The exact test lists each state's splits once per layer** and reuses the list for every partial table that reaches that state, and caches column values. Each reuse still counts toward the work budget as if the splits had been enumerated again, so exactly the same tables get the exact test and the same p-values; a test pins the least budget two tables need. Memory stays as before; caching every state's splits for the whole run was tried and rejected (486 MB against 2 MB).
- **Reports are written with LF on every OS** through one `write_report` helper. A test checks that no report writer writes files directly.
- **The console escapes only what the stream can't encode.** A UTF-8 terminal shows ρ² as it is; cp1252 shows ² but escapes ρ. All command output goes through `_say`.

## Reason

- **The same answers:** each change keeps the results identical, so no statistical decision or published example moves.
- **Proportionate:** the costs fixed are the ones the audit measured, with tests that would catch a regression of the same size.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Mode-outward series, lazy imports, reuse within a layer (chosen)** | Same results; an interval over 200× faster; startup about a third | More import lines in the composition root |
| A normal approximation for large noncentrality, as the noncentral F uses | Constant time | An approximation error where the exact series is already fast enough |
| Lower the exact test's budget | Falls back sooner | Changes which tables get the exact test, a statistical change |
| Cache every state's splits for the whole run | About as fast | 486 MB peak on a 5 × 5 table |
| Split `cli.py` into parser and handler modules | Faster still for `--help` | A large move that belongs to the planned CLI split |

## Consequences

Measured on the development machine; the full runs are in [the evidence](../../evidence/2026-12-16-performance/benchmarks.txt).

| Measure | Before | After |
|---|---|---|
| V's interval at X² = 100,000 | 25.2 s | 0.10 s |
| V's interval at X² = 10,000 | 2.7 s | 0.03 s |
| Importing the CLI | 323 ms | 117 ms |
| Exact test, 4 × 4 table of 96 units | 4.1 s | 1.6 s |
| Exact test before falling back, 5 × 5 of 125 units | 5.4 s | 3.9 s |

Timing tests use bounds several times the measured time, so they catch an order-of-magnitude regression without failing on a slow machine.

## Revisit when

A command's startup matters more than its analysis (for example, many calls in a loop), or tables routinely exceed the exact test's budget.
