# Local evaluation comparison

## Gate settings

- Consumer: meal-planner-bad-pooled
- Config: bad-pooled.toml
- Margin: 2.0 percentage points
- Design: one run per case
- Confidence level: 95%
- Gate result: passed

**Baseline:** baseline-all
**Candidate:** bad-all

## Decision

**Verdict: Not worse (within the margin)**

- Margin: 2.0 percentage points, as declared for this run
- Pass-rate difference (candidate − baseline): +2.5%, 95% interval [-1.3%, +6.4%]
- The 95% interval rules out a decline larger than the predeclared margin of 2.0 percentage points: the candidate is not worse by more than the margin.

## Pass rates

| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |
|---|---:|---:|---:|---:|---:|---:|
| baseline-all | 290 | 30 | 0 | 320/320 | 90.6% | 95% [86.9%, 93.4%] |
| bad-all | 298 | 22 | 0 | 320/320 | 93.1% | 95% [89.8%, 95.4%] |

## Paired binary comparison

- Aligned, non-error pairs: 320
- Pairs excluded because at least one run errored: 0
- Baseline passed / candidate failed: 14
- Baseline failed / candidate passed: 22
- Observed pass-rate difference (candidate − baseline): +2.5%
- 95% interval for the difference: [-1.3%, +6.4%] (Newcombe hybrid score interval (paired, method 10))
- Exact two-sided McNemar p-value: 0.242985

## What changed

Each row is a diagnostic lead, not a proven cause. Confirm a lead with a targeted rerun or an ablation of the suspected change.

| Tag | Cases | Regressed | Improved | Baseline pass rate | Candidate pass rate |
|---|---:|---:|---:|---:|---:|
| (untagged) | 320 | 14 | 22 | 91% | 93% |

**Regressed cases** (14):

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
- servings-100: 100% -> 0%
- servings-116: 100% -> 0%

**Improved cases** (22):

- servings-014: 0% -> 100%
- servings-015: 0% -> 100%
- servings-021: 0% -> 100%
- servings-032: 0% -> 100%
- servings-037: 0% -> 100%
- servings-060: 0% -> 100%
- servings-067: 0% -> 100%
- servings-080: 0% -> 100%
- servings-082: 0% -> 100%
- servings-084: 0% -> 100%
- servings-085: 0% -> 100%
- servings-088: 0% -> 100%
- servings-092: 0% -> 100%
- servings-098: 0% -> 100%
- servings-099: 0% -> 100%
- servings-106: 0% -> 100%
- servings-107: 0% -> 100%
- servings-109: 0% -> 100%
- servings-110: 0% -> 100%
- servings-115: 0% -> 100%
- servings-117: 0% -> 100%
- servings-118: 0% -> 100%

## Plain-language summary

The candidate's observed pass rate was 2.5 percentage points higher than the baseline. The 95% interval rules out a decline larger than the predeclared margin of 2.0 percentage points: the candidate is not worse by more than the margin. This comparison uses 320 aligned, non-error case pairs; 0 error pairs were excluded. The difference interval is separate from the exact McNemar test result shown above; it does not replace that test.

The p-value is not the probability that either system is better. It does not measure practical value or construct validity.

## Failure-rate bound (candidate)

22 of 320 paired candidate cases failed. With 95% confidence the true rate is at most 9.7% (exact one-sided Clopper-Pearson bound).

## Paired score comparison

- Complete numeric score pairs: 320
- Mean score difference (candidate − baseline): +0.025
- 95% paired-bootstrap percentile interval: [-0.013, +0.062]
- Resampling: case pairs; 10,000 iterations; seed 0

## Interpretation limits

- The Wilson interval describes sampling uncertainty for these cases; it does not establish that they represent future use.
- McNemar uses discordant, aligned binary outcomes. It does not choose an acceptable error cost or practical improvement threshold.
- The difference interval and the score bootstrap treat cases as independent, representative samples. Repeated or grouped cases need cluster-level resampling (--repeated).
- A verdict is only as good as its margin: the margin must be chosen before seeing results, and changing it afterwards invalidates the verdict.
- An evaluation result does not by itself establish reliability, validity, fairness, or causality.
- Provider errors are shown separately from pass/fail outcomes. Excluding errored pairs may bias a comparison if errors are systematic.
