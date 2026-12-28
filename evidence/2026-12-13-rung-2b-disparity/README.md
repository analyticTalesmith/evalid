# Rung 2b evidence: subgroup disparity, US-43 (2026-12-13)

**Claim:** A builder can compare pass rates across declared subgroups against a reference group, with intervals, multiplicity control and a four-fifths screen that is labelled a heuristic and never clears a subgroup the data cannot support.
**State:** verified locally on Windows (Python 3.14.7). Synthetic data only. Linux not exercised.

## Checks

[checks.txt](checks.txt): 318 tests pass; ruff and pyright strict clean.

| US-43 scenario | Evidence |
|---|---|
| Report subgroup rates and disparities | Count, pass rate and Wilson interval per subgroup; difference and ratio against the reference with intervals; Fisher exact p-values, Holm-adjusted, method named (`test_disparity.py`, `test_disparity_cli.py`) |
| Label the four-fifths screen; do not clear small groups | Heuristic wording tested; clearing needs the whole ratio interval at or above 0.8; small groups are under-powered (`test_a_small_group_with_a_high_rate_is_not_cleared`) |

Reference checks (tolerances in [statistical-methods.md](../../docs/statistical-methods.md#reference-checks-dr-0006)): Fisher against SciPy; Newcombe difference against statsmodels and the published 56/70 vs 48/80 example (0.0524 to 0.3339); score ratio interval against statsmodels, and where statsmodels' root search fails (either group at 100%), against the score equation with the statistic checked against statsmodels' score test. The reviewer independently confirmed agreement over 4,000 random tables.

## Demonstration

[disparity-run.txt](disparity-run.txt) and [dialect-groups-report.md](dialect-groups-report.md), reference `group-a` (160/200):

- `group-b` 54/100: ratio 0.675 [0.548, 0.807], **below four-fifths**; the interval reaches 0.807, which the report notes.
- `group-c` 190/200: ratio 1.187 [1.105, 1.291], **cleared by screen**, with "not evidence of no disparity".
- `group-d` 10/12: ratio 1.042 [0.686, 1.226], **under-powered**. A first draft using the Katz interval (lower limit 0.80) would have cleared it.

## Review

A fresh-eyes reviewer confirmed the statistics and found 9 labelling and wording issues, including raw labels in explanations (in the US-42 report too) and "under-powered" applied to 100,000-case groups. All fix-now items fixed; two tickets in the [journal](../../docs/architecture-journal.md). See the [AI review log](../ai-review-log.md).

## Limits

- Subgroups are declared labels on test cases, not measured demographics of users.
- Pass is treated as the favourable outcome; other outcomes are not examined.
- Intervals are not adjusted across subgroups; only p-values are (DR-0009).
- No disparity gate yet.
