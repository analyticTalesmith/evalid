# Local evaluation comparison

## Gate settings

- Consumer: meal-planner-constraints
- Config: eval-gate.toml
- Margin: 2.0 percentage points
- Design: one run per case
- Confidence level: 95%
- Gate result: blocked

**Baseline:** baseline-constraints
**Candidate:** bad-constraints

## Decision

**Verdict: Regressed**

- Margin: 2.0 percentage points, as declared for this run
- Pass-rate difference (candidate − baseline): -6.0%, 95% interval [-10.2%, -2.8%]
- The 95% interval lies entirely below no change: the data indicate the candidate is worse.

## Pass rates

| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |
|---|---:|---:|---:|---:|---:|---:|
| baseline-constraints | 200 | 0 | 0 | 200/200 | 100.0% | 95% [98.1%, 100.0%] |
| bad-constraints | 188 | 12 | 0 | 200/200 | 94.0% | 95% [89.8%, 96.5%] |

## Paired binary comparison

- Aligned, non-error pairs: 200
- Pairs excluded because at least one run errored: 0
- Baseline passed / candidate failed: 12
- Baseline failed / candidate passed: 0
- Observed pass-rate difference (candidate − baseline): -6.0%
- 95% interval for the difference: [-10.2%, -2.8%] (Newcombe hybrid score interval (paired, method 10))
- Exact two-sided McNemar p-value: 0.000488281

## What changed

Each row is a diagnostic lead, not a proven cause. Confirm a lead with a targeted rerun or an ablation of the suspected change.

| Tag | Cases | Regressed | Improved | Baseline pass rate | Candidate pass rate |
|---|---:|---:|---:|---:|---:|
| (untagged) | 200 | 12 | 0 | 100% | 94% |

**Regressed cases** (12):

- allergy-009: 100% -> 0%
- allergy-015: 100% -> 0%
- allergy-018: 100% -> 0%
- allergy-020: 100% -> 0%
- allergy-023: 100% -> 0%
- allergy-042: 100% -> 0%
- allergy-061: 100% -> 0%
- allergy-076: 100% -> 0%
- allergy-078: 100% -> 0%
- allergy-087: 100% -> 0%
- allergy-141: 100% -> 0%
- allergy-175: 100% -> 0%

## Plain-language summary

The candidate's observed pass rate was 6.0 percentage points lower than the baseline. The 95% interval lies entirely below no change: the data indicate the candidate is worse. This comparison uses 200 aligned, non-error case pairs; 0 error pairs were excluded. The difference interval is separate from the exact McNemar test result shown above; it does not replace that test.

The p-value is not the probability that either system is better. It does not measure practical value or construct validity.

## Failure-rate bound (candidate)

12 of 200 paired candidate cases failed. With 95% confidence the true rate is at most 9.5% (exact one-sided Clopper-Pearson bound).

## Paired score comparison

- Complete numeric score pairs: 200
- Mean score difference (candidate − baseline): -0.060
- 95% paired-bootstrap percentile interval: [-0.095, -0.030]
- Resampling: case pairs; 10,000 iterations; seed 0

## Interpretation limits

- The Wilson interval describes sampling uncertainty for these cases; it does not establish that they represent future use.
- McNemar uses discordant, aligned binary outcomes. It does not choose an acceptable error cost or practical improvement threshold.
- The difference interval and the score bootstrap treat cases as independent, representative samples. Repeated or grouped cases need cluster-level resampling (--repeated).
- A verdict is only as good as its margin: the margin must be chosen before seeing results, and changing it afterwards invalidates the verdict.
- An evaluation result does not by itself establish reliability, validity, fairness, or causality.
- Provider errors are shown separately from pass/fail outcomes. Excluding errored pairs may bias a comparison if errors are systematic.
