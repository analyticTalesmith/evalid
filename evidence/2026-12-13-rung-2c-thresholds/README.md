# Rung 2c evidence: error-cost profiles and threshold proposals, US-39 (2026-12-13)

**Claim:** A builder can declare an error-cost profile for a scored classifier and see a proposed threshold for every profile, with the declared one marked. The profile is labelled a stakeholder choice, and the bounds are given only for cases that were not used to choose the threshold.
**State:** verified locally on Windows. Synthetic data only. Linux not exercised.

## Checks

[checks.txt](checks.txt): 356 tests pass; ruff and pyright strict are clean.

| US-39 requirement | Evidence |
|---|---|
| State must-never-miss, must-never-falsely-flag, balanced or ranked-not-gated | `--profile` or `metadata.error_cost_profile`. The tool refuses to run with no profile, with mixed profiles, with a conflict (including a holdout's own declaration) or with an unknown name (`test_profile_resolution_refuses_to_guess`, `test_a_holdout_declaring_another_profile_is_refused`) |
| A proposed threshold or review rule shows how the profile affects the recommendation | All four profiles are proposed and the declared one is marked. The declared profile changes the headline rule (`test_the_declared_profile_changes_the_headline`) |
| Profile labelled a stakeholder choice | Report wording is tested; no "best" |
| Invalid and boundary cases | Score text grammar (`1e999`, `inf`, huge integers, `1_000`, `0x10`, full-width digits); no-signal and inverted scores; flag-nothing; exact Youden ties (a property test against `Fraction` arithmetic); exact threshold text; a holdout that shares cases is refused |

## Demonstration

[threshold-run.txt](threshold-run.txt) and [cacao-report.md](cacao-report.md) use the synthetic cacao example (40 positives and 80 negatives for tuning, and a separate 40 + 80 holdout). The profile is must-never-miss, declared in the suite.

| Profile | Threshold | Holdout misses | Holdout false flags | Miss rate up to (95%) |
|---|---:|---:|---:|---:|
| **must-never-miss** | 0.48 | 0 of 40 | 12 of 80 | 7.2% |
| must-never-falsely-flag | 0.7 | 10 of 40 | 1 of 80 | 38.7% |
| balanced | 0.54 | 1 of 40 | 7 of 80 | 11.3% |

Passing the tuning file as its own holdout exits 2: "The holdout shares 120 case IDs with the run".

## Review

A fresh-eyes reviewer found 12 issues. Three of them made the numbers wrong:
- Float Youden ties. The shipped example's "balanced" threshold was 0.48 where the documented rule gives 0.54.
- A holdout that shared every case ID with the tuning run. The first example's files did this, and the report still called them "unseen".
- Thresholds rounded in the printed rule.

All fix-now items are fixed. Two tickets are in the [journal](../../docs/architecture-journal.md). See the [AI review log](../ai-review-log.md).

## Limits

- Binary, one-vs-rest only. Scores are treated as rankings, not probabilities.
- No user-supplied cost matrix, and no recall or precision target (DR-0010 alternatives).
- The holdout check matches case IDs only. It cannot detect the same case under a new ID.
