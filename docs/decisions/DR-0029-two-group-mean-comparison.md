# DR 0029: Comparing a continuous outcome between two groups

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** US-35 (roadmap cycle 1). The maintainer chose the scope on 2026-12-14: any per-unit number, named by its metric, read from two Promptfoo exports or from a CSV file.

## What is compared

One number per analysis unit, from one of four metric families:

| Family | Example | Typical design |
|---|---|---|
| Per-case quality scores | Promptfoo's numeric `score` (weighted assertions, an LLM-rubric score) | Paired: baseline and candidate runs on the same cases |
| Operational metrics | latency (ms), cost | Paired, same cases |
| Rubric ratings | 1–5 judge or human scores | Paired or independent |
| Scores for different case sets | two user segments, two suites | Independent |

Pass/fail outcomes (US-15), categorical outcomes (US-34), probabilities (US-41) and three or more groups (US-36) are covered elsewhere.

## Decision

Two ways in, one command:

```
eval-platform means --baseline A.json --candidate B.json [--metric score|latency|cost]
                    [--confidence 0.95] [--output reports/means.md]
eval-platform means --data FILE --group A --group B --design paired|independent
                    [--metric NAME] [--confidence 0.95] [--output reports/means.md]
```

### Promptfoo exports (paired by case)

- **Pairing:** cases are matched by `metadata.case_id`; the design is paired. The groups are `baseline` and `candidate`, and the difference is candidate − baseline.
- **Metrics:** `score` is the row's `score`; `latency` is `latencyMs`; `cost` is the row's `cost`.
- **Left out and counted:**
  - error rows;
  - rows without a finite value for the metric;
  - for latency and cost, rows answered from Promptfoo's cache (`response.cached`), whose latency and cost are not those of a real call;
  - cases present in only one export, and the partners of rows left out for the reasons above. The report counts these as "values left without a pair".
  - If no row of an export has a usable value (many providers record no cost), the run is refused with that reason.
- **Repeats:** rows that repeat a case (`promptfoo eval --repeat`) must share prompt and provider, as the existing reader requires. Their mean is the case's value, because the case is the analysis unit; the report says how many cases were averaged.

### CSV file

Columns `unit_id`, `group` and `value`, plus an optional `cluster` column. `--group` is given exactly twice; the difference is the second minus the first. Rows in other groups are counted and left out. `--metric` names the value in the report (default `value`).

**The design is declared, not inferred** (`--design`):
- **paired:** a `unit_id` is one unit measured in both groups. A unit measured in only one group is counted and left out. A unit measured twice in one group is refused (repeated measurements; average them first, or wait for a repeated-measures method).
- **independent:** a `unit_id` that occurs in a compared group must occur once. Repeats are refused.
- **clusters,** as in DR-0028: a cluster holding more than one compared unit is refused, and so is a blank cluster cell. The refusal suggests averaging the values in each cluster and using the cluster as the unit. When no clusters are declared, the report says units that share a source cannot be detected.

### Tests

- **Paired:** the paired t-test on the differences, df = n − 1.
- **Independent:** Welch's t-test (unequal variances), with Welch–Satterthwaite df. Welch is used whatever the variances, because it loses little when they are equal and the pooled test misleads when they are not.

Both report the mean difference with its t interval and standard error, t, df and the two-sided p-value. Each group's n, mean, SD, median and t interval for its mean are shown too.

