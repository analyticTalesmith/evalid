# US-34 evidence: categorical outcomes across independent groups (2026-12-14)

**Claim:** for one categorical outcome per independent unit and a pre-specified set of groups, the platform reports:
- Pearson's χ² test with its statistic, df and p-value;
- the Fisher-Freeman-Halton exact test instead, when expected counts are too sparse for χ² (Cochran's rule), saying why;
- a seeded Monte Carlo estimate of the exact test, labelled as one with its standard error, when exact enumeration is too large;
- counts and the shares of each group with Wilson intervals;
- Cramér's V with an interval;
- adjusted residuals showing where a difference lies.

It refuses repeated units and clustered units until a method that models their dependence is supported. It says a difference was or was not detected, never that groups are the same.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Reference checks

- **Exact test:**
  - **R's documented value:** p 0.78268 on Agresti's job-satisfaction table, where R's `fisher.test` documentation gives 0.7827. That figure is an example comment in the documentation, not printed output.
  - **Brute force:** matches enumeration of every table with the same margins on 40 seeded small tables, to 1e-12 (the reviewer checked 4,000 tables).
  - **2 × 2 tables:** equals the platform's existing two-group Fisher test (US-43).
  - **Transposition:** a transposed table gives the same p.
- **Monte Carlo fallback:** agrees with the exact p-value within 4 standard errors.
- **χ² side:** X², df, p, the expected counts and the adjusted residuals match SciPy `chi2_contingency` and statsmodels `Table.standardized_resids`. No printed χ² worked example was found, and DR-0028 says so.
- **Cramér's V interval:** matches an inversion of `scipy.stats.ncx2`.
- **Simulation:** with no difference, the test rejects at about the nominal rate.

[checks.txt](checks.txt): 1,185 tests pass, 27 of them for this story. ruff and pyright strict are clean.

## Run

On [`examples/categorical/`](../../examples/categorical/README.md) ([run.txt](run.txt)):
- **[tickets-report.md](tickets-report.md):** three prompt variants with 200 tickets each.
  - A difference is detected: χ² 16.06 on 6 df, p 0.014.
  - It is small: V 0.12 [0.08, 0.17].
  - `terse`'s refusals stand out, with an adjusted residual of +3.80 (31 against 12 and 12 refusals).
- **[pilot-report.md](pilot-report.md):** 8 tickets per variant.
  - All expected counts are below 5, so the exact test is used (p 1).
  - V's upper bound of 0.35 is marked as the method's floor, not a confidence bound.

## Review

The reviewer confirmed:
- the exact test against brute force;
- the χ² side and the noncentral χ² CDF against SciPy (to 4e-13);
- the CSV reader;
- the example numbers.

It found:
- **The exact path hung before its fallback.** The work budget counted only expanded nodes, and the bounds pass was not charged at all. On ordinary sparse 5 × 5 tables with about 100 units, the command ran for minutes and gigabytes without ever falling back to Monte Carlo. Fixed: every column split enumerated is charged to one budget of about 3 million, a few seconds of work, and a regression test covers it.
- **V's upper bound was presented as a confidence bound when it is not one.** With χ² in the lower tail of its null distribution, the upper bound is the method's fixed floor at every confidence level, and the pilot README leaned on it. Now:
  - the report marks such a bound as the floor;
  - it says the V interval relies on the χ² approximation whenever the exact test is used;
  - the README is corrected.
- **Wording:**
  - "differs" became "a difference was detected";
  - a Monte Carlo p is called an estimate, and its SE is printed.
- **Design checks:**
  - blank cluster cells silently counted as independent; they are now refused;
  - repeats only among groups left out of the comparison are now ignored;
  - the independence note now distinguishes files that declare clusters from files that don't.
- **Reference wording:** R's 0.7827 is called documented rather than printed, and the tolerance is attributed correctly.
- **Smaller:** the oracle's statsmodels residuals now use `shift_zeros=False`, and a degenerate table is refused.

## Limits

- Independent units only.
- Unordered categories.
- No pairwise post-hoc tests.
- The exact test falls back to Monte Carlo on wide sparse tables.
- The V interval is asymptotic.
- Ticketed: clustered or repeated designs, trend tests, pairwise comparisons, Promptfoo input, faster enumeration and noncentral CDF.
