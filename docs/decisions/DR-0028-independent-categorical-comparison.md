# DR 0028: Comparing categorical outcomes across independent groups

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** US-34 (roadmap cycle 1). Generalises the two-group pass-rate comparisons of US-43 (Fisher exact for 2 × 2, Newcombe interval) to any number of groups and outcome categories.

## Decision

`eval-platform categorical --data FILE --group A --group B [--group ...] [--confidence 0.95] [--output reports/categorical.md]`

### Input

A CSV file with the columns `unit_id`, `group` and `outcome`, plus an optional `cluster` column. Each row is one sampling unit.

**Pre-specified comparison:** `--group` must be given at least twice. It names the groups being compared, in the order they appear in the report. Rows in other groups are counted and left out.

**Independence is declared, not assumed.** The run is refused when:
- a `unit_id` that occurs in a compared group appears more than once (repeated observations of one unit; repeats only among groups left out of the comparison are ignored);
- a `cluster` column is present and any cluster holds more than one compared unit (clustered observations);
- a `cluster` column is present but a cell in it is blank (a half-filled column is more likely a data error than a declaration of independence).

When the file declares no clusters, the report says that units sharing a source cannot be detected.

The message says that these designs need a method that models the dependence. Such methods are ticketed.

**Other refusals:**
- a named group has no units;
- fewer than 2 outcome categories occur among the compared groups.

An outcome category that occurs only in groups left out of the comparison is not a column.

### Test

**Pearson's χ² test of independence**, without continuity correction:
- groups × outcomes;
- df = (r − 1)(c − 1);
- the p-value comes from the χ² distribution.

**When the χ² approximation is unreliable, an exact alternative is used instead.** The approximation counts as unreliable when any expected count is below 1, or more than 20% of expected counts are below 5 (Cochran 1954).

The exact alternative is the **Fisher-Freeman-Halton test**:
- **p-value:** the probability, given the margins, of tables no more probable than the one observed, with a relative tolerance of 1e-7. That tolerance is the one R's `fisher.test` uses for 2 × 2 tables, and the one the US-43 Fisher test uses. R's r × c path (FEXACT) has its own internal tolerance; the difference is negligible.
- **Computation:** exact enumeration, column by column, over states of remaining row totals. Each subtree is either:
  - added whole, when every completion is no more probable than the observed table (using the closed-form total of the remaining tables);
  - pruned, when no completion is;
  - expanded, otherwise.

  The bounds are the exact largest and smallest probabilities of the remaining columns.
- **Fallback:** if a work budget runs out first, the p-value is a seeded Monte Carlo estimate. The budget counts every column split enumerated, in the bounds and the main pass alike: 3 million, a few seconds of work. The Job satisfaction table needs about 1.3 million. (The first version counted only expanded nodes and did not charge the bounds pass. A sparse 5 × 5 table with 100 units then ran for minutes and gigabytes without falling back; review found this.) Outcome labels are permuted across units, 20,000 times, with p = (1 + hits) / (1 + B), as in R's `simulate.p.value`. The report labels it as an estimate and gives its Monte Carlo standard error.

The report gives:
- the statistic, df and p-value;
- the counts, and the number and share of expected counts below 5.

It also says which test was used, and why.

### Effect estimate and uncertainty

- **Cramér's V** = √(X² / (n (k − 1))), with k = min(r, c).
- **Its interval** inverts the noncentral χ² distribution for the noncentrality λ, giving V = √((λ + df) / (n (k − 1))), as in `confintr::ci_cramersv` (Smithson 2003). When the lower bound for λ is 0, the lower bound for V is 0.
  - When X² is in the lower tail of its null distribution (below its α/2 quantile, including X² = 0), no λ solves the upper equation. The upper bound is then the method's floor, √(df / (n (k − 1))), at every confidence level. The report says so instead of calling it a confidence bound.
  - When the exact or Monte Carlo test is used, the report adds that the V interval relies on the χ² approximation, which those sparse counts make rough.
- **Each group's outcome shares**, with Wilson intervals and denominators.
- **Adjusted standardised residuals** (Agresti 2007, section 2.4.5), (O − E) / √(E (1 − rᵢ/n)(1 − cⱼ/n)), to show which cells drive a difference. They are labelled as descriptive, not as tests: no multiplicity adjustment is applied to them.

### No verdict beyond the test

The report says that a difference was or was not detected at the chosen level, never that the groups are the same. A Monte Carlo p-value is called an estimate, and its standard error is printed.

**Warnings:**
- fewer than 5 units in any compared group;
- the Monte Carlo fallback was used.

## Reason

