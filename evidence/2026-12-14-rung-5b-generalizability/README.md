# Rung 5b evidence: generalizability study (2026-12-14)

**Claim:** A builder who has scores from several raters, or from repeated runs of the same judge, can see how much of the score variance comes from real differences between cases and how much from raters, runs and their interactions. They can also see how reliable averaged scores would be with other numbers of raters and runs. Each projection gives one coefficient for ranking cases (Eρ²) and one for comparing with a fixed threshold (Φ), each with an interval. The platform makes no model calls.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 929 tests pass, 75 of them for this slice. ruff and pyright strict are clean.

| Check | Reference | Tolerance |
|---|---|---|
| D-study error variances and coefficients | Brennan (2004), "Generalizability Theory", *Encyclopedia of Social Science Research Methods*, SAGE: printed components p × t × r; with n′ₜ = 3 and n′ᵣ = 2 it prints σ²(Δ) .12, σ(Δ) .35, σ²(δ) .09, σ(δ) .30, Eρ² .74, Φ .68 | printed decimals |
| Cases × raters coefficients | ICC(C,k), ICC(A,k), ICC(C,1), ICC(A,1) from the rung 4a code on the Shrout–Fleiss and wine data; pingouin's printed wine ICCs (0.915, 0.914) | 1e-12; 3 printed decimals |
| Mean squares for cases × raters × runs | statsmodels `anova_lm`, all two-way interactions, three designs | 1e-9 relative |
| Variance components from mean squares | Brennan's (2001) expected-mean-square table, written out independently in the test, recovers known components exactly; one- and two-facet designs | 1e-12 |
| χ² quantile behind the Satterthwaite intervals | SciPy `chi2.ppf`, 25 points; underflow to 0 at df 0.001 and 0.01 | 1e-8 relative |
| Residual interval | exact χ² interval, SciPy | 1e-8 relative |
| Unbiased components | 400 simulated data sets | 0.035 |
| Bootstrap interval coverage | simulation for cases × raters × runs, cases × raters and cases × runs | 84–99% at a nominal 95% |

There is no published source printing both raw data and variance components that could be reached: the R `gtheory` package, which ships Brennan's data, was removed from CRAN in 2025. The path from raw data to components is checked by statsmodels plus the expected-mean-square table. The path from components to coefficients is checked against Brennan's printed numbers.

## Run

On [`examples/generalizability/`](../../examples/generalizability/README.md): two judges score 50 answers three times each ([run.txt](run.txt), [generalizability-report.md](generalizability-report.md)).

| Raters | Runs | Eρ² (95%) | Φ (95%) |
|---:|---:|---|---|
| 1 | 3 | 0.686 [0.518, 0.792] | 0.624 [0.377, 0.772] |
| 3 | 1 | 0.605 [0.421, 0.734] | 0.587 [0.394, 0.715] |
| 2 (as scored) | 3 | 0.764 [0.609, 0.850] | 0.724 [0.496, 0.834] |

- **Run-to-run noise is the largest error.** Case × run is 0.80, against 0.31 for case × rater. So averaging runs helps more than adding judges, though the intervals overlap.
- **The judges' levels differ** (raters 0.24), so Φ is below Eρ².
- **Few judges, wide intervals.** With two judges the rater component's interval is very wide, and the report says why.

## Review

The reviewer confirmed:
- the expected-mean-square coefficients for all three designs;
- the Satterthwaite formula;
- the D-study formulas and clamping;
- the bootstrap model, by its own coverage runs.

Fixed:
- **Satterthwaite intervals could exclude their own estimate.** When a small component is the difference of large mean squares, the effective df falls towards 0. The report could then print `[0.0462, 6.6e+295]` beside an estimate of 0.0087. Below one effective degree of freedom, or when the interval misses the estimate, it now prints no interval. The χ² quantile now returns 0 on underflow instead of 1e-300.
- **The three-facet coefficients were only checked by simulation.** Dropping a term from σ²(p), σ²(r) or σ²(o) passed every test. An exact expected-mean-square check now fails on that mutation; this was confirmed by running the mutation.
- **Coverage was simulated for one design only.** Cases × raters and cases × runs are now covered too.
- **A blank dimension on some rows** made those rows impossible to select. It is now refused with its line number.
- **The report showed an invented run label "1"** when the file had no run column. It now says there is no run column.

Not changed: there is no cap on `--d-raters` and `--d-runs` list lengths. Normal sizes run in seconds.

## Limits

- Fully crossed random designs on complete cases only; incomplete cases are dropped and counted.
- With one score per cell, the highest interaction is confounded with residual error.
- The coefficient intervals assume normal effects.
- Two facets at most: raters and runs.
