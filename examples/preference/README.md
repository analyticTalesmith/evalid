# Pairwise preference example (rung 5a, DR-0020)

`comparisons.csv` is synthetic, made by `generate.py` with seed 20261220.
- **Setup:** four prompt versions answered the same 60 meal-planning requests. Each pair of versions was judged once per request, by one of two reviewers, with the order randomised.
- **True strengths:** v1 (production) 0, v2 +0.5, v3 +0.6, v4 −0.3, as used when a judgment is not a tie. Ties are drawn independently of strength and count as half-wins, which pulls the fitted strengths towards zero: the v3 – v1 target is about +0.5, not +0.6.
- **Ties:** about 15% of judgments.

```powershell
uv run evalid preference --comparisons examples/preference/comparisons.csv --reference prompt-v1
```

| System | Strength vs prompt-v1 (95%) | Expected share vs v1 (ties count half) |
|---|---|---:|
| prompt-v3 | +0.419 [+0.053, +0.785] | 60.3% |
| prompt-v2 | +0.359 [−0.006, +0.723] | 58.9% |
| prompt-v1 | 0 (reference) | 50.0% |
| prompt-v4 | −0.304 [−0.671, +0.063] | 42.5% |

Reading it:
- **No winner named.** v3's interval against v1 excludes zero (p = 0.025). With six pairs tested, the Holm-adjusted p is 0.099, so the report does not name v3 the best. v1, v2 and v3 are all "not significantly beaten".
- **v4 is beaten.** It loses to both v2 and v3 after adjustment.
- **One ranking fits.** Deviance 1.86 on 3 df, p = 0.60.
- **More data needed for a winner.** The estimate, +0.42, is close to its target of about +0.5. Naming v3 the winner would take more requests per pair.
- **The intervals may be too narrow.** Each request's answer from one version appears in three judgments, so the report warns that judgments sharing a case are correlated.
- **The last column is an expected share, not a win rate.** It counts ties as half: v3 scores 60.3% against v1, but it was preferred outright in 29 of 60 judgments.