- **Reference checks:**
  - **SciPy:**
    - `scipy.stats.chi2_contingency(correction=False)` for X², df, p and the expected counts;
    - `scipy.stats.ncx2` for the noncentrality interval.
  - **statsmodels** `Table.standardized_resids` for the adjusted residuals.
  - **R's documented Fisher result:** the `fisher.test` documentation's example comment gives p = 0.7827 for Agresti's (2002, p. 57) job-satisfaction table. That is a comment in the documentation, not printed test output.
  - **Brute-force enumeration** of every table with the same margins, on 40 seeded small tables (2 × 2 to 3 × 4, including zero rows and columns). The reviewer repeated this on 4,000 tables and found agreement to 1e-14.
  - **No printed worked example of the χ² test was found to transcribe.** The χ² test relies on SciPy and statsmodels as reference implementations.
  - **2 × 2 tables:** the exact test matches the platform's existing two-group Fisher test (US-43).
  - **Simulation:** the Monte Carlo fallback agrees with the exact p-value within its standard error.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Pearson χ², Fisher-Freeman-Halton when sparse, Cramér's V with an ncp interval** | Standard; matches R and SciPy; exact where the approximation fails | Exact enumeration can be slow, so it needs a budget and a fallback |
| Likelihood-ratio G² | Additive across partitions | Same sparse-table problem; less familiar |
| Yates continuity correction for 2 × 2 tables | R's default | Conservative; the exact test is used instead when counts are small |
| Monte Carlo only | Simple | Not exact; varies with the seed |
| Mixed models or GEE for clustered data | Handles dependence | New estimator; ticketed |

## Consequences

- Ticketed:
  - clustered or repeated designs;
  - ordered outcome categories (trend tests);
  - pairwise post-hoc comparisons with multiplicity control;
  - reading outcomes from a Promptfoo export;
  - a faster noncentral χ² CDF (X² = 100,000 with n = 100,000 takes about 20 s);
  - a faster exact enumeration (wide sparse tables fall back to Monte Carlo after a few seconds).

## Revisit when

A consumer brings clustered data, ordered outcomes, or needs pairwise group comparisons.

## Amendment (2026-12-15): Cramér's V's interval at 1 − 2α

Cramér's V's interval is now two-sided at 1 − 2α (90% for the default 0.95 level), as η²'s already is in DR-0030. This replaces the interval at the report's confidence level described above.

- **Why:** V has a floor of 0, and the χ² test of independence is one-tailed: it asks only whether the association is above 0. An interval and a test reach the same decision only with the same number of tails.
  - A two-sided 95% interval puts 2.5% in each tail, so its lower end matches a test at 0.025. With p between about 0.025 and 0.05, the test detected a difference while the interval still reached 0.
  - At 1 − 2α, each end is a one-sided bound at 1 − α. The lower end is above 0 exactly when the χ² test rejects at α; the upper end says how large V could still be, which is what an inconclusive result needs.
  - Read as one range, the interval covers the true V at 1 − 2α. The report says so.
- **Standard practice consulted:**
  - Steiger (2004), *Psychological Methods* 9(2), recommends the 1 − 2α interval for effect sizes bounded below by 0.
  - The R package effectsize defaults to a one-sided interval at 0.95 (`alternative = "greater"`) for `cramers_v`, `phi`, `eta_squared` and similar measures, on the same reasoning, and describes the two-sided interval at 1 − 2α as giving both one-sided bounds at once.
  - Structural equation modelling reports RMSEA with a 90% interval for its one-directional test of close fit, and equivalence testing (TOST) uses a 90% interval for tests at 0.05.
  - Effect sizes without a floor (differences, d, odds ratios) are tested two-tailed and keep two-sided 95% intervals.
- **Labelling:** the reports state the level and give one shared sentence for V and η² (`one_sided_bounds_note`): each end is a one-sided bound at 1 − α, and the range as a whole is at 1 − 2α.
- **Still guarded:** when the exact or Monte Carlo test decides, its p-value can disagree with the χ²-based interval (for example the 2 × 2 table [[0, 2], [5, 1]]: exact p 0.107, V's lower end 0.38). The plain-language reading then leaves the interval out, as before, and marks the interval approximate when it is quoted.
- **The floor rule follows the level:** the upper end is the method's floor when X² is below its α quantile (previously α/2), since the upper end is now solved at α. Without the change, tables with a χ² CDF between α/2 and α would show the floor as a confidence bound. When the floor applies, the shared sentence describes only the lower end.
- **Confidence levels** must now be above 0.5, as for `anova`.
- **Shares** keep their Wilson intervals at the report's level: a share has no floor that the test is about.
- **Checks:** `scipy.stats.ncx2` inverted at 0.90 matches the interval to 1e-6; a sweep of tables confirms the lower end is above 0 exactly when the χ² test rejects, including tables with p between 0.025 and 0.05. The shipped example's interval changes from [0.075, 0.172] to [0.080, 0.163]; the pilot's is unchanged, since its upper end is the method's floor.

**Rejected alternatives:**
- keeping the two-sided interval at 1 − α: familiar, but it contradicts the test for p between α/2 and α;
- effectsize's one-sided lower bound alone: agrees with the test, but drops the upper bound that inconclusive results rely on;
- presenting the two ends as separate 95% statements: each is true, but readers combine them into one range, which is only 90%.
