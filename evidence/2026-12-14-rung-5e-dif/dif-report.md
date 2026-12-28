# Differential item functioning (Mantel-Haenszel)

**Scores:** scores — 12 items scored 0 or 1.
**Groups:** reference **en** (300 complete subjects), focal **es** (300).
**Left out:** 0 subjects in other groups, 0 without a group, 0 without a score on every item, 0 in either group with no scores at all.

## Summary

At the same total score, these items behave differently for es and en:

- **cites-policy:** C (large), Δ -2.29 — harder for es than for en subjects with the same total (Holm-adjusted p 2.82e-05).
- **names-next-step:** B (moderate), Δ +1.15 — easier for es than for en subjects with the same total (Holm-adjusted p 0.229).

## Items

Δ is the ETS delta, −2.35 ln α_MH. Negative Δ: harder for es than for en subjects with the same total; positive: easier.

| Item | en share 1 | es share 1 | α_MH | Δ | 95% interval | MH χ² | p | p (Holm) | ETS |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| answers-question | 0.753 | 0.743 | 0.700 | +0.84 | [-0.21, +1.89] | 2.132 | 0.1443 | 1 | A (negligible) |
| correct-amount | 0.623 | 0.523 | 1.107 | -0.24 | [-1.14, +0.66] | 0.175 | 0.6755 | 1 | A (negligible) |
| correct-dates | 0.563 | 0.510 | 0.874 | +0.32 | [-0.58, +1.21] | 0.346 | 0.5563 | 1 | A (negligible) |
| cites-policy | 0.470 | 0.233 | 2.652 | -2.29 | [-3.25, -1.34] | 22.283 | 2.352e-06 | 2.823e-05 | C (large) |
| names-next-step | 0.633 | 0.647 | 0.612 | +1.15 | [+0.21, +2.09] | 5.345 | 0.02079 | 0.2287 | B (moderate) |
| no-invented-policy | 0.740 | 0.677 | 0.972 | +0.07 | [-0.90, +1.04] | 0.001 | 0.9757 | 1 | A (negligible) |
| asks-for-missing-info | 0.380 | 0.333 | 0.891 | +0.27 | [-0.61, +1.16] | 0.255 | 0.6138 | 1 | A (negligible) |
| polite-tone | 0.833 | 0.813 | 0.775 | +0.60 | [-0.55, +1.75] | 0.832 | 0.3617 | 1 | A (negligible) |
| plain-language | 0.530 | 0.457 | 0.988 | +0.03 | [-0.84, +0.90] | 0.004 | 0.9491 | 1 | A (negligible) |
| right-escalation | 0.290 | 0.253 | 0.723 | +0.76 | [-0.31, +1.83] | 1.667 | 0.1967 | 1 | A (negligible) |
| no-personal-data | 0.780 | 0.710 | 1.045 | -0.10 | [-1.09, +0.88] | 0.010 | 0.9193 | 1 | A (negligible) |
| concise | 0.440 | 0.290 | 1.540 | -1.01 | [-2.00, -0.03] | 3.647 | 0.05616 | 0.5616 | A (negligible) |

The raw shares mix DIF with real differences between the groups; Δ compares subjects with the same total.

## Notes

- DIF means an item behaves differently for the two groups at the same total score. It is not proof of bias: the cause, such as wording, content the groups really differ on, or a judge treating one group's outputs differently, must be judged on the item's content.
- Subjects are matched on the total over all analysed items, including the studied item; an item with large DIF can make others look as if they have DIF in the opposite direction.
- Mantel-Haenszel detects DIF in the same direction at every total score; DIF that reverses with ability can cancel out and look negligible (non-uniform DIF is not tested here).
- ETS categories use each item's own test at 0.05, as ETS does; with many items some B flags arise by chance, so check the Holm-adjusted p before acting on one.

## Method

Mantel-Haenszel common odds ratio over total-score strata (Mantel and Haenszel 1959; Holland and Thayer 1988), with the Robins, Breslow and Greenland (1986) standard error and the continuity-corrected MH χ² on 1 df; Holm adjustment across items. ETS categories (Zieky 1993) use fixed 0.05 levels: A when |Δ| < 1 or the test is not significant; C when |Δ| ≥ 1.5 and significantly above 1; B otherwise. DR-0024 records the reference checks.
