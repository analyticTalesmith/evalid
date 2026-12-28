# Example: differential item functioning (DR-0024)

**Synthetic data.** 300 support answers in English (`en`, the reference group) and 300 in Spanish (`es`, the focal group), each scored 0 or 1 on 12 rubric checks. [generate.py](generate.py) (seed 20261223) draws them from a Rasch model:
- Spanish answers are a little weaker overall. That is a real difference in quality, not DIF.
- One check, `cites-policy`, is planted to be harder for Spanish answers of the same overall quality (by 1.1 logits). It is as if the judge did not recognise translated policy section names.

```
uv run evalid dif --scores examples/dif/scores.csv --groups examples/dif/groups.csv --reference en --focal es --output reports/dif.md
```

## What it shows

| Check | en share | es share | Δ | 95% interval | Holm p | ETS |
|---|---:|---:|---:|---|---:|---|
| cites-policy | 0.470 | 0.233 | −2.29 | [−3.25, −1.34] | 2.8e-05 | C (large) |
| names-next-step | 0.633 | 0.647 | +1.15 | [+0.21, +2.09] | 0.23 | B (moderate) |
| concise | 0.440 | 0.290 | −1.01 | [−2.00, −0.03] | 0.56 | A (negligible) |
| correct-amount | 0.623 | 0.523 | −0.24 | [−1.14, +0.66] | 1 | A (negligible) |

The other eight checks are A.

- **The planted check is found.** At the same total score, Spanish answers pass `cites-policy` far less often. A Δ of −2.29 is large on the ETS scale.
- **Raw shares mislead.** `correct-amount` passes 10 points less often in Spanish, but matched on total score the gap almost vanishes (Δ −0.24, interval across 0): it is the groups' real difference in overall quality.
- **A means "not shown", not "absent".** `concise` is A only because its test just misses 0.05 (p 0.056). Its Δ of −1.01 is B-sized and its interval excludes 0, so it is not shown to be negligible.
- **One flag is chance, or an echo.** `names-next-step` is B on its own test (p 0.02), but its Holm-adjusted p is 0.23. Its positive Δ is also what a large negative-DIF item does to the others: it lowers the focal group's totals, so the matching tilts. With `--exclude-item cites-policy`, `names-next-step` stays B (Δ +1.01, Holm p 0.42) and `concise` becomes B (Δ −1.34, Holm p 0.11), though neither was planted. At 300 per group, borderline B flags move with small changes in the matching. That is why a B flag with a high Holm p calls for a look, not a conclusion.
- **DIF is not a verdict of bias.** The next step is to read Spanish answers that failed `cites-policy` and decide whether the check, the judge or the answers are at fault.
