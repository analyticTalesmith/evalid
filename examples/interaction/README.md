# Interaction example: does the skill still help on the new model? (DR-0036)

A support skill was tuned on `opus-5-5`. Before production moves to `opus-5-6`, the team runs its 100-case suite under both models, with and without the skill. Every case runs under all four combinations, so `model` and `asset` are **two crossed within-case factors**. [scores.csv](scores.csv) has one rubric score per case, model and asset; the data are synthetic ([generate.py](generate.py)).

```
uv run evalid repeated-measures --data examples/interaction/scores.csv --factor model --factor asset --outcome number --metric "rubric score" --output reports/skill-by-model.md
```

The first `--factor` is the moderator and the second is the effect of interest. The report reads "the effect of `asset` at each level of `model`".

## The answer

**The interaction comes first:** F = 6.83 on 1 and 99 df, p = 0.010. The skill's benefit differs between the two models, so the averaged main effect of `asset` is not the answer.

| | no-skill | skill | Skill's effect [95%], Holm-adjusted p |
|---|---:|---:|---|
| opus-5-5 | 0.672 | 0.742 | +0.069 [+0.052, +0.086], p 3.0e-12 |
| opus-5-6 | 0.694 | 0.725 | +0.032 [+0.009, +0.054], p 0.006 |

- **Difference in differences:** the skill's benefit is 0.038 lower on opus-5-6 [0.009, 0.066 lower]. Each case contributes its own (skill − no-skill on 5.6) − (skill − no-skill on 5.5), so case difficulty cancels.
- **The skill still helps on opus-5-6,** by about half as much.

## The trap this avoids

Testing the skill separately on each model, and saying "it helps on 5.5 but not on 5.6" when only one test is significant, compares a significant result with a non-significant one. That difference is not necessarily itself significant (Gelman and Stern 2006). The interaction tests the change in the skill's effect directly, and its interval says how large that change could be.
