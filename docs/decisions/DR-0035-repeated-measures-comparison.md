# DR 0035: Comparing conditions on the same cases (repeated measures)

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** gap 1 of [the evaluation-facets map](../research/evaluation-facets.md): three or more models, versions or prompts run on the same cases. Reads the results table of [DR-0034](DR-0034-declared-design-results-table.md).

## Context

"Three vendors and a local model on one suite" is a one-way within-case design: one fixed factor, cases as the random blocks. Today it can only be answered pair by pair, with the multiplicity adjustment done by hand, and `anova` must not be used because it assumes independent groups.

## Decision

```
eval-platform repeated-measures (--data FILE.csv | --promptfoo [LEVEL=]PATH ...)
        --factor NAME --outcome pass-fail|number [--metric NAME] [--file-factor NAME]
        [--reference LEVEL] [--confidence 0.95] [--output reports/repeated-measures.md]
```

One factor with two or more levels. A second `--factor` is the two-factor design ([DR-0036](DR-0036-two-factor-interaction.md)).

### Pass/fail outcomes (one run per case and condition)

| Step | Method | Reference |
|---|---|---|
| Omnibus test | Cochran's Q, χ² with k − 1 df | Cochran (1950); statsmodels `cochrans_q` |
| Effect size | η²_Q = Q / (n(k − 1)) (Serlin, Carr and Marascuilo 1982), from 0 to 1 | |
| Per condition | Pass rate with a Wilson interval | |
| Pairwise | Exact McNemar test and Newcombe paired interval for each pair, p-values Holm-adjusted | as `compare` |

If no case's outcome differs across conditions, Q is undefined: the report says so and makes no test.

### Number outcomes, and pass/fail with runs (share of runs passed)

| Step | Method | Reference |
|---|---|---|
| Omnibus test | One-way repeated-measures ANOVA. F with (k − 1, (k − 1)(n − 1)) df, reported with the Greenhouse-Geisser correction as the primary p-value; the uncorrected and Huynh-Feldt p-values beside it | Greenhouse and Geisser (1959); Huynh and Feldt (1976), as R's `car`/`rstatix` and SPSS report |
| Effect size | Generalized η² (Olejnik and Algina 2003; Bakeman 2005), as `ez` and `rstatix` report; partial η² beside it | |
| Rank-based companion | Friedman test with the tie correction, and Kendall's W | Friedman (1937); SciPy `friedmanchisquare` |
| Per condition | Mean with a t interval, and median | |
| Pairwise | Paired t-test, mean difference and interval for each pair, p-values Holm-adjusted | as `means --design paired` |

- **Why Greenhouse-Geisser by default:** repeated-measures F assumes sphericity (equal variances of all pairwise differences). That assumption is rarely checkable with the sample sizes evaluations have, and Mauchly's test has low power. Correcting by the Greenhouse-Geisser ε is the conservative standard; ε = 1 means no correction was needed. Mauchly's test is not reported.
- **Why Friedman beside it:** latency and cost are skewed, and the F test's normality assumption may not hold. The two tests can disagree; the report shows both and says which assumption each makes.

### Pairwise family

- With `--reference LEVEL`: each other level against the reference, k − 1 comparisons. This is planned when the reference was chosen before the run (for example, the current production model).
- Without it: all k(k − 1)/2 pairs.
- Either way, the p-values are Holm-adjusted across the family. The intervals are not adjusted, and the report says so.

## Alternatives rejected

- **A linear mixed model** (case as a random intercept): it handles incomplete data and generalises to more factors, but needs iterative REML, which the standard library cannot reasonably provide. With complete data and one factor, the Greenhouse-Geisser-corrected ANOVA is the standard equivalent.
- **Multivariate (Hotelling's T²) approach:** valid without sphericity, but it needs n > k cases and has less power at the sizes evaluations use. Ticketed.
- **A GLMM (logistic, case random effect) for pass/fail:** same limitation as the mixed model. Cochran's Q is the standard conditional test for complete binary blocks; its p-value here is the large-sample χ² approximation, not exact.
- **Pairwise tests only:** no omnibus test, and the adjustment is left to the reader.

## Limits

- Complete cases only (DR-0034).
- Pass/fail with runs is analysed as shares; Cochran's Q needs one binary outcome per cell.
- The pairwise intervals are not simultaneous.
- **Checks:**
  - No printed worked example with complete raw data and a printed Greenhouse-Geisser ε was available (the rstatix `selfesteem` lesson prints only 6 of its 10 rows). The F, df, p, ε and effect sizes are checked against statsmodels `AnovaRM` and an independent NumPy implementation.
  - The Huynh-Feldt formula is checked against the ε pair rstatix prints for `selfesteem` (GG 0.69 gives HF 0.774 at n = 10). With one group, Lecoutre's correction (N − g + 1) equals the original form, so this check cannot tell them apart; it confirms the formula as used. When n − 1 ≤ (k − 1)ε, HF is undefined and the GG ε is used.
  - Cochran's Q and Friedman are checked against statsmodels and SciPy.

- **Small samples:** Cochran's Q and Friedman's test use their χ² approximations, which are poor when few cases are informative (cases whose outcome varies across levels; Tate and Brown 1970). No warning or exact permutation p-value is given yet (ticketed).
- **Degenerate pairs:** when every case differs by the same amount between two levels, the paired t-test is undefined. The pair is reported with no p-value, and counts as p = 1 in the Holm family. An omnibus F with no error variance is likewise reported as no test.
