# Subgroup disparity check

**Run:** dialect-groups

## What was compared

- Attribute: dialect
- Reference group: group-a
- Outcome: passing a case, treated as the favourable outcome.
- Subgroups come from the labels in the export; they are declared test groups, not measured demographics of real users.

## Pass rate by subgroup

| Subgroup | Cases | Errors excluded | Passes | Pass rate (95% Wilson interval) |
|---|---:|---:|---:|---:|
| group-a (reference) | 200 | 0 | 160 | 80.0% [73.9%, 85.0%] |
| group-b | 100 | 0 | 54 | 54.0% [44.3%, 63.4%] |
| group-c | 200 | 0 | 190 | 95.0% [91.0%, 97.3%] |
| group-d | 12 | 0 | 10 | 83.3% [55.2%, 95.3%] |

## Each subgroup against the reference

| Subgroup | Difference (95% interval) | Ratio (95% interval) | Fisher p | Holm-adjusted p | Four-fifths screen |
|---|---:|---:|---:|---:|---|
| group-b | -26.0% [-36.9%, -14.8%] | 0.675 [0.548, 0.807] | 5.88e-06 | 1.76e-05 | Below four-fifths |
| group-c | +15.0% [+8.7%, +21.5%] | 1.187 [1.105, 1.291] | 6.74e-06 | 1.76e-05 | Cleared by screen |
| group-d | +3.3% [-25.2%, +16.8%] | 1.042 [0.686, 1.226] | 1 | 1 | Under-powered |

## What the results support

- **group-b:** 'group-b' passes at 0.675 times the reference rate (95% interval 0.548 to 0.807), below four-fifths. The four-fifths rule is a screening heuristic, not a legal or statistical determination: it flags this subgroup for review. The interval reaches 0.807, so these cases do not confirm that the ratio is below four-fifths. The rate difference is significant after Holm adjustment (p = 1.76e-05).
- **group-c:** The whole 95% interval 1.105 to 1.291 for 'group-c' is at or above four-fifths, so the screen does not flag it. This is not evidence of no disparity. The rate difference is significant after Holm adjustment (p = 1.76e-05).
- **group-d:** 'group-d' passes at 1.042 times the reference rate, but the 95% interval 0.686 to 1.226 includes both parity and values below four-fifths: under-powered, too few cases to clear or flag. The rate difference is not significant after Holm adjustment (p = 1); that is not evidence the rates are equal.

## Interpretation limits

- The four-fifths screen is a screening heuristic, not a legal or statistical determination. It compares pass rates only.
- A subgroup is cleared by the screen only when its whole ratio interval is at or above 0.8. If the estimate is at or above 0.8 but the interval reaches below it, the subgroup is not cleared: under-powered when the interval also includes parity (too few cases), otherwise not cleared (a real gap near the threshold).
- No result here demonstrates fairness. Cleared by the screen means only that the pass-rate ratio is shown to be at least four-fifths; a real gap can remain, and other outcomes and groups are not examined.
- Differences use the Newcombe hybrid score interval and ratios the Miettinen-Nurminen score interval, for independent groups. P-values use Fisher's exact test, Holm-adjusted across subgroups. Intervals are not adjusted across subgroups.
- Pass-rate gaps show that outcomes differ for these cases; they do not show why, or how the system treats real people in these groups.