**Refusals:**
- fewer than 3 pairs (with 2, the effect size's small-sample correction J(1) is undefined), or fewer than 2 units in a group;
- no variation (every difference identical, or both groups constant), where a t statistic is undefined. Spread below 1e-10 of the values' size counts as none: it is floating-point noise, and the first version, which tested for exactly zero, hung on differences like 0.1 ± 1e-17 (found in review).

### Effect size

- **Paired:** Hedges' g_z, the mean difference over the SD of the differences, corrected for small-sample bias by the exact factor J(df) = Γ(df/2) / (√(df/2) Γ((df − 1)/2)).
- **Independent:** Hedges' g, the mean difference over the pooled SD, with the same correction (df = n₁ + n₂ − 2). When the SDs differ by more than a factor of 2, the report warns that a pooled standardiser is a compromise.
- **Interval:** by inverting the noncentral t distribution for the noncentrality (Steiger & Fouladi 1997), then scaling and correcting by J, as the R package effectsize's `cohens_d` and `hedges_g` do (for paired data, the d_z form; newer effectsize versions also offer `repeated_measures_d`, whose other standardisers are not used here).
- The noncentral t CDF is Lenth's (1989) series, summed outward from the Poisson mode with the incomplete-beta recurrences, so it stays accurate for large noncentralities. Its work grows with the noncentrality, so beyond 1000 it uses the normal approximation of Abramowitz & Stegun 26.7.10. Its CDF error there is up to about 0.02 at 5 df and 0.003 at 300 df, moving an effect-size bound by about 2% at most.

### Warnings for each metric's risks

- **Skew:** sample skewness beyond ±1. The mean is pulled by the tail, which latency and cost usually have.
  - In the analysed values (the differences when paired, each group when independent), the t interval is less reliable at small n.
  - When paired, each group's skew is reported too: the test relies on the differences, but a difference in means may then come from a few extreme cases, and the report points to the medians.
- **Pass/fail values:** every value is 0 or 1. The outcome is pass/fail, and `compare` (US-15) or the pass-rate comparison (US-43) fits it.
- **Rating scale:** whole numbers with at most 7 distinct levels. A mean difference treats the steps as equal; a rank-based test is ticketed.
- **Few units:** fewer than 10 pairs or units in a group, too few to check the shape of the distribution.

The report says a difference was or was not detected, never that the groups are the same; when none is detected it gives the interval for how large the difference could still be.

### References

- **NIST/SEMATECH e-Handbook, section 1.3.5.3,** AUTO83B (US and Japanese cars' mpg): n 249 and 79, means 20.14458 and 30.48101, SDs 6.41470 and 6.10771, pooled T −12.62059 on 326 df. The data are transcribed from AUTO83B.DAT; their sums reproduce the printed means. The handbook prints the pooled test only, so Welch's t, df and p are checked against SciPy.
- **R effectsize documentation, `hedges_g` on the `sleep` data (paired):** g −1.17 [−1.94, −0.38]; `cohens_d` paired: d −1.28 [−2.12, −0.41]. Its vignette prints the paired t-test on the same data rounded: mean difference −1.58, df 9, interval [−2.46, −0.70], p 0.003. The data are Student's (1908) table of Cushny and Peebles (1905); the group means reproduce R's 0.75 and 2.33.
- **R effectsize documentation, `cohens_d(mpg ~ am, data = mtcars)` (pooled SD):** d −1.48 [−2.27, −0.67]; `hedges_g`: −1.44 [−2.21, −0.65]; its vignette's Welch `t.test`: 18 df, interval [−11.28, −3.21], group means 17.1 and 24.4. The `mpg` values by transmission are transcribed from R's `mtcars` (Henderson & Velleman 1981), which no page read prints; the printed means and effect sizes check the transcription.
- **SciPy:** `ttest_rel`, `ttest_ind(equal_var=False)`, `nct.cdf` (for the noncentral t CDF and the effect-size interval).
- **Simulation:** with no difference, each test rejects at about its nominal rate.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Paired t or Welch t, chosen by declared design; Hedges' g with an ncp interval** | Standard; matches R, SciPy and effectsize | Means mislead on skewed metrics, so the report warns |
| Student's pooled t-test | Familiar | Wrong size when variances and group sizes differ |
| Choosing the design from the data (pairs if IDs match) | Less typing | A coincidental ID overlap silently changes the test |
| Wilcoxon signed-rank / Mann-Whitney | Robust to skew and ordinal data | A different estimand (location shift, not mean); ticketed |
| Bootstrap intervals | No normality assumption | Seed-dependent; weak at small n; ticketed |
| Cohen's d with the average-variance standardiser for Welch | Matches unequal variances | Less common; harder to reference |

## Consequences

- Ticketed:
  - rank-based tests (Wilcoxon signed-rank, Mann-Whitney) and a median difference for skewed metrics;
  - bootstrap or trimmed-mean intervals;
  - repeated-measures and clustered designs;
  - equivalence (TOST) against a declared margin;
  - token counts and other Promptfoo fields as metrics;
  - two prompts or providers within one Promptfoo export.

## Revisit when

A consumer needs a median or rank-based comparison, an equivalence verdict, or brings repeated or clustered measurements.
