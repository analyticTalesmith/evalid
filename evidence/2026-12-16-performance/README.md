# Evidence: performance for a local release (2026-12-16)

**Claim:** the same answers, sooner. Cramér's V's interval, the exact test and startup are faster, with results unchanged, and reports have the same bytes on every OS ([DR-0040](../../docs/decisions/DR-0040-local-release-performance.md); findings M8, S1, S3 and S7 of the [local release audit](../../docs/quality/2026-12-15-local-release-audit.md)).

**State:** verified locally on Windows.

## Before and after

[benchmarks.txt](benchmarks.txt) runs the same scripts against the commit before this slice and against this one, on the same machine:
- **V's interval:** at X² = 100,000 it takes 0.10 s instead of 25.2 s. The interval is identical to every printed digit at each size.
- **Exact test:** 1.3 to 2.5 times faster, with identical p-values. The 5 × 5 table that exhausts the budget still falls back, after 3.9 s instead of 5.4 s.
- **Importing the CLI:** 117 ms instead of 323 ms.

## Results unchanged

- **The CDF** matches SciPy's `ncx2.cdf` to 1e-10 on the test grid. The reviewer's sweep found it within 5e-10 up to a noncentrality of 1e6, and within 1.5e-12 of the old series.
- **The exact test** needs the same least budget for each table, so the same tables fall back. A test pins two of them. The reviewer compared 3,591 random table and budget pairs and found no difference.
- **V's interval** was bit-identical to the old version in 216 cases the reviewer compared.

## Checks

- [checks.txt](checks.txt): the suite, ruff and pyright strict. `tests/test_performance.py` holds this slice's tests. The ones for new behaviour fail against the previous commit's code; the ones that pin unchanged results pass there, as intended.
- [smoke.txt](smoke.txt): the wheel smoke test still passes with the lazy imports.

The three test files that import Hypothesis are left out, because this machine's Application Control policy blocks its compiled module; see the [packaging evidence](../2026-12-16-packaging/README.md).
