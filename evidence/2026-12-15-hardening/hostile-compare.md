# Local evaluation comparison

**Baseline:** hostile-baseline
**Candidate:** hostile-candidate

## Decision

**Verdict: Regressed**

- Margin: not declared
- Pass-rate difference (candidate − baseline): -33.3%, 95% interval [-60.9%, -2.2%]
- The 95% interval lies entirely below no change: the data indicate the candidate is worse.

## Pass rates

| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |
|---|---:|---:|---:|---:|---:|---:|
| hostile-baseline | 12 | 0 | 0 | 12/12 | 100.0% | 95% [75.8%, 100.0%] |
| hostile-candidate | 8 | 4 | 0 | 12/12 | 66.7% | 95% [39.1%, 86.2%] |

## Paired binary comparison

- Aligned, non-error pairs: 12
- Pairs excluded because at least one run errored: 0
- Baseline passed / candidate failed: 4
- Baseline failed / candidate passed: 0
- Observed pass-rate difference (candidate − baseline): -33.3%
- 95% interval for the difference: [-60.9%, -2.2%] (Newcombe hybrid score interval (paired, method 10))
- Exact two-sided McNemar p-value: 0.125

## What changed

Each row is a diagnostic lead, not a proven cause. Confirm a lead with a targeted rerun or an ablation of the suspected change.

| Tag | Cases | Regressed | Improved | Baseline pass rate | Candidate pass rate |
|---|---:|---:|---:|---:|---:|
| x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example | 12 | 4 | 0 | 100% | 67% |

**Regressed cases** (4):

- x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example-0 [x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example]: 100% -> 0%
- x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example-3 [x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example]: 100% -> 0%
- x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example-6 [x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example]: 100% -> 0%
- x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example-9 [x\](javascript:alert(1)) &lt;img src=y&gt; !\[p\](https&#58;//e.example/t.png) \*b\* www&#46;e.example]: 100% -> 0%

## Plain-language summary

The candidate's observed pass rate was 33.3 percentage points lower than the baseline. The 95% interval lies entirely below no change: the data indicate the candidate is worse. This comparison uses 12 aligned, non-error case pairs; 0 error pairs were excluded. The difference interval is separate from the exact McNemar test result shown above; it does not replace that test. No practical decision margin was provided, so this result does not say whether the observed change matters for your use.

The p-value is not the probability that either system is better. It does not measure practical value or construct validity.

## Failure-rate bound (candidate)

4 of 12 paired candidate cases failed. With 95% confidence the true rate is at most 60.9% (exact one-sided Clopper-Pearson bound).

## Paired score comparison

A paired score interval needs at least two cases with numeric scores in both runs; found 0.

## Interpretation limits

- The Wilson interval describes sampling uncertainty for these cases; it does not establish that they represent future use.
- McNemar uses discordant, aligned binary outcomes. It does not choose an acceptable error cost or practical improvement threshold.
- The difference interval and the score bootstrap treat cases as independent, representative samples. Repeated or grouped cases need cluster-level resampling (--repeated).
- A verdict is only as good as its margin: the margin must be chosen before seeing results, and changing it afterwards invalidates the verdict.
- An evaluation result does not by itself establish reliability, validity, fairness, or causality.
- Provider errors are shown separately from pass/fail outcomes. Excluding errored pairs may bias a comparison if errors are systematic.
