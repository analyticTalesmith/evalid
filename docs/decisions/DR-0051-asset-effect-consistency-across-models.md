# DR 0051: Is an asset's effect consistent across models?

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** US-47, the last part of the 1.0 gap "does it still hold?" ([evalid.md](../product/evalid.md), section 3). Reads the results table of [DR-0034](DR-0034-declared-design-results-table.md), and the Promptfoo matrix of [DR-0050](DR-0050-run-the-matrix-elsewhere.md).

## The question

One prompt, skill or workflow (the asset) ships to three or more models. Does it help each of them by about the same amount, so it can be configured once, or does it need tuning per model? Testing the asset on each model separately does not answer this: a significant effect on one model and a non-significant one on another is not evidence that the effects differ (Gelman and Stern 2006). With two models, DR-0036's 2 × 2 interaction contrast answers it, and `consistency` refuses two models with a pointer there.

## Decision

```
evalid consistency (--data RESULTS.csv | --promptfoo [LEVEL=]PATH ...)
                   --factor MODEL --factor ASSET --reference BASELINE
                   --outcome pass-fail|number [--metric NAME] [--confidence 0.95]
```

Same inputs as `repeated-measures`. The first factor is the moderator (the model) with at least three levels. The second is the asset, with exactly two levels; `--reference` names the one without it, so every effect reads "with the asset minus without". Each model's effect is computed from each case's difference (runs averaged, as in DR-0034).

### Two designs, named in the report

- **Same cases** (the usual one; every case ran under every model). The model effects are correlated, because they share cases.
- **Different cases**: every case ran under one model only, with and without the asset. The model effects are independent.

The design is decided from the data: different cases when no case appears under two models, otherwise same cases with the complete cases kept (DR-0034).

### Per-model effects

Each model's mean difference with a *t* interval and a paired *t*-test, Holm-adjusted across the models, as DR-0036's simple effects.

### Is the effect the same on every model? (the interaction)

- **Same cases:** the asset × model interaction from DR-0036's two-way repeated-measures ANOVA, with case as the blocking factor and Greenhouse-Geisser and Huynh-Feldt corrections. It is the one-way repeated-measures ANOVA of the per-case differences across models.
- **Different cases:** Cochran's *Q* test of heterogeneity, Σ *w*ⱼ(θ̂ⱼ − θ̄)² with *w*ⱼ = 1/*v*ⱼ, on *k* − 1 degrees of freedom.

### How much does the effect vary between models? (τ)

