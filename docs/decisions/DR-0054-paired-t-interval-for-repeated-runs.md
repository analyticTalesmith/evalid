# DR 0054: A paired t interval for repeated-run comparisons

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** `compare --repeated`, `gate` with `repeated = true`, and holdout readings with `--repeated`. It replaces the case-level percentile bootstrap that [DR-0005](DR-0005-decision-first-statistics-order.md)'s rung 1 introduced for repeated runs, and extends the holdout change in [DR-0053](DR-0053-several-candidates-in-one-holdout-verdict.md)'s amendment of the same date.

## The question

With repeated runs, each case's runs are averaged into one pass rate, and the verdict rests on an interval for the mean per-case difference, candidate minus baseline. That interval was a case-level percentile bootstrap. Simulation showed it misses more often than its level on the 20 to 60 cases typical of an eval suite. On 20 cases at 95%, when most cases nearly always pass, its lower limit missed 4.4% of the time against a nominal 2.5%. Lower-side misses are what produce false "improved" claims, when the true difference is zero or less, and false "non-inferior" claims at the margin. In a gate, either one ships a change on a false claim.

## Decision

Every repeated-run comparison uses a two-sided paired t interval on the per-case pass-rate differences:
- n − 1 degrees of freedom;
- clipped to [−1, 1];
- equal changes in every case, allowing for rounding, give no verdict.

The bootstrap stays for the descriptive score interval, which is not the basis of the verdict. The maintainer chose this on 2026-12-22, after the holdout change.

## Reason

In the simulation recorded in DR-0053's amendment, the t interval was closest to nominal overall on the false-improvement side, though not always under it, and not best in every cell:
- **Most cases nearly always passing, 20 cases:** lower-side misses fell from 4.4% under the bootstrap to 3.2% at 95% (still above 2.5%), and from 1.6% to about 0.4% at 98.75%.
- **Most cases nearly always passing, 60 cases, 98.75%:** the t interval still missed 0.90% against 0.625%.
- **Varied difficulty:** in a few cells the bootstrap or a studentized bootstrap was closer.

The t interval is also deterministic, so a verdict no longer depends on the seed or the resample count.

**Caveats.** That simulation drew the baseline's and the candidate's per-case probabilities independently in two of its three patterns, so the pairing was weaker than real data. At 3,000 replicates, its far-tail cells carry roughly ±50% simulation error.

## Alternatives

- **Keep the percentile bootstrap:** it misses more on few cases, and the miss grows in the far tails.
- **Studentized bootstrap:** no better than the percentile bootstrap when most cases always pass.
- **BCa:** not tried. It is expected to share the percentile bootstrap's narrowness on few cases.
- **A skew-corrected t** (Johnson 1978, Hall 1992): not yet simulated. It is the candidate for the remaining gap below.

## Consequences

- **Reported intervals for repeated runs change.** They are usually a little wider on few cases. The method string, `pass_rate_difference_interval.method` in `compare` JSON and `difference.method` in `gate-summary.json`, now reads "paired t interval on per-case pass-rate differences (n − 1 df)". JSON consumers that matched the old text need updating. Holdout readings are unchanged; they already used this two-sided interval.
- **False "regressed" readings can rise.** When a few cases gain a lot while many lose a little, the t interval's upper limit missed more than its level: 3.07% against 2.5% at 95%, and 0.53% against 0.21% at 99.58%, on 20 cases. Each such miss is a false "regressed" reading, and in a gate that blocks a good change. The error control covers improvement claims, not these.
- **`--bootstrap-iterations` and `--seed` no longer affect a repeated-run verdict.** They still set the score interval.
- **The t interval is not exact.** When a few cases break completely while most gain slightly, it still misses on the false-improvement side above its level (1.18% against 0.83% in the review's simulation for one comparison). The report's limits note says it is least accurate when a few cases change sharply. That is why holdout shortlists with repeated runs stay refused.
- **The minimum of 20 cases for a repeated-run verdict stays.**

## Revisit when

- A skew-robust interval passes simulation in both skew directions and at the non-inferiority boundary.
- Suites with fewer than 20 repeated cases need verdicts.
