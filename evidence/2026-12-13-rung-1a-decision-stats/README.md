# Rung 1a evidence — decision statistics (2026-12-13)

**Claim:** A builder can get a ship/block verdict from a paired comparison with a predeclared margin, plan how many cases a study needs, analyse repeated runs without false precision, bound an unseen failure rate, and see which cases and tags changed. All local, $0.
**State:** verified locally on Windows (Python 3.14.7). Linux not exercised (Actions off).

## Checks

[checks.txt](checks.txt): 176 tests pass; ruff and pyright strict clean.

| Method | Verified against | Tolerance |
|---|---|---|
| Wilson interval | statsmodels `proportion_confint(method="wilson")`, 36 cases | 1e-9 |
| Exact McNemar | statsmodels `mcnemar(exact=True)`, 7 tables | 1e-9 |
| Newcombe paired interval (method 10) | Newcombe (1998) Table II example (a), 0.0569 to 0.3404 (values recalled; confirm against the paper); plain transcription incl. phi correction; Monte Carlo coverage 93–97.5% | 5e-5 / 1e-12 |
| Clopper-Pearson upper bound | SciPy `beta.ppf`, n up to 20,000 | 1e-7 to 1e-9 |
| Connor (1987) sample size | formula with SciPy normal quantiles; simulated power of the tool's own verdict 72–92% | exact / Monte Carlo |
| Paired bootstrap | normal-interval convergence at n = 400 | 10% of half-width |
| Cluster resampling | correlated repeats give an interval over 1.5x the naive one | property |

## Demonstrations

- [plan-examples.txt](plan-examples.txt): 59 zero-failure cases bound a failure rate at 5%; a 12-case suite with 30% discordance has **no** reliably detectable difference; 200 cases detect about 8.8 points.
- [gate-demo.txt](gate-demo.txt) and [gate-blocked-report.md](gate-blocked-report.md): a synthetic candidate that breaks a quarter of the `allergen` cases (60 cases, margin 5 points). Verdict **inconclusive**: interval [-15.4%, +0.9%] cannot rule out a decline beyond the margin, so `--gate` exits 1 and blocks. The drill-down puts `allergen` first (80% -> 53%). At this size the tool does not claim a proven regression; it refuses to call the change safe.

## Review

A fresh-eyes reviewer subagent found 10 issues, including two high-severity bugs (repeated-run verdicts from 2–3 cases; overflow on large suites). All fix-now items were fixed with tests; deferred items are open questions in the [journal](../../docs/architecture-journal.md). See the [AI review log](../ai-review-log.md).

## Limits

- Synthetic fixtures only; no real consumer suite yet.
- Repeated-run verdicts use a percentile cluster bootstrap: about 93% coverage at 20 cases in the reviewer's simulation; no verdict below 20 cases.
- The paired non-inferiority plan can undershoot power at discordance under about 5%.