τ is the standard deviation of the true effect across models, corrected for sampling error: the spread that is left once each model's estimation noise is taken out.
- **Point estimate:** DerSimonian and Laird (1986), τ̂² = max(0, (*Q* − (*k* − 1)) / (Σ*w* − Σ*w*²/Σ*w*)).
- **Interval (different cases):** the Q-profile interval (Viechtbauer 2007). It holds the τ² values where the generalized *Q*(τ²) = Σ (θ̂ⱼ − θ̄(τ²))²/(*v*ⱼ + τ²) lies between the χ²ₖ₋₁ quantiles. Both bounds are 0 when *Q*(0) falls below the lower quantile.
- **Same cases:** the effects share cases, so their sampling errors are correlated. Assuming sphericity (equal variances and correlations of the effects' errors), every model has the same sampling variance, *v* = MSₑ/*n*, from the residual of the cases × models table of differences. Then DerSimonian-Laird gives τ̂² = (MS_model − MSₑ)/*n*, the method-of-moments estimate of the interaction variance, and *Q* = (*k* − 1)·*F* of the interaction.
- **Interval (same cases):** the balanced random-effects interval on F, [*F*/*F*₁₋α/₂ − 1, *F*/*F*α/₂ − 1] clipped at 0, for the ratio *n*τ²/σ²ₑ, scaled by MSₑ/*n*. Under sphericity, with the unadjusted degrees of freedom, it is exact for the ratio. Here the F quantiles use Greenhouse-Geisser-adjusted degrees of freedom, ε(*k* − 1) and ε(*k* − 1)(*n* − 1), the same ones as the reported interaction p, and the scale MSₑ is estimated, so it is approximate; the report says so and states the sphericity assumption. Its lower bound is above 0 exactly when that p is below α/2. So it never excludes 0 when the test finds no difference; when α/2 ≤ p < α, the test finds a difference while the interval still starts at 0.
- **I² with an interval** (different cases): I² = τ²/(τ² + *s*²), with Higgins and Thompson's typical within-model variance *s*², and the τ² interval carried over, as in `metafor`. I² is not given for the same-cases design, where the within-model variance is a pooled residual and I² adds nothing to F.
- **Sampling variances are treated as known** in the different-cases design, as in every meta-analysis. They are estimated from each model's cases, and the report notes that with few cases per model the interval is too narrow.
- **A note says the τ interval is wide with few models**: three to five models give two to four degrees of freedom between models.

### Does the effect change sign? (qualitative interaction)

- **Different cases:** Gail and Simon's (1985) likelihood-ratio test. *Q*⁻ = Σ(θ̂ⱼ²/*v*ⱼ) over positive effects and *Q*⁺ over negative ones; the statistic is min(*Q*⁺, *Q*⁻), and its p-value is Σₕ₌₁ᵏ⁻¹ C(*k* − 1, *h*) 2⁻⁽ᵏ⁻¹⁾ P(χ²ₕ > statistic).
- **Same cases:** Gail and Simon's null distribution assumes independent estimates, which shared cases break. Instead, an intersection-union test that holds under any correlation: a sign change is shown when some model's effect is significantly positive and some model's effect significantly negative. Each side is tested one-sided, with Bonferroni across the *k* models. The p-value is max(min(*k*·p₊), min(*k*·p₋)), capped at 1. It is conservative. This departs from the story's wording (Gail-Simon) on purpose, for validity.

### Reading and notes

- **No claim of sameness.** A non-detected interaction is never read as "the same effect on every model". The reading gives the upper end of τ's interval: "the between-model standard deviation could be up to U". When the effects agree more closely than sampling error predicts, the interval collapses to 0 and gives no upper bound; the reading says so, and that this is not evidence of equal effects.
- **Signs are estimates.** The models above and below 0 are named as "estimated above 0" and "estimated below 0"; the sign-change test's p is what shows a change of sign.
- **A significant difference is sized.** The reading gives τ and asks whether a difference that size matters, rather than advising per-model configuration from a p-value alone.
- **Scale.** The outcomes are divided by their largest size before the analysis and the results restored after, since every statistic is scale-equivariant; very large or very small outcomes would otherwise overflow or underflow.
- **Degenerate inputs are refused.** Fewer than 3 cases shared by every model is refused (same cases), and `--confidence` below 0.5, where the F interval can exclude its own point estimate. A model whose effect doesn't vary between cases can't be weighed (different cases) and counts as no evidence in the sign-change test (same cases). Outcomes above 1e150 in size are refused. When fewer than half the cases ran on every model, a warning says the case ids may only coincide.
- **Pass/fail outcomes** are analyzed on 0/1 values and flagged approximate, as in DR-0036, until US-57 provides the logit-scale model.
- **Verdict:** `null` (descriptive) in `--json`.

## Reason

The story names these procedures. τ answers the builder's real question, *how much* the asset's value varies by model, in the outcome's units, which a p-value does not. Using one estimator for both designs keeps the two readings comparable.

## Alternatives

- **REML or Paule-Mandel for τ².** Better behaved with very few models, but they need iteration, and DL is what the story names and what most tools report first. Deferred; the Q-profile interval doesn't depend on the point estimator.
- **Gail-Simon on the same-cases design anyway.** Rejected: its null distribution assumes independence, and the shared cases make the effects positively correlated.
- **A mixed model with random model × asset effects** (lme4-style). It is the same estimate in a balanced design, at the cost of an optimizer in a standard-library runtime. Rejected for now.
- **Allowing more than two asset levels.** Deferred: "with and without" is the question; more variants are `repeated-measures` with two factors.
- **The Q-profile interval on the same-cases design, with MSₑ/*n* as a known variance.** It was the first draft, and a fresh review rejected it: under unequal per-model error variances its χ² test rejected 7 to 8% of null runs at the 5% level, and its interval could exclude 0 while the interaction test found no difference.
- **A `--design` flag to override the detected design.** Deferred and ticketed: the warning covers the common mistake (case ids that restart for each model).

## Evidence

Tests check:
- Cochran's *Q* and the DerSimonian-Laird τ² against statsmodels' `combine_effects` on the BCG vaccine trials (Colditz et al. 1994; `metafor`'s `dat.bcg`).
- The Q-profile bounds against an independent root-finding oracle (SciPy `brentq` on the generalized *Q*), and against `metafor`'s published Q-profile interval for that data.
- I² and its interval from the τ² bounds (against the root-finding oracle).
- For the same-cases design, the F-based bounds against SciPy's F quantiles, and that the lower bound is above 0 exactly when the Greenhouse-Geisser p is below α/2 (12 generated data sets).
- The Gail-Simon critical values against their published table (Gail and Simon 1985, Table 1).
- For the same-cases design, that *Q*/(*k* − 1) equals DR-0036's interaction F and that τ̂² equals (MS_model − MSₑ)/*n*.

## Revisit when

US-57's logit-scale model lands (pass/fail); users run more than two asset variants; or few-model studies ask for REML or Knapp-Hartung.
