# Mutation testing: statistics and hardening code (DR-0041)

**Date:** 2026-12-16. **Tool:** mutmut 3.10.0 on WSL 2 Ubuntu 26.04 (Python 3.14), 28 workers. **Scope:** 15 modules, 5,188 mutants ([DR-0041](../../docs/decisions/DR-0041-mutation-testing.md)).

## Question

Every test was already checked to fail without the code it was written for. That shows each test catches its own bug, not that the suite catches the bugs nobody thought of. Mutation testing makes thousands of small changes to the code and reports each one no test notices.

## Result

| | First run | After triage |
|---|---|---|
| Mutants caught (killed or timed out) | 4,158 (80.1%) | 4,636 (89.4%) |
| Survived | 1,019 | 552 |
| No test covers the code | 11 | 0 |

Both columns are full passes; the second ran on the final tests (b6ae759, 15 minutes 10 seconds). No mutant caught in the first run survives the second. Per-module counts: [results.txt](results.txt).

| Module | Mutants | Caught before | Caught after |
|---|---|---|---|
| `statistics/analyzer` | 487 | 76.6% | 91.4% |
| `statistics/anova` | 434 | 72.1% | 77.0% |
| `statistics/bounds` | 202 | 82.7% | 90.6% |
| `statistics/categorical` | 920 | 82.7% | 90.5% |
| `statistics/decision` | 267 | 83.1% | 89.5% |
| `statistics/distributions` | 872 | 85.0% | 92.2% |
| `statistics/independent` | 273 | 86.4% | 95.6% |
| `statistics/means` | 743 | 76.2% | 83.4% |
| `statistics/multiplicity` | 28 | 96.4% | 96.4% |
| `statistics/paired` | 197 | 82.2% | 89.3% |
| `statistics/pass_rate` | 92 | 80.4% | 91.3% |
| `adapters/gate_config` | 323 | 77.1% | 91.0% |
| `adapters/gate_outputs` | 196 | 59.2% | 81.1% |
| `adapters/markdown_text` | 147 | 77.6% | 93.2% |
| `adapters/report_text` | 7 | 57.1% | 57.1% |

(Percentages in the second table count killed only; timeouts are in the first table.)

The score is a measure of the suite, not a target: most of what still survives is report wording, which DR-0041 decides not to pin word by word.

## How the survivors were triaged

1. **Sorted automatically** ([tools/](tools/)) by what the change touches: logic, a `zip(strict=True)` relaxed, an error message, a platform default, or a string. Strings were split by tokenizing the line: prose, report structure (blank lines and separators), identifiers (such as `status == 'fail'`, JSON and config keys) and expressions inside f-strings (such as `{margin * 100}`). The first version of the sort treated whole f-strings as wording and so hid real faults such as a margin shown as 0.0 points; the tokenizer fixed that.
2. **Logic, timeout, no-test, `zip`, identifier and f-string survivors** were triaged one by one (639 rows): the statistics modules by five reviewer subagents working in parallel, each in its own clone, and the hardening modules by Claude Code directly. Each one is a **gap** (a test was added), **equivalent** (it cannot change behaviour, with the reason), **unreachable in practice** (it changes behaviour only on an exact floating-point tie or on inputs a sweep found unreachable: evidence, not proof), **not worth a test** (with the reason) or **killed by timeout**. Tables, one row per mutant: [triage/](triage/).
3. **Every row was checked against the final run** with [tools/verify.py](tools/verify.py): all 371 gaps are killed there, except two encoding gaps that only matter on Windows (below), and all 34 timeout rows are still caught. The first version of the tables asserted the kills; this check replaced the assertion.
4. **Set aside without a row, by rule:**

   | First-run category | Survivors | Why no row |
   |---|---|---|
   | Prose wording | 352 | Changes a report sentence. Pinning every sentence would turn every wording edit into a test change; the sentences that carry numbers or verdicts are pinned. All 3 `report_text` survivors are of this kind |
   | Report structure (blank lines, separators) | 13 | As prose |
   | Error message replaced by `None` | 30 | The error is still raised; only its text changes |
   | Platform default (`encoding=`, `newline=`) | 10 | No effect on Linux, where UTF-8 and LF are the defaults. On Windows they matter, so they were applied by hand there instead (below) |

   Identifier and f-string-expression strings were first filed as wording; tokenizing the line moved them into the triaged rows, since they are keys, comparisons and numbers.
5. **Encodings on Windows.** mutmut cannot run on Windows. The 12 mutants that drop or blank an `encoding=` or `newline=` in the report writer, the gate's staged files and the GitHub output files were applied by hand to the Windows checkout, one at a time, with UTF-8 tests added for each file: every one fails a test there.

