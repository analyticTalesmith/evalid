# US-35 evidence: comparing a metric's mean between two groups (2026-12-14)

**Claim:** for one number per analysis unit, named by its metric, the platform compares two groups with the test the declared design calls for:
- a paired t-test for the same cases measured twice (two Promptfoo runs matched by `case_id`, or a CSV with `--design paired`);
- Welch's t-test for independent groups (a CSV with `--design independent`).

It reports the mean difference with its interval, t, df and p, each group's n, mean, SD and median, and Hedges' g with a noncentral-t interval. It states the design and its assumptions, and warns about each metric's risk:
- skewed values, as latency and cost usually are;
- pass/fail values;
- rating scales;
- too few units;
- very unequal SDs.

Repeated units, crowded clusters and data with no variation are refused, with what to do instead.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Reference checks

- **NIST/SEMATECH e-Handbook 1.3.5.3, AUTO83B:** group sizes, means and SDs to 5e-6, the pooled SD, and the pooled T of −12.62059. The handbook prints only the pooled test, so Welch's t, df, p and interval are checked against SciPy.
- **R effectsize documentation, sleep data (paired):** Hedges' g −1.17 [−1.94, −0.38], Cohen's d_z −1.28 [−2.12, −0.41], and the rounded paired t-test (−1.58 [−2.46, −0.70], 9 df, p 0.003).
- **R effectsize documentation, mtcars (independent, pooled SD):** d −1.48 [−2.27, −0.67], g −1.44 [−2.21, −0.65], and Welch's 18 df with interval [−11.28, −3.21].
- **SciPy:** `ttest_rel` and `ttest_ind(equal_var=False)`. The noncentral t CDF matches `nct.cdf` to 1e-11 on a test grid (the reviewer checked 3,151 points: worst 1.3e-9, at 10 million df), and so does the noncentrality interval.
- **Simulation:** with no difference, both tests reject at 3–7% at the 5% level.

[checks.txt](checks.txt): 1,231 tests pass, 46 of them for this story. ruff and pyright strict are clean.

## Run

On [`examples/means/`](../../examples/means/README.md) ([run.txt](run.txt)):
- **[score-report.md](score-report.md):** a prompt change on 60 support cases. 59 pairs (one errored case left out of both runs). The score rises 0.044 [0.015, 0.073], p 0.004, Hedges' g 0.39.
- **[latency-report.md](latency-report.md):** 56 pairs (cached responses also left out). The mean rises 249 ms [10, 488], p 0.04, but both groups are skewed. The report says a few extreme cases may drive the means and points to the medians, which rise only 74 ms.
- **[ratings-report.md](ratings-report.md):** 1–5 ratings from two user segments, independent. No difference is detected (p 0.70); the report says the difference could still be as large as 0.55 points, and flags the rating scale.
- A run without `--design` is refused (exit 2).

## Review

The reviewer confirmed:
- the t-tests against SciPy on 122 cases, including 20,000 units and a group with zero SD;
- the noncentral t CDF on a wide grid;
- the paired and pooled effect-size mappings;
- the readers, escaping and example numbers.

It found:
- **The command hung on nearly constant differences.** Decimal rounding (0.1 ± 1e-17) passed the exact-zero check, so t came out around 1e15, and the effect-size interval ran for minutes. Fixed:
  - spread below 1e-10 of the values' size now counts as no variation and is refused;
  - the noncentral t CDF switches to a normal approximation beyond a noncentrality of 1,000;
  - regression tests cover both.
- **Exactly 2 pairs crashed with a math error.** The small-sample correction is undefined at 1 df, so paired comparisons now need 3 pairs, with a clear refusal.
- **Left-out counts mixed rows and values.** They are now labelled "values left without a pair", and the CLI lists each reason instead of a total of "rows".
- **The independent effect size had no published anchor.** It is now checked against effectsize's printed mtcars values.
- **Smaller fixes:**
  - the cluster refusal suggests averaging per cluster;
  - an export with no usable value of the metric says so;
  - a dead check was removed;
  - the README drops an effect-size label;
  - the null-size bounds are tighter.

## Limits

- Means only.
- Skewed metrics are warned about but not re-analysed.
- One prompt and provider per export.
- No equivalence verdict.
- Ticketed:
  - median and rank-based comparisons;
  - bootstrap or trimmed-mean intervals;
  - repeated-measures and clustered designs;
  - equivalence testing (TOST);
  - token counts as a metric;
  - two prompts within one export.
