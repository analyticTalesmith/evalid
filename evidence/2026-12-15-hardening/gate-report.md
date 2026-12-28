# Local evaluation comparison

## Gate settings

- Consumer: demo &amp; echo GATE-NAME-INJECTION !\[n\](https&#58;//attacker.example/n.png)
- Config: eval-gate-ok.toml
- Margin: 5.0 percentage points
- Design: one run per case
- Confidence level: 95%
- Gate result: passed

**Baseline:** b
**Candidate:** c

## Decision

**Verdict: Not worse (within the margin)**

- Margin: 5.0 percentage points, as declared for this run
- Pass-rate difference (candidate − baseline): +0.0%, 95% interval [-1.9%, +1.9%]
- The 95% interval rules out a decline larger than the predeclared margin of 5.0 percentage points: the candidate is not worse by more than the margin.

## Pass rates

| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |
|---|---:|---:|---:|---:|---:|---:|
| b | 200 | 0 | 0 | 200/200 | 100.0% | 95% [98.1%, 100.0%] |
| c | 200 | 0 | 0 | 200/200 | 100.0% | 95% [98.1%, 100.0%] |

## Paired binary comparison

- Aligned, non-error pairs: 200
- Pairs excluded because at least one run errored: 0
- Baseline passed / candidate failed: 0
- Baseline failed / candidate passed: 0
- Observed pass-rate difference (candidate − baseline): +0.0%
- 95% interval for the difference: [-1.9%, +1.9%] (Newcombe hybrid score interval (paired, method 10))
- Exact two-sided McNemar p-value: 1

## What changed

Each row is a diagnostic lead, not a proven cause. Confirm a lead with a targeted rerun or an ablation of the suspected change.

| Tag | Cases | Regressed | Improved | Baseline pass rate | Candidate pass rate |
|---|---:|---:|---:|---:|---:|
| (untagged) | 200 | 0 | 0 | 100% | 100% |

## Plain-language summary

The baseline and candidate had the same observed pass rate. The 95% interval rules out a decline larger than the predeclared margin of 5.0 percentage points: the candidate is not worse by more than the margin. This comparison uses 200 aligned, non-error case pairs; 0 error pairs were excluded. The difference interval is separate from the exact McNemar test result shown above; it does not replace that test.

The p-value is not the probability that either system is better. It does not measure practical value or construct validity.

## Failure-rate bound (candidate)

0 of 200 paired candidate cases failed. With 95% confidence the true rate is at most 1.5% (exact one-sided Clopper-Pearson bound). Zero observed failures do not establish zero risk; the rule of three gives about 1.5%.

## Paired score comparison

A paired score interval needs at least two cases with numeric scores in both runs; found 0.

## Interpretation limits

- The Wilson interval describes sampling uncertainty for these cases; it does not establish that they represent future use.
- McNemar uses discordant, aligned binary outcomes. It does not choose an acceptable error cost or practical improvement threshold.
- The difference interval and the score bootstrap treat cases as independent, representative samples. Repeated or grouped cases need cluster-level resampling (--repeated).
- A verdict is only as good as its margin: the margin must be chosen before seeing results, and changing it afterwards invalidates the verdict.
- An evaluation result does not by itself establish reliability, validity, fairness, or causality.
- Provider errors are shown separately from pass/fail outcomes. Excluding errored pairs may bias a comparison if errors are systematic.
