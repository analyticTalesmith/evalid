# DR 0021: Generalizability study for raters and repeated runs

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** roadmap rung 5b (variance decomposition); the generalizability-theory part of US-14

## Decision

`eval-platform generalizability` splits score variance into its sources: real differences between cases, raters or judges, repeated runs of the same rater, and their interactions (a G study). It then projects how reliable the scores would be with other numbers of raters and runs (a D study). It follows Brennan (2001).

### Input: scores CSV

UTF-8, one row per score. A byte-order mark and CRLF line endings are accepted.

| Column | Required | Meaning |
|---|---|---|
| `case_id` | yes | The case scored (the object of measurement). |
| `rater` | yes | Rater or judge ID. |
| `run` | no | Repeated-run or occasion label, e.g. `1`, `2`, `3` for three runs of the same judge. Without the column, every score is one run. |
| `score` | yes | A plain decimal number. A blank cell means "not scored": it is counted, then left out. |
| `dimension` | no | Rubric dimension; `--dimension` picks one when there are several. |

A blank `run` or `dimension` cell, any other column, a second score for the same case, rater, run and dimension, or a non-numeric score is refused with its line number. This is a new file, not the DR-0014 ratings file. A `run` column there would change what agreement, reliability and calibration read, and the labelling tool writes that file.

### Designs supported

Fully crossed random designs, on complete cases only. A case is complete when every rater scored it in every run.

| Raters | Runs | Design |
|---|---|---|
| several | one | cases × raters (p × r) |
| one | several | cases × runs (p × o) |
| several | several | cases × raters × runs (p × r × o) |

- **Refused, with what would make it analysable:**
  - one rater and one run (nothing to generalize over);
  - fewer than 3 complete cases;
  - no variance at all;
  - a confidence level outside (0, 1).
- **Not supported:** nested designs (each case scored by different raters), fixed facets and unbalanced designs. These are ticketed under US-14. The rung 4a `reliability` command covers fixed raters for cases × raters.

### G study

- **Variance components** come from the random-effects ANOVA by expected mean squares (Brennan 2001, ch. 3). With one score per cell, the highest interaction is confounded with residual error, and the report says so.
- **Negative estimates** are reported as estimated and set to 0 wherever they are used, in shares and in the D study (Brennan's convention). The report says so.
- **Intervals:** each component gets an approximate interval by Satterthwaite's method (Brennan 2001, sec. 6.1). Its effective degrees of freedom come from the mean squares the estimate combines; a component gets no interval when its estimate is at or below 0, when it rests on less than one effective degree of freedom, or when the interval would not contain the estimate (a known failure of the method when a small component is the difference of large mean squares).

### D study

For n′ raters and n′ runs, all facets random, averaging over them (Brennan 2004):
- relative error σ²(δ) = σ²(pr)/n′ᵣ + σ²(po)/n′ₒ + σ²(pro)/(n′ᵣn′ₒ);
- absolute error σ²(Δ) = σ²(δ) + σ²(r)/n′ᵣ + σ²(o)/n′ₒ + σ²(ro)/(n′ᵣn′ₒ);
- Eρ² = σ²(p) / (σ²(p) + σ²(δ)) and Φ = σ²(p) / (σ²(p) + σ²(Δ)).

Terms for a facet that is not in the design drop out. The report gives both standard errors of measurement, σ(δ) and σ(Δ), in score units.

- **Grid:** `--d-raters` and `--d-runs` take comma-separated sizes. The default is 1, 2, 3, 5 and 10, plus the observed size.
- **Intervals for Eρ² and Φ:** a seeded parametric bootstrap (`--seed`, `--resamples`, default 1,000). It simulates normal effects from the non-negative estimated components in the observed design, re-estimates, and takes percentiles. This is checked by a coverage simulation.
- **Which rule:** Eρ² is for ranking cases; Φ is for comparing scores with a fixed threshold. The report explains the difference and applies no cutoff.

## Reason

- Judges vary from run to run, and DR-0018 deferred separating repeated runs from rater differences to here. The D study answers the practical question: how many judges or runs to average for scores this precise.
- Every number has a reference check:
  - **Brennan (2004), "Generalizability Theory", Encyclopedia of Social Science Research Methods, SAGE:** from the printed G-study components (p .25, t .06, r .02, pt .15, pr .04, tr .00, ptr .12) with n′ₜ = 3 and n′ᵣ = 2, it prints σ²(Δ) = .12, σ(Δ) = .35, σ²(δ) = .09, σ(δ) = .30, Eρ² = .74 and Φ = .68. The D-study code must reproduce them, with the two facets mapped to raters and runs.
  - **Published ICC values:** in a p × r design with n′ᵣ equal to the observed raters, Eρ² equals ICC(C,k) and Φ equals ICC(A,k); with n′ᵣ = 1 they equal ICC(C,1) and ICC(A,1) (McGraw and Wong 1996). The pingouin wine example and the Shrout and Fleiss data check this through the rung 4a code.
  - **Expected mean squares:** the coefficients must recover known components exactly from Brennan's (2001) table of expected mean squares, written out independently in the test, for all three designs.
  - **statsmodels** `anova_lm` gives the mean squares for p × r × o, with all two-way interactions and the three-way interaction as residual.
  - **SciPy** `chi2.ppf` checks the χ² quantile behind the Satterthwaite intervals; for a component that is a single mean square, the interval is the exact χ² interval.
  - **Simulation:** the components average to their true values (the ANOVA estimators are unbiased), and the bootstrap intervals for Eρ² and Φ cover at roughly the stated rate.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **ANOVA (expected mean squares) on complete cases** | Standard in G theory, exact for balanced data, checkable | Drops incomplete cases |
| REML or mixed models | Handles unbalanced data | No standard-library implementation to check against; ticketed |
| Case bootstrap for intervals | No normality assumption | Biased for some components in G theory (Brennan 2001, ch. 6) |
| A `run` column in the DR-0014 ratings file | One file format | Changes what four other commands and the labelling tool read |

## Consequences

- `eval-platform generalizability --scores FILE [--dimension] [--exclude-rater ...] [--d-raters 1,2,3] [--d-runs 1,2,3] [--confidence] [--resamples] [--seed] [--output reports/generalizability.md]`.
- Ticketed: nested and unbalanced designs (REML), fixed facets, more than two facets (e.g. rubric items), and multivariate G theory.

## Revisit when

A consumer's raters do not all score every case, a facet should be treated as fixed, or a third facet is needed.