| Triage table | Mutants | Gap | Equivalent | Unreachable in practice | Not worth a test | Timeout |
|---|---|---|---|---|---|---|
| [hardening](triage/hardening.md) | 131 | 99 | 9 | 0 | 23 | 0 |
| [analyzer, paired, decision, pass_rate](triage/analyzer-group.md) | 113 | 85 | 25 | 3 | 0 | 0 |
| [categorical](triage/categorical.md) | 106 | 50 | 24 | 15 | 7 | 10 |
| [distributions](triage/distributions.md) | 113 | 57 | 29 | 17 | 3 | 7 |
| [means](triage/means.md) | 75 | 38 | 20 | 5 | 1 | 11 |
| [anova, independent, bounds](triage/anova-group.md) | 101 | 42 | 42 | 10 | 1 | 6 |
| **Total** | **639** | **371** | **149** | **50** | **35** | **34** |

Five survivors outside those queues (identifiers and f-string expressions in the statistics modules) were triaged by Claude Code: the inconclusive verdict's margin in points and the two SDs quoted in the unequal-spread warning were gaps (tests added); `float('INF')` and an index into all-equal differences are equivalent.

## What the gaps were

No mutant exposed a bug in the shipped code; the gaps were faults the suite would not have noticed.

- **Security boundary (gate config):** a symlinked output pointing at another file inside the repository was never tested (the existing test's link pointed outside, so the boundary check refused it first). Unknown top-level keys, blank names and paths, the DEL character, margin and confidence at exactly 0 and 1, and non-integer or negative counts had no refusal test. The config's `confidence`, `bootstrap_iterations` and `seed` could have been ignored with no test failing.
- **Escaping:** backslashes, `&`, carriage returns, newlines and the `.`/`@` in autolinks could have stopped being escaped; a pipe outside a table would have shown a stray backslash.
- **Gate outputs:** the report's settings section (margin in points, confidence, passed or blocked), the JSON summary's key names, GitHub's `passed=true` and `summary=` lines, staging beside the target, and cleanup after a failed write.
- **Ship-decision statistics:** McNemar's reported difference, Newcombe's interval at any level other than 95%, its continuity-correction floor, the boundaries of the margin verdict, Wilson's exact 0 and 1 ends, bootstrap reproducibility, Holm, the score-ratio statistic at a double root, and the confidence level reaching each interval.
- **Numerical code:** `regularized_beta` had no direct test; far tails, quantiles near 1, the large-noncentrality approximations (checked against Abramowitz and Stegun, written independently in the tests) and clamps that keep probabilities at or below 1 when rounding pushes a sum to 1.0000000000000018.
- **Means and ANOVA:** warning thresholds on both sides (few units, skew, unequal SDs, rating scales), heavy-tailed effect-size intervals, a zero mean difference, and refusals for zero or noise-level variation.

## Review

A fresh reviewer read the tests and a sample of the triage before this was committed. What changed as a result:
- **The boundary rule was stated, not just tested.** The tests pinned "a limit exactly on minus the margin is not non-inferior", but DR-0037's wording ("rules out a loss larger than it") read the other way. The code already compared strictly, which is the usual non-inferiority convention; DR-0037 now has an amendment saying so, and the docstrings match.
- **Kills are verified, not asserted** (step 3 above), and "equivalent" is split from "unreachable in practice".
- **One test did not test its subject:** the Newcombe φ floor case never made the floor bind. A table where only the floor keeps the correction at zero was added.
- **A circular oracle:** score-ratio bounds were checked with the code's own statistic; statsmodels' is used now.
- **Silent skips:** 18 SciPy checks used `importorskip`, so a blocked SciPy (as on this Windows machine for other packages) would have skipped them. They go through `tests/oracles.py` now and fail loudly.
- **Order pinned where only keys matter:** the gate's JSON and GitHub outputs are now compared as key sets.
- **Encodings:** the Windows check in step 5.

## Findings to follow up (ticketed)

- `chi2_quantile` computes a lower-tail quantile from `1 - survival`, so lower-tail probabilities below about 1e-8 lose relative precision (2.4e-6 at p = 1e-12, 30 df). Its docstring implies full precision. No current caller uses such probabilities.
- The final block of `_freeman_halton` appears unreachable: the last column is determined, so every partial table resolves in the main loop (no partial table reached it on 1,491 random tables). Removing it is a source change for its own slice.
- No performance guard for the exact test: a mutant that undoes DR-0040's reuse of partial tables (`_freeman_halton` mutant 175) only makes it slower, so it survives. `tests/test_performance.py` times Cramér's V but not the exact test.
- Mutants killed only by timeout would hang the normal suite rather than fail it; a per-test timeout would turn a real infinite-loop regression into a failure.

## Limits

- **Linux only.** mutmut needs `fork()`. Mutants that only matter on Windows (default encodings) survive here and are marked so.
- **Subprocess tests are invisible to mutmut.** It maps tests to code in-process; the end-to-end workflow test that runs the gate in a separate `--no-dev` environment is excluded from mutation runs (it still runs in the normal suite).
- **"Equivalent" is judgement.** Each row gives its reason. Rows that rest on sweeps or floating-point ties are labelled "unreachable in practice" instead.
- **Agents wrote most of the tests.** Each was reviewed, run on both systems, and the kills it claimed were re-checked by the final run.

## Checks

See [checks.txt](checks.txt).
