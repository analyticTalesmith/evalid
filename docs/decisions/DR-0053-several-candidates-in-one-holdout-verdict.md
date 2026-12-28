# DR 0053: Several candidates in one holdout verdict

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** US-72; extends [DR-0052](DR-0052-sealed-holdout-and-attempt-counting.md). Item 4 of the 1.0 cut ([evalid.md](../product/evalid.md), section 3).

## The question

DR-0052 tests one candidate per verdict. An agent often ends tuning with a shortlist. Testing each shortlisted candidate in its own verdict spends m quickly; testing them all at the verdict's confidence lets the most fortunate one pass by chance. How should one verdict test k candidates?

## Decision

The maintainer's choice, after weighing the alternatives below: keep DR-0052's design (attempts counted and shown, not adjusted; verdicts tested at 1 − α/m), and let one verdict take k candidates, adjusted across them.

- **Without a margin:** Holm's step-down procedure (Holm 1979) across the k improvement hypotheses, at the verdict's level α/m. Each candidate is compared with the baseline on the held-out cases; a candidate is shown improved when its interval at its Holm level lies above zero.
- **With a margin:** each candidate has two hypotheses, non-inferiority and improvement, tested in that order. Across candidates, Holm runs as a graphical procedure (Bretz et al. 2009): each candidate's non-inferiority hypothesis starts with weight 1/k; when it is rejected its weight passes to the same candidate's improvement hypothesis; when that is rejected its weight passes equally to the other candidates' open hypotheses. A hypothesis with weight w is tested at local level w·α/m, which here means the two-sided interval at confidence 1 − w·α/m. The procedure controls the family-wise error rate of all 2k claims at α/m (nominal: given each interval's coverage at its level), under any dependence between candidates (the candidates share the baseline and the cases). The intervals are two-sided but each claim is one-sided, so on the pass/fail path the real rate is about half the bound.
- **Order and arithmetic:** which claims are rejected does not depend on the order in which rejections are found (Bretz et al. 2009, for Bonferroni-based graphs). The level at which a rejected claim is found can, so Evalid always tries claims in a fixed order: candidates as given, non-inferiority before improvement. Weights are kept as exact fractions.
- **One candidate** gives weight 1 to its hypothesis, so it is exactly DR-0052's single verdict.
- **What is reported:** each candidate's verdict and the comparison at the level it was finally tested at: where its last hypothesis was rejected, or its final weight if none was. A "worse" reading is descriptive: the error control covers the claims "improved" and "non-inferior". Candidates are not compared with each other, and the report says so.
- **The log:** one entry per candidate, sharing the verdict's number; the k candidates count as one verdict.
- **The gate** passes when at least one candidate is improved or non-inferior.
- **Repeated runs take one candidate.** A fresh review simulated the case-level percentile bootstrap at the levels Holm reaches: with k = 10 and 20 held-out cases, false improvement claims ran at 2.7% against a 1% bound, and the excess grew with k. The Newcombe interval on pass/fail runs held the bound in the same simulations. So a verdict on several candidates refuses `--repeated` until a tail-robust interval is chosen (ticketed). A single repeated verdict also refuses a resample count that leaves fewer than 10 resamples beyond either limit.
- **Numbering:** a new use takes the largest logged number plus one, so a hand-edited gap in the log can't make two verdicts share a number.

## Reason

It delivers the 1.0 promise "the verdict is adjusted for the variants tried" where an adjustment is valid: over the candidates actually tested on the holdout. Holm is uniformly more powerful than Bonferroni over the same candidates and needs no assumption about dependence. The graphical form lets non-inferiority and improvement share one α instead of splitting it.

## Alternatives

- **Adjust the verdict for the number of development attempts** (rejected: the holdout already removes the selection bias, so it would cost power and fix nothing; and when the agent has seen held-out results, no count-based correction helps).
- **Bonferroni across candidates** (rejected: Holm controls the same error rate and rejects at least as often).
- **Holm over all 2k hypotheses as one flat family** (rejected: it splits α between non-inferiority and improvement although improvement is only tested after non-inferiority passes).
- **Dunnett's many-to-one procedure** (rejected for now: it is more powerful by using the correlation of comparisons with a shared baseline, but it needs a joint normal model for pass rates on paired cases; Holm needs none).
- **Alpha spending across verdicts** (deferred: open-ended verdicts with a shrinking share of α each; a later option for long-running agents).
- **Thresholdout** (rejected for 1.0, as in DR-0052).

## Consequences

- `holdout verdict` takes `--candidate` more than once; through MCP, `candidate` becomes a list. Two candidates with the same file name are refused, since the report names candidates by file name.
- The JSON result lists candidates, each with its own comparison and the confidence it was tested at; an attempt has exactly one.
- Intervals reported for candidates tested at different levels are not simultaneous intervals.
- **A JSON change inside `evalid.result.v1`:** `result.comparison` became `result.candidates[]`, and the MCP `holdout_verdict` argument `candidate` became a list. DR-0044 allows only added fields within v1; this is allowed because `evalid holdout` had not been released (it is under Unreleased in the CHANGELOG).
- The envelope's verdict word for several candidates is the best candidate's; the badge and PR comment don't yet name the candidate (ticketed).

