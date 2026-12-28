# DR 0030: Comparing a continuous outcome across three or more independent groups

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** US-36 (roadmap cycle 1). It extends the scope the maintainer chose for US-35 (DR-0029) to three or more independent groups: any per-unit number, named by its metric.

## What is compared

One number per analysis unit, as in DR-0029: a quality score, latency, cost or a rating. Each unit belongs to exactly one of three or more groups, for example three prompt variants that each answered their own tickets, or ratings from four user segments.

Two groups go to `eval-platform means` (US-35). Several conditions measured on the **same** cases (for example three Promptfoo runs over one suite) are a repeated-measures design, not independent groups. They are refused here with that explanation; a repeated-measures method is ticketed. So there is no Promptfoo input: runs over a shared suite are never independent.

## Decision

```
eval-platform anova --data FILE --group A --group B --group C [--group ...]
                    [--metric NAME] [--confidence 0.95] [--output reports/anova.md]
```

### Input

The measurements CSV of DR-0029 (`unit_id`, `group`, `value`, optional `cluster`), read by the same adapter. `--group` is given at least three times. Rows in other groups are counted and left out.

**Refusals, each with what to do instead:**
- fewer than three groups (use `means`), a group named twice, or a named group with no units;
- a `unit_id` that occurs more than once among the compared groups. Two rows in one group are repeated measurements: average each unit's rows first. One unit in two groups means the groups are not independent: a repeated-measures method is ticketed, and two conditions go to `means --design paired`. As in DR-0029, a CSV's repeats are refused rather than averaged silently;
- a cluster holding more than one compared unit (average each cluster and use it as the unit), as in DR-0029;
- a group with fewer than 2 units, or with no variation (spread below 1e-10 of the values' size). Welch's test weights each group by n / s², which is undefined when s is 0.

### Test

**Welch's one-way ANOVA** (Welch 1951), whatever the variances:

- weights wᵢ = nᵢ / sᵢ², weighted grand mean m = Σ wᵢ x̄ᵢ / Σ wᵢ;
- F = [Σ wᵢ (x̄ᵢ − m)² / (k − 1)] / [1 + 2(k − 2)/(k² − 1) · Λ], with Λ = Σ (1 − wᵢ / Σw)² / (nᵢ − 1);
- df = (k − 1, (k² − 1) / (3Λ)); p is the upper F tail.

It is R's `oneway.test` default and statsmodels' `anova_oneway(use_var="unequal")`. As with Welch's t (DR-0029), it loses little when the variances are equal and keeps its size when they are not, which the classic F test does not, above all with unequal group sizes.

The classic sums of squares (between, within) are shown for reference; the equal-variance F is computed (and checked against NIST) but not reported.

### Group support

Each group's n, mean with its own t interval, SD and median.

### Effect size

**η² from Welch's F:** η² = F·df₁ / (F·df₁ + df₂) with Welch's F and df, the conversion of the R package effectsize's `F_to_eta2`, here applied to Welch's F and df. Its interval inverts the noncentral F distribution for the noncentrality λ (Steiger 2004) and converts each bound as λ / (λ + df₂), effectsize's conversion.

The interval is two-sided at **1 − 2α** (90% for the default 95%), as Steiger (2004) recommends: its lower bound is above 0 exactly when the test detects a difference at α, and its bounds equal effectsize's one-sided 95% lower bound and the upper bound of the one-sided interval the other way. When the F statistic is below the central F's 1 − α point, the lower bound is 0. The report's "could be as large as" uses the upper bound.

η² is biased upward in small samples; the report says so. ω² and ε² (less biased) are ticketed.

**Changed in review.** The first version took η² = SS_between / SS_total and inverted the equal-variance F at a two-sided 95% level. A reviewer found the report could then contradict itself: with unequal variances, Welch's p 0.078 ("no difference detected") sat next to an η² interval excluding 0, and p 0.042 next to one including 0. Computing η² from Welch's F, at 1 − 2α, makes the interval agree with the test by construction; a test checks it on 300 simulated data sets. An earlier draft converted λ as λ / (λ + N), which missed effectsize's printed bound 0.51 by 0.03; the reference test caught it.

The noncentral F CDF is the Poisson mixture of incomplete betas, Σ Pois(j; λ/2) I_x(d₁/2 + j, d₂/2), summed outward from the Poisson mode with the incomplete-beta recurrence, as for the noncentral t (DR-0029). It is accurate to about 1e-11 in absolute terms. Its work grows with √λ, and groups that barely vary inside themselves (a near-deterministic metric) give huge F: in review, a within-group SD of 1e-4 took 35 s and 1e-6 would have taken about an hour. Beyond λ = 10,000 it therefore uses the cube-root normal approximation of Abramowitz & Stegun 26.6.27, whose CDF error is below 0.003 there (checked against SciPy for 1–8 and 5–10,000 df), so the η² bounds, near 1 at such λ, move in the fourth decimal at most.

### Not which groups differ

The omnibus test says only whether the group means are all equal. The report never names a group that differs and never ranks the groups as a finding. A follow-up is planned only if its pairs were chosen before the results were seen: compare each with `means` and adjust for the number of planned pairs (Holm). A pair picked because the table makes it look different is post hoc: adjust for all k(k − 1)/2 pairs, or wait for Games–Howell (ticketed). The report says this, and the example README models it (review finding: the first wording let a pair picked from the table pass as planned).

### Warnings

As DR-0029, per group: fewer than 10 units, skewness beyond ±1, values only 0 and 1 (point to the categorical comparison, US-34), and whole numbers on at most 7 levels (a rating scale). Unequal spreads get no warning: Welch's test and the Welch-based η² both allow for them.

### References

- **NIST StRD ANOVA, SiRstv** (silicon resistivity, 5 instruments × 5 runs): certified between SS 5.11462616000000E-02 on 4 df, within SS 2.16636560000000E-01 on 20 df, F 1.18046237440255, R² 1.90999039051129E-01 (the equal-variance η², checked as SS_between / SS_total). The data are transcribed from SiRstv.dat.
- **R's `t.test(extra ~ group, data = sleep)`** (Welch): t −1.8608, df 17.776, p 0.07939. With two groups Welch's F is t², so these check the two-group case of the formula.
- **R effectsize documentation:** `F_to_eta2(45.8, df = 1, df_error = 17)` prints 0.73 [0.51, 1.00], and the anovaES vignette's one-way model (F 11.08 on 2 and 77 df) prints η² 0.22 [0.09, 1.00], both one-sided 95%. Their lower bounds check the interval.
- **statsmodels:** `anova_oneway(use_var="unequal")` for Welch's F, df and p; **SciPy** `ncf.cdf` for the noncentral F CDF and the interval.
- **Simulation:** with equal means and unequal variances and group sizes, Welch's ANOVA rejects at about its nominal rate.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Welch's ANOVA, η² with a noncentral-F interval** | Keeps its size under unequal variances; standard in R; η² agrees with the test | η² from Welch's F is less familiar than SS_between / SS_total |
| Classic one-way ANOVA | Familiar; η² and F agree | Wrong size with unequal variances and group sizes |
| Brown–Forsythe or Alexander–Govern tests | Also robust | Less common; harder to reference |
| Kruskal–Wallis | Robust to skew and ordinal data | A different estimand; ticketed with DR-0029's rank-based tests |
| Post-hoc pairwise tests in the same report | Answers "which" | Invites unplanned comparisons; the story asks for planned follow-ups |
| Inferring groups from the file | Less typing | A stray group silently joins the test |

## Consequences

- Ticketed: Games–Howell post-hoc comparisons and planned contrasts; ω² and ε²; repeated-measures ANOVA (several runs over one suite); clustered designs; Kruskal–Wallis.

## Revisit when

A consumer needs to know which groups differ, or brings several runs over the same cases.
