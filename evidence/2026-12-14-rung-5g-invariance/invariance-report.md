# Measurement invariance (multi-group 2PL)

**Scores:** scores — 8 items scored 0 or 1.
**Groups:** reference **en** (400 subjects), focal **es** (400).
**Left out:** 0 in other groups, 0 without a group, 0 in either group with no scores; 0 kept with some items missing; 0 blank scores.

## Summary

Invariance is rejected: some items do not measure the same way in en and es, so a difference in their total scores may reflect the items rather than the groups. Items that behave differently (Holm p < 0.05): cites-policy, plain-language. Holding only the 6 anchor items equal, es's mean ability is -0.36 reference SDs (SE 0.09); that comparison rests on the anchors themselves being invariant, and they were chosen from these data.

## Models

| Model | Parameters | Log-likelihood | AIC | BIC |
|---|---:|---:|---:|---:|
| Configural (a and b free) | 32 | -3677.30 | 7418.60 | 7568.51 |
| Metric (equal a) | 25 | -3696.36 | 7442.73 | 7559.84 |
| Scalar (equal a and b) | 18 | -3713.00 | 7462.00 | 7546.33 |

| Test | χ² | df | p | At 0.05 |
|---|---:|---:|---:|---|
| Metric against configural | 38.13 | 7 | 2.86e-06 | rejected |
| Scalar against metric | 33.28 | 7 | 2.35e-05 | rejected |

Metric invariance means each item separates abilities equally sharply in both groups; scalar invariance adds that each item is equally hard at the same ability. The reference group's ability has mean 0 and SD 1. With 6 anchor items held equal (answers-question, correct-amount, correct-dates, names-next-step, right-escalation, asks-for-missing-info), es's mean is -0.36 (SE 0.09) and its SD 1.04 (SE 0.10), in reference SDs.

## Items

Each row tests that item's a and b for es against the anchor items left after the first stage (likelihood-ratio test on 2 df, Holm-adjusted across items; see the notes on purification). Gap in P(1): es minus en chance of scoring 1 at the same ability, averaged over es's abilities; negative means harder for es. The absolute gap also counts differences that change direction with ability.

| Item | en share 1 | es share 1 | a (en / es) | b (en / es) | Gap in P(1) | Absolute gap | χ² | p (Holm) |
|---|---:|---:|---|---|---:|---:|---:|---:|
| answers-question | 0.775 | 0.723 | 1.35 / 1.75 | -1.21 / -1.22 | +0.027 | 0.040 | 2.09 | 1 |
| correct-amount | 0.608 | 0.505 | 1.99 / 1.43 | -0.36 / -0.39 | +0.007 | 0.048 | 1.62 | 1 |
| correct-dates | 0.522 | 0.425 | 1.02 / 1.36 | -0.11 / -0.04 | -0.027 | 0.047 | 1.63 | 1 |
| cites-policy | 0.383 | 0.147 | 1.05 / 1.28 | 0.56 / 1.42 | -0.166 | 0.166 | 34.52 | 2.55e-07 |
| names-next-step | 0.642 | 0.552 | 1.00 / 0.84 | -0.71 / -0.65 | -0.019 | 0.028 | 0.91 | 1 |
| right-escalation | 0.275 | 0.215 | 1.52 / 1.87 | 0.90 / 0.70 | +0.016 | 0.028 | 0.86 | 1 |
| plain-language | 0.515 | 0.475 | 1.74 / 0.27 | -0.06 / 0.02 | +0.060 | 0.217 | 32.40 | 6.44e-07 |
| asks-for-missing-info | 0.297 | 0.230 | 0.96 / 0.85 | 1.06 / 1.29 | -0.014 | 0.017 | 0.41 | 1 |

## Notes

- Items are tested in two stages: first each against all others as anchors, then, after items flagged in the first stage are freed, each against the remaining anchors. One purification step reduces, but does not remove, the risk that DIF in some items masks or mimics DIF in others.
- A test that does not reject is not proof of invariance: with few subjects, real differences go undetected.
- Both groups are assumed to share one ability dimension with items independent given ability; neither is tested here.

## Method

Two-group 2PL by marginal maximum likelihood (DR-0025 quadrature and optimiser), reference ability N(0, 1) and focal ability N(μ, σ²): configural (all item parameters free per group, both N(0, 1)), metric (equal a; σ free), scalar (equal a and b; μ and σ free), and per-item likelihood-ratio tests (Thissen, Steinberg and Wainer 1988) with one purification step. DR-0026 records the reference checks.
