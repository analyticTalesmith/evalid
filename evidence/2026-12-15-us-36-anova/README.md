# US-36 evidence: comparing a metric's mean across three or more independent groups (2026-12-15)

**Claim:** for one number per analysis unit, named by its metric, in three or more groups whose units are all different, the platform runs Welch's one-way ANOVA. It reports:
- F, both degrees of freedom and the p-value;
- each group's n, mean with its own interval, SD and median;
- η² computed from Welch's F, with a noncentral-F interval at 1 − 2α, which excludes 0 exactly when the test detects a difference.

The report states the design and its assumptions, never names a group that differs, and explains what a planned follow-up is. It warns about each metric's risk (few units, skew, pass/fail values, rating scales).

**Refused, with what to do instead:**
- fewer than three groups;
- a unit with two rows in one group (average them);
- a unit in two groups (a repeated-measures design);
- a cluster holding several units;
- a group with fewer than 2 units or no variation.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Reference checks

- **NIST StRD ANOVA, SiRstv (certified values):** between and within sums of squares, the equal-variance F 1.18046237440255 and R² 0.190999039051129, to a relative 1e-8.
- **R's `t.test(extra ~ group, data = sleep)` (Welch):** with two groups, Welch's F equals t², and the df 17.776 and p 0.07939 match.
- **R effectsize documentation:** the η² lower bounds 0.51 (`F_to_eta2(45.8, 1, 17)`) and 0.09 (the anovaES vignette's one-way model), printed one-sided at 95%, match this two-sided 90% interval.
- **statsmodels `anova_oneway(use_var="unequal")`:** Welch's F, df and p to a relative 1e-10, on NIST's data and on uneven groups.
- **SciPy `ncf`:** the noncentral F CDF to 1e-11 on a grid, and the η² interval to 1e-8. Beyond a noncentrality of 10,000, the normal approximation stays within 0.003 of SciPy at the 2.5%, 50% and 97.5% points.
- **Simulation:**
  - with equal means but unequal spreads and group sizes, Welch's ANOVA rejects at 3–7% at the 5% level;
  - on 300 simulated data sets, the η² interval excludes 0 exactly when p < 0.05.

[checks.txt](checks.txt): 1,277 tests pass, 46 of them for this story. ruff and pyright strict are clean.

## Run

On [`examples/anova/`](../../examples/anova/README.md) ([run.txt](run.txt)):
- **[scores-report.md](scores-report.md):** four prompt variants, each on its own 50 tickets. A retired fifth variant's 12 rows are left out. The means are not all equal (Welch's F 8.24 on 3 and 104.2 df, p 0.00006), with η² 0.19, 90% interval [0.08, 0.29]. The report does not say which variant differs and explains why picking `terse` from the table would be post hoc.
- **[pilot-report.md](pilot-report.md):** three routing rules, 8 tickets each. No difference is detected (p 0.074), but η² could be as large as 0.56. The report warns about the few units and one skewed group.
- Naming only two groups is refused, with a pointer to `eval-platform means` (exit 2).

## Review

The reviewer confirmed:
- Welch's formula against Welch (1951), statsmodels and R's sleep output;
- the sums of squares against NIST;
- the η² conversion against effectsize;
- edge values (F of 0, df_within up to 10 million);
- the refusals, and that the report never ranks the groups.

It found:
- **The η² interval could contradict the test beside it.** It came from the equal-variance F at a two-sided 95% level, while the verdict came from Welch's p. With unequal variances, p 0.078 ("no difference detected") sat next to an interval excluding 0. Fixed: η² is now computed from Welch's F and df, at 1 − 2α, so the two agree by construction, and a simulation test checks it.
- **The interval search hung on groups that barely vary inside themselves:** 35 s at a within-group SD of 1e-4, about an hour at 1e-6. Fixed: a normal approximation beyond a noncentrality of 10,000, with a time-bounded regression test.
- **The follow-up advice let a pair picked from the table pass as planned.** The report and README now say a pair is planned only if it was chosen before the results were seen. Otherwise, adjust for all pairs or wait for Games–Howell.
- **A unit with two rows in one group got repeated-measures advice.** The refusal now tells the two cases apart: average the rows, or use a repeated-measures method or `means --design paired`. (The reviewer suggested averaging automatically, as it believed `means` does. `means` refuses a CSV's repeats too, so the refusal stays, for consistency with DR-0029.)
- **Smaller fixes:**
  - a noncentral F test point whose value was 1e-43 (it checked nothing at an absolute tolerance) was replaced, and the docstring now states that the CDF's accuracy is absolute;
  - the example test now asserts every number in the example README.

## Limits

- Independent groups only; there is no Promptfoo input, because runs over one suite are repeated measures.
- η² is biased upward in small samples.
- Ticketed:
  - Games–Howell and planned contrasts;
  - ω² and ε²;
  - repeated-measures ANOVA;
  - clustered designs;
  - Kruskal–Wallis.
