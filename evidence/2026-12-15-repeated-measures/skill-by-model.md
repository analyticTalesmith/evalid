# Rubric score: `model` × `asset`, on the same cases

**Data:** scores. **Design:** two crossed within-case factors, `model` (2 levels) and `asset` (2 levels); every case ran under every combination. **Analysed:** 100 complete cases.

## In plain language

**The effect differs: the effect of skill instead of no-skill on mean rubric score is 0.03765 smaller on opus-5-6 than on opus-5-5 (95% interval -0.06623 to -0.009073).**

- **What it means:** opus-5-6 and opus-5-5 respond differently to this change, so read its effect at each level (below) rather than one average effect.
- **What it does not mean:** It does not say whether the change helps or hurts on either level; the readings that follow say that. A declared margin does not apply to this difference. It describes these cases; it does not show the result holds for cases unlike these.

**Evidence of improvement: skill on opus-5-5 is better than no-skill on opus-5-5 on mean rubric score, by 0.06927 (95% interval 0.05229 to 0.08625).**

- **What it means:** The data are hard to explain without a real gain; its size is plausibly between 0.05229 and 0.08625.
- **What it does not mean:** It does not show the gain matters in practice unless the lower end is large enough to matter. It describes these cases; it does not show the result holds for cases unlike these.

**Evidence of improvement: skill on opus-5-6 is better than no-skill on opus-5-6 on mean rubric score, by 0.03162 (95% interval 0.00918 to 0.05406).**

- **What it means:** The data are hard to explain without a real gain; its size is plausibly between 0.00918 and 0.05406.
- **What it does not mean:** It does not show the gain matters in practice unless the lower end is large enough to matter. It describes these cases; it does not show the result holds for cases unlike these.

*About this method:* A two-way repeated-measures ANOVA asks whether one factor's effect depends on the level of the other (the interaction), with every case run under every combination. Read the interaction first: if it is detected, the second factor's effect must be read at each level of the first. It assumes the cases are independent and the differences roughly normal. Readings that differ between levels of model are not themselves a test that the effect differs; the interaction test is. The tests, formulas and full output follow.

## Result

The `model` × `asset` interaction: F = 6.834, Greenhouse-Geisser p = 0.0103. The effect of `asset` differs between levels of `model`; read its effect at each level of `model`, not the main effects.

## Cell means

| `model` \ `asset` | no-skill | skill |
|---|---:|---:|
| opus-5-5 | 0.6724 | 0.7417 |
| opus-5-6 | 0.6935 | 0.7251 |

## Difference in differences

How much the effect of `asset` changes from opus-5-5 to opus-5-6: each case's (skill − no-skill) on opus-5-6, minus the same on opus-5-5.

| Estimate (95% interval) | df | p |
|---|---:|---:|
| -0.03765 [-0.06623, -0.009073] | 99 | 0.0103 |

## The effect of `asset` at each level of `model`

skill minus no-skill, with a 95% interval; p-values Holm-adjusted across the 2 levels of `model`.

| `model` | Difference (95% interval) | p | Holm-adjusted p | Result |
|---|---|---:|---:|---|
| opus-5-5 | +0.06927 [+0.05229, +0.08625] | 1.52e-12 | 3.03e-12 | difference detected |
| opus-5-6 | +0.03162 [+0.00918, +0.05406] | 0.00622 | 0.00622 | difference detected |

## Effects

| Effect | F | df | p, Greenhouse-Geisser (ε) | p, Huynh-Feldt (ε) | p, uncorrected | Generalized η² |
|---|---:|---|---|---|---:|---:|
| model | 0.1004 | 1, 99 | 0.752 (1.000) | 0.752 (1.000) | 0.752 | 0.000 |
| asset | 52.2276 | 1, 99 | 1.04e-10 (1.000) | 1.04e-10 (1.000) | 1.04e-10 | 0.042 |
| model × asset | 6.8340 | 1, 99 | 0.0103 (1.000) | 0.0103 (1.000) | 0.0103 | 0.006 |

## Method and limits

- The model × asset interaction was detected: asset's effect differs between levels of model. The main effects average over effects that differ; read the simple effects of asset at each level of model instead.
- Each effect is tested against its own effect-by-case error. Greenhouse-Geisser p-values correct for non-sphericity and are the ones to read; an effect with 1 df needs no correction. Simple effects are Holm-adjusted across the levels of model; intervals are not adjusted.
- Cases missing a combination are left out (complete-case analysis).
- The intervals describe sampling of these cases; they do not establish representativeness, validity or fairness.
