# Local evaluation comparison

**Baseline:** baseline
**Candidate:** candidate-bad

## Decision

**Verdict: Inconclusive**

- Margin: 5.0 percentage points, as declared for this run
- Pass-rate difference (candidate − baseline): -6.7%, 95% interval [-15.4%, +0.9%]
- The 95% interval includes both no change and a decline larger than the 5.0-point margin. This is not evidence of no change; more cases or repeated runs are needed to decide.

## Pass rates

| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 54 | 6 | 0 | 60/60 | 90.0% | 95% [79.9%, 95.3%] |
| candidate-bad | 50 | 10 | 0 | 60/60 | 83.3% | 95% [72.0%, 90.7%] |

## Paired binary comparison

- Aligned, non-error pairs: 60
- Pairs excluded because at least one run errored: 0
- Baseline passed / candidate failed: 4
- Baseline failed / candidate passed: 0
- Observed pass-rate difference (candidate − baseline): -6.7%
- 95% interval for the difference: [-15.4%, +0.9%] (Newcombe hybrid score interval (paired, method 10))
- Exact two-sided McNemar p-value: 0.125

## What changed

Each row is a diagnostic lead, not a proven cause. Confirm a lead with a targeted rerun or an ablation of the suspected change.

| Tag | Cases | Regressed | Improved | Baseline pass rate | Candidate pass rate |
|---|---:|---:|---:|---:|---:|
| allergen | 15 | 4 | 0 | 80% | 53% |
| budget | 15 | 0 | 0 | 100% | 100% |
| format | 15 | 0 | 0 | 100% | 100% |
| nutrition | 15 | 0 | 0 | 80% | 80% |

**Regressed cases** (4):

- case-12 [allergen]: 100% -> 0%
- case-24 [allergen]: 100% -> 0%
- case-36 [allergen]: 100% -> 0%
- case-48 [allergen]: 100% -> 0%

## Plain-language summary

The candidate's observed pass rate was 6.7 percentage points lower than the baseline. The 95% interval includes both no change and a decline larger than the 5.0-point margin. This is not evidence of no change; more cases or repeated runs are needed to decide. The observed direction remains uncertain at this level of precision. This comparison uses 60 aligned, non-error case pairs; 0 error pairs were excluded. The difference interval is separate from the exact McNemar test result shown above; it does not replace that test.

The p-value is not the probability that either system is better. It does not measure practical value or construct validity.

## Failure-rate bound (candidate)

10 of 60 paired candidate cases failed. With 95% confidence the true rate is at most 26.6% (exact one-sided Clopper-Pearson bound).

## Paired score comparison

A paired score interval needs at least two cases with numeric scores in both runs; found 0.

## Interpretation limits

- The Wilson interval describes sampling uncertainty for these cases; it does not establish that they represent future use.
- McNemar uses discordant, aligned binary outcomes. It does not choose an acceptable error cost or practical improvement threshold.
- The difference interval and the score bootstrap treat cases as independent, representative samples. Repeated or grouped cases need cluster-level resampling (--repeated).
- A verdict is only as good as its margin: the margin must be chosen before seeing results, and changing it afterwards invalidates the verdict.
- An evaluation result does not by itself establish reliability, validity, fairness, or causality.
- Provider errors are shown separately from pass/fail outcomes. Excluding errored pairs may bias a comparison if errors are systematic.
