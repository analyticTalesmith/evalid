# Local evaluation comparison

**Baseline:** baseline
**Candidate:** candidate

## Pass rates

| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 8 | 4 | 0 | 12/12 | 66.7% | 95% [39.1%, 86.2%] |
| candidate | 9 | 3 | 0 | 12/12 | 75.0% | 95% [46.8%, 91.1%] |

## Paired binary comparison

- Aligned, non-error pairs: 12
- Pairs excluded because at least one run errored: 0
- Baseline passed / candidate failed: 1
- Baseline failed / candidate passed: 2
- Observed pass-rate difference (candidate − baseline): +8.3%
- 95% paired-bootstrap interval: [-16.7%, +33.3%]
- Binary resampling: 10,000 iterations; seed 0
- Exact two-sided McNemar p-value: 1

## Plain-language summary

The candidate's observed pass rate was 8.3 percentage points higher than the baseline. The 95% paired-bootstrap interval includes no change, so the observed direction remains uncertain at this level of precision. This comparison uses 12 aligned, non-error case pairs; 0 error pairs were excluded. This interval is separate from the exact McNemar test result shown above; it does not replace that test. No practical decision margin was provided, so this result does not say whether the observed change matters for your use.

The p-value is not the probability that either system is better. It does not measure practical value or construct validity.

## Paired score comparison

- Complete numeric score pairs: 12
- Mean score difference (candidate − baseline): +0.046
- 95% paired-bootstrap percentile interval: [-0.092, +0.183]
- Resampling: case pairs; 10,000 iterations; seed 0

## Interpretation limits

- The Wilson interval describes sampling uncertainty for these cases; it does not establish that they represent future use.
- McNemar uses discordant, aligned binary outcomes. It does not choose an acceptable error cost or practical improvement threshold.
- The paired bootstrap resamples case pairs and depends on them being representative and independent enough for the question.
- An evaluation result does not by itself establish reliability, validity, fairness, or causality.
- Provider errors are shown separately from pass/fail outcomes. Excluding errored pairs may bias a comparison if errors are systematic.