## Checks

- With p-values standing in for interval tests, the Holm graph rejects exactly what statsmodels' Holm rejects (40 random families).
- The non-inferiority graph rejects exactly what the full closed test rejects, with weighted Bonferroni tests on every intersection (30 random families). The closed test reuses the paper's update formula for intersection weights; separately, every intersection's weights sum to at most 1 and do not depend on removal order.
- Rejections are the same in forward and reverse order; one candidate is tested at the full level; improvement is never tested before non-inferiority passes.
- Monte Carlo with ideal correlated z-tests (20,000 families each): every candidate at the non-inferiority boundary, every candidate equal to the baseline, and one or two strong candidates passing their share to null ones all keep the family-wise error rate at or under 5%.
- End to end on Evalid's Newcombe interval and decision rule, three candidates equal to the baseline on 60 cases: about 2.4% false improvement claims (bound 5%); without Holm, 6%, which the test catches.
- The Newcombe interval widens monotonically with confidence (30 random tables, levels 0.5 to 0.9999), as the procedure requires.
- The example's shortlist reproduces on the getting-started and consistency runs.

## Revisit when

- A user needs the most powerful many-to-one test (Dunnett with a paired-binary model).
- Agents routinely need more verdicts than a small fixed m (alpha spending).
- A tail-robust interval for repeated runs (a t interval on per-case differences, a studentized bootstrap or BCa) is chosen; then lift the one-candidate limit for `--repeated`.

## Amendment (2026-12-22): a t interval for single repeated verdicts

Holdout readings with `--repeated`, attempts and verdicts alike, now use a two-sided paired t interval on the per-case pass-rate differences (n − 1 degrees of freedom), clipped to [−1, 1], instead of the case-level percentile bootstrap. Repeated runs still take one candidate per verdict. The resample-count guard is removed, since the verdict's interval no longer depends on resampling. Other commands keep the bootstrap.

**First simulation.** One-sided miss rates, 3,000 replicates per cell; 20, 30 and 60 cases run four times; levels 95%, 98.75% and 99.58%. The cases followed three patterns: varied difficulty; most cases nearly always passing; a few large gains against many small losses. In the first two, the baseline's and the candidate's per-case pass probabilities were drawn independently, so the pairing was weaker than real data. At 99.58% a cell expects about 6 misses, so the far-tail figures carry roughly ±50% simulation error.
- **Percentile bootstrap (the old method):** lower-side misses, the side that yields a false improvement claim, reached 3 times nominal (0.63% against 0.21%; 20 cases, mostly passing).
- **Studentized bootstrap:** no better than the percentile bootstrap when most cases always pass. Rejected.
- **Paired t interval:**
  - In the lower tail it stayed closest to nominal overall, though not always under it: 3.17% against 2.5% (20 cases, mostly passing, 95%) and 0.90% against 0.625% (60 cases, mostly passing, 98.75%).
  - In the upper tail it reached 2.5 times nominal (0.53% against 0.21%; a few large gains, 20 cases). Those misses are false "regressed" readings, which the error control doesn't cover.
- **BCa:** not tried. It is expected to share the percentile bootstrap's narrowness on few cases.

**The review's mirror-image test.** A fresh review then simulated the opposite skew: a few cases break completely while most gain slightly, which is typical of an overfit candidate and lies on the false-improvement side. The t interval broke the familywise bound: 2.28% against 1% with ten candidates on 20 cases, and 5.96% against 5% with three. The percentile bootstrap gave 8.3% in the first setting. So the t interval narrows the gap without closing it. That is why the one-candidate limit for `--repeated` stays. A single repeated verdict in that pattern ran at 1.18% against 0.83%: better than before, but still over nominal.

**Tests.**
- The interval is checked against SciPy's paired t interval, and it widens with the level.
- Through the analyzer: 20 cases run four times, most nearly always passing, at 98.75%, with the candidate equal to the baseline. False improvement claims must stay at or under 1.1%. The t interval gives about 0.4%; the bootstrap gave 1.33% and fails the test.

**Rejected:** raising the resample count (it fixes Monte Carlo noise, not the method's narrowness on few cases); a warning only (the bound would still be broken); lifting the shortlist limit on this evidence.

### Revisit when (amendment)

- A skew-robust interval, such as Johnson's (1978) or Hall's (1992) transformed t, or a bootstrap-t with a variance floor, passes simulation in both skew directions and at the non-inferiority boundary. Then lift the one-candidate limit for `--repeated`.

## Amendment (2026-12-22): the t interval everywhere

The amendment above says other commands keep the bootstrap. Since [DR-0054](DR-0054-paired-t-interval-for-repeated-runs.md), the same day, `compare --repeated` and `gate` also use the paired t interval; holdout readings are unchanged.
