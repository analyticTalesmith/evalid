# Evidence: conditions compared on the same cases, the interaction, and plain-language readings (2026-12-15)

**Claim:** `eval-platform repeated-measures` compares two or more levels of a within-case factor, for example models on one suite.
- **Input:** a long-format results table whose factors are declared ([DR-0034](../../docs/decisions/DR-0034-declared-design-results-table.md)), from a CSV or from Promptfoo exports.
- **One factor** ([DR-0035](../../docs/decisions/DR-0035-repeated-measures-comparison.md)):
  - pass/fail gets Cochran's Q and pairwise exact McNemar tests;
  - numbers get repeated-measures ANOVA with Greenhouse-Geisser and Huynh-Feldt corrections, generalized η², and Friedman's test with Kendall's W, plus pairwise paired t-tests;
  - pairs are Holm-adjusted, against a predeclared reference or across all pairs.
- **Two factors** ([DR-0036](../../docs/decisions/DR-0036-two-factor-interaction.md)): a two-way RM ANOVA with per-effect corrections, the 2 × 2 difference in differences, and simple effects. This answers "does the skill still help on the new model?".
- **Plain language** ([DR-0037](../../docs/decisions/DR-0037-plain-language-reading.md), US-37): each report, and the `means` report, opens with a reading of each comparison:
  - improvement, degradation, not worse than a declared margin, or inconclusive;
  - what it means and does not mean;
  - when the method applies.
  "Not detected" is never written as "no difference".

**State:** verified locally on Windows.

## Checks

[checks.txt](checks.txt): the full suite, ruff and pyright strict.
- **One factor:** checked against statsmodels `AnovaRM` (F, df, p) and `cochrans_q`, and SciPy `friedmanchisquare` with ties. Also against:
  - a NumPy eigenvalue Greenhouse-Geisser ε;
  - Kendall's W from rank-sum deviations;
  - the hand formula on RVAideMemoire's Cochran data (Q = 196/18);
  - rstatix's printed ε pair for `selfesteem` (Huynh-Feldt 0.69 → 0.774).
  With k = 2 it reduces to the paired t-test.
- **Two factors:** checked against statsmodels `AnovaRM` with two within factors, a NumPy eigenvalue ε per effect (Kronecker Helmert contrasts), and a NumPy sum-of-squares split for generalized η². The interaction F equals the squared t of the difference in differences.
- **No printed worked example** with complete raw data and ε was found for either design; this is recorded in the DRs.

## Run

[run.txt](run.txt). Reports from the examples in [`examples/repeated-measures/`](../../examples/repeated-measures/README.md) and [`examples/interaction/`](../../examples/interaction/README.md):
- **[models-pass.md](models-pass.md):** four models, four Promptfoo exports, pass/fail.
  - Two errored rows leave out two cases.
  - Q = 50.6, p = 5.9e-11.
  - Against `opus-5-5`, only `llama-local` differs (−27.1 points).
- **[models-score.md](models-score.md):** the same design as a CSV rubric score, with `--better higher --margin 0.02`.
  - F = 58.3, Greenhouse-Geisser p = 3.9e-30.
  - `opus-5-6` is read as "not worse by more than the margin"; its interval runs from −0.011 to +0.029.
  - `vendor-x` and `llama-local` are read as degradations.
- **[skill-by-model.md](skill-by-model.md):** the skill on two models, with `--reference no-skill`.
  - The interaction is detected, p = 0.010.
  - The skill adds +0.069 on `opus-5-5` but +0.032 on `opus-5-6`.
  - The plain-language reading says "the effect differs": the skill's effect is 0.038 smaller on the new model [0.009, 0.066]. It is not called a degradation, and both simple effects read as improvements.
- **Refusals (exit 2):**
  - the same export given as two levels, so results would be pooled;
  - `--file-factor` with one unnamed export;
  - `--better lower` for a pass rate.
