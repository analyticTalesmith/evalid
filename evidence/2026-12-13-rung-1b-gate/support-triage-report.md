# Local evaluation comparison

## Gate settings

- Consumer: support-triage
- Config: eval-gate.toml
- Margin: 5.0 percentage points
- Design: repeated runs per case
- Confidence level: 95%
- Gate result: blocked

**Baseline:** baseline
**Candidate:** candidate

## Decision

**Verdict: Regressed**

- Margin: 5.0 percentage points, as declared for this run
- Pass-rate difference (candidate − baseline): -20.0%, 95% interval [-31.7%, -8.3%]
- The 95% interval lies entirely below no change: the data indicate the candidate is worse.

## Pass rates

| Run | Passes | Failures | Errors | Evaluated | Pass rate | Wilson interval |
|---|---:|---:|---:|---:|---:|---:|
| baseline | 107 | 13 | 0 | 120/120 | 89.2% | pooled over repeats; see Decision for the mean per-case rate |
| candidate | 83 | 37 | 0 | 120/120 | 69.2% | pooled over repeats; see Decision for the mean per-case rate |

## Paired binary comparison

- Aligned, non-error cases: 30
- Cases excluded because at least one run errored: 0
- Observed pass-rate difference (candidate − baseline): -20.0%
- 95% interval for the difference: [-31.7%, -8.3%] (case-level cluster bootstrap of the mean per-case pass rate (percentile; 10,000 iterations, seed 7))
- McNemar does not apply: it assumes one outcome per case, and each case ran several times.

## Repeated runs

- Sampling unit: the case. 30 cases; 120 observations in the baseline and 120 in the candidate.
- Each case's repeats are resampled together, so correlated repeats do not shrink the interval.
- Cases excluded because every observation in a run errored: 0

## Flakiness

A case is flaky when its repeats disagree: some pass and some fail.

| Run | Flaky cases | Flaky rate (of repeated cases) |
|---|---:|---:|
| Baseline | 12 | 40% |
| Candidate | 21 | 70% |

- Flaky in the baseline: ticket-000, ticket-004, ticket-005, ticket-008, ticket-014, ticket-015, ticket-017, ticket-018, ticket-021, ticket-024, ticket-026, ticket-028
- Flaky in the candidate: ticket-000, ticket-001, ticket-002, ticket-004, ticket-005, ticket-006, ticket-007, ticket-008, ticket-009, ticket-010, ticket-013, ticket-014, ticket-015, ticket-016, ticket-019, ticket-020, ticket-022, ticket-023, ticket-025, ticket-026, ticket-029

## What changed

Each row is a diagnostic lead, not a proven cause. Confirm a lead with a targeted rerun or an ablation of the suspected change.

| Tag | Cases | Regressed | Improved | Baseline pass rate | Candidate pass rate |
|---|---:|---:|---:|---:|---:|
| escalation | 10 | 10 | 0 | 95% | 45% |
| refund | 10 | 5 | 1 | 88% | 72% |
| billing | 10 | 2 | 3 | 85% | 90% |

**Regressed cases** (17):

- ticket-010 [escalation]: 100% -> 25%
- ticket-020 [refund]: 100% -> 25%
- ticket-022 [escalation]: 100% -> 25%
- ticket-028 [escalation]: 75% -> 0%
- ticket-001 [escalation]: 100% -> 50%
- ticket-004 [escalation]: 75% -> 25%
- ticket-016 [escalation]: 100% -> 50%
- ticket-025 [escalation]: 100% -> 50%
- ticket-002 [refund]: 100% -> 75%
- ticket-006 [billing]: 100% -> 75%
- ticket-007 [escalation]: 100% -> 75%
- ticket-009 [billing]: 100% -> 75%
- ticket-013 [escalation]: 100% -> 75%
- ticket-019 [escalation]: 100% -> 75%
- ticket-023 [refund]: 100% -> 75%
- ticket-026 [refund]: 75% -> 50%
- ticket-029 [refund]: 100% -> 75%

**Improved cases** (4):

- ticket-021 [billing]: 50% -> 100%
- ticket-017 [refund]: 75% -> 100%
- ticket-018 [billing]: 75% -> 100%
- ticket-024 [billing]: 75% -> 100%

## Plain-language summary

The candidate's observed pass rate was 20.0 percentage points lower than the baseline. The 95% interval lies entirely below no change: the data indicate the candidate is worse. This comparison uses 30 aligned, non-error case pairs; 0 error pairs were excluded.

## Failure-rate bound (candidate)

22 of 30 candidate cases failed at least once across their repeats. With 95% confidence the true rate is at most 86.0% (exact one-sided Clopper-Pearson bound).

## Paired score comparison

A paired score interval needs at least two cases with numeric scores in both runs; found 0.

## Interpretation limits

- The Wilson interval describes sampling uncertainty for these cases; it does not establish that they represent future use.
- McNemar uses discordant, aligned binary outcomes. It does not choose an acceptable error cost or practical improvement threshold.
- Repeats of a case were resampled together. The percentile cluster bootstrap is approximate and slightly optimistic below about 40 cases; no repeated-run verdict is given below 20 cases.
- A verdict is only as good as its margin: the margin must be chosen before seeing results, and changing it afterwards invalidates the verdict.
- An evaluation result does not by itself establish reliability, validity, fairness, or causality.
- Provider errors are shown separately from pass/fail outcomes. Excluding errored pairs may bias a comparison if errors are systematic.
