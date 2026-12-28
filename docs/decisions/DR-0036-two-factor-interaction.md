# DR 0036: Two crossed within-case factors: the interaction

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** gap 3 of [the evaluation-facets map](../research/evaluation-facets.md), "does the skill still help on the new model?". Reads the results table of [DR-0034](DR-0034-declared-design-results-table.md); extends `repeated-measures` ([DR-0035](DR-0035-repeated-measures-comparison.md)) to a second `--factor`.

## Context

The question "does this skill still help on Opus 5.6, as it did on 5.5?" is not answered by testing the skill on each model separately. A significant effect on one model and a non-significant one on the other is not by itself evidence that the effects differ: the difference between them is not necessarily significant (Gelman and Stern 2006). The question is the **asset × model interaction**: does the effect of one factor depend on the level of the other? When every case runs under every combination, both factors are within-case, crossed: a two-way repeated-measures design.

## Decision

```
eval-platform repeated-measures ... --factor model --factor asset [--reference no-skill] [--confidence 0.95]
```

Two `--factor` flags give the two-factor analysis. The first factor is the moderator, the second the effect of interest. The report states the effect of the second factor at each level of the first. With `--factor model --factor asset`, it reports "the asset's effect on each model".
- **Baseline:** `--reference` names the second factor's baseline level, so effects read "skill minus no-skill" whatever the row order. Without it, levels keep their order of first appearance. A reference that is not a level of the second factor is refused.
- **No variation:** an effect that every case shows identically (no effect-by-case error) is reported as "no test", and the other effects are still tested.

### Analysis (complete cases; runs averaged as in DR-0034)

| Step | Method | Reference |
|---|---|---|
| Omnibus | Two-way repeated-measures ANOVA. Each effect (A, B, A × B) is tested against its own error term (effect × case). Greenhouse-Geisser and Huynh-Feldt corrections per effect, from that effect's orthonormal contrasts; an effect with 1 df needs none | Maxwell, Delaney and Kelley (2018), ch. 12; as `ez`, `afex`, `rstatix` |
| Effect size | Generalized η² per effect: SS_effect / (SS_effect + SS_case + all effect × case SS), the all-within form (Olejnik and Algina 2003; Bakeman 2005) | |
| Interaction contrast, 2 × 2 | Each case's difference in differences, (A2B2 − A2B1) − (A1B2 − A1B1); its mean, a t interval and the paired t-test. Its t² equals the interaction F | |
| Simple effects, when the second factor has 2 levels | The second factor's effect at each level of the first: mean difference, t interval, paired t, Holm-adjusted across the first factor's levels | |

- **Reading:** the interaction is read first. If it is detected, the main effect of either factor is an average over effects that differ, and the report says to read the simple effects instead.
- **Interval for the 2 × 2 contrast:** the interval answers "how much did the skill's benefit change". A non-detected interaction with a wide interval does not show the benefit is unchanged.

### Pass/fail outcomes

A pass/fail outcome is analysed as 0/1 values, a linear-probability model: the F test on differences of proportions. The standard analysis, a logistic mixed model with a case random intercept, needs iterative fitting that the standard library cannot reasonably provide. The report says the test is approximate, and least reliable with few cases or pass rates near 0% or 100%. It also says the interaction depends on the scale: near a ceiling, the same change in odds is a smaller change in percentage points (80% to 95% against 90% to 99%), so a ceiling can produce or hide an interaction in points. A check on the log-odds scale is ticketed with the logistic model. With runs, the outcome is each case's share of runs passed, as in DR-0035.

## Alternatives rejected

- **Separate tests per model, compared by eye:** the difference between "significant" and "not significant" is not necessarily itself significant (Gelman and Stern 2006).
- **A linear mixed model:** handles incomplete data and between-case factors, but needs REML. A random-intercept-only model pools one residual error and matches these tests only under compound symmetry; it reproduces them generally only with a random slope for each effect. The corrected two-way RM ANOVA tests each effect against its own error directly.
- **Logistic GLMM for pass/fail:** the right model, but not feasible without a numerical library. Ticketed with the mixed model.
- **More than two factors:** the same arithmetic extends, but the report would need higher-order interactions. Not needed by the questions mapped so far.

## Limits

- Within-case factors only, complete cases only.
- Simple effects are reported only when the second factor has two levels. With more, run `repeated-measures` on one factor at each level of the other, and adjust.
- **Checks:** the F, df and p of each effect are checked against statsmodels `AnovaRM` (two within factors). Each effect's ε is checked against a NumPy eigenvalue computation on Kronecker-product Helmert contrasts. In a 2 × 2 design, the interaction F is checked as the squared t of the difference in differences. No printed worked example with complete raw data and per-effect ε was found.
