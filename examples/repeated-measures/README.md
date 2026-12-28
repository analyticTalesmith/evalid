# Repeated-measures example: four models on one suite (DR-0034, DR-0035)

A support assistant's 120-case suite runs under four models through one gateway:
- the production model `opus-5-5`;
- its successor `opus-5-6`;
- another vendor's `vendor-x`;
- a local `llama-local`.

Every model answers every case, so the design is **one within-case factor (model) with four levels**: each case is a block, and its own control. `evalid anova` would be wrong here, because it assumes each model had its own cases. The data are synthetic; [generate.py](generate.py) makes them.

## Pass/fail, from four Promptfoo exports

Each export is one level of the factor `model`:

```
uv run evalid repeated-measures --promptfoo opus-5-5=examples/repeated-measures/opus-5-5.json --promptfoo opus-5-6=examples/repeated-measures/opus-5-6.json --promptfoo vendor-x=examples/repeated-measures/vendor-x.json --promptfoo llama-local=examples/repeated-measures/llama-local.json --file-factor model --factor model --outcome pass-fail --reference opus-5-5 --output reports/models-pass.md
```

- **Left out:** two `llama-local` rows errored, so those two cases are left out of every model's analysis. 118 complete cases remain, and the report counts what was left out.
- **Overall:** Cochran's Q = 50.6 on 3 df, p = 5.9e-11, so the pass rates are not all equal.
- **Pairs:** `--reference opus-5-5` was chosen before looking, so the family is each other model against production: three comparisons, Holm-adjusted.

| Against opus-5-5 | Pass-rate difference [95%] | Holm-adjusted p |
|---|---|---:|
| opus-5-6 | +5.9 points [−2.8, +14.7] | 0.496 |
| vendor-x | −2.5 points [−11.6, +6.5] | 0.711 |
| llama-local | −27.1 points [−36.0, −17.4] | 5.6e-07 |

## A rubric score, from a long-format CSV

[quality.csv](quality.csv) has one row per case and model: `case_id`, `model`, `outcome`. Its `suite` column has one value, so it is ignored. A column that took two values for one case under one model, such as a second prompt, would be refused until declared with `--factor`, because its results would otherwise be pooled.

```
uv run evalid repeated-measures --data examples/repeated-measures/quality.csv --factor model --outcome number --metric "rubric score" --reference opus-5-5 --output reports/models-score.md
```

- **Overall:** repeated-measures ANOVA, F = 58.3 on 3 and 357 df. Greenhouse-Geisser ε is 0.979 and the corrected p = 3.9e-30. Generalized η² is 0.102: differences between models account for about a tenth of all score variation, including the differences between cases. Friedman's rank test agrees (χ² 98.5, Kendall's W 0.27).
- **Pairs:**

| Against opus-5-5 | Mean difference [95%] | Holm-adjusted p |
|---|---|---:|
| opus-5-6 | +0.009 [−0.011, +0.029] | 0.365 |
| vendor-x | −0.023 [−0.042, −0.004] | 0.038 |
| llama-local | −0.112 [−0.133, −0.091] | 9.7e-19 |

## Reading it for the Opus 5.5 to 5.6 decision

- **No regression was detected** for opus-5-6, on either outcome.
- **That is not evidence that it is no worse.** The intervals still allow a pass rate 2.8 points lower and a score 0.011 lower.
- **To show it is not worse,** declare the largest acceptable loss before the run and test against it. `evalid compare --margin` does that for two versions' pass rates. A non-inferiority test for scores is ticketed.
- **vendor-x:** its score is lower by an amount the pass/fail outcome could not detect. In these exports a case passes when its score is at least 0.6, and a continuous outcome is more sensitive than a threshold applied to it.
