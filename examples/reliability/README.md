# Reliability example (US-24, DR-0018)

`scores.csv` holds 60 synthetic meal plans, each scored 1 to 5 for helpfulness by three judges. `generate.py` regenerates it with seed 20261218. The generator builds in two rater problems:
- `judge-b` is lenient: about 0.6 points high.
- `judge-c` stays near the middle of the scale.

One extra plan is scored by `judge-a` only, so it is dropped as incomplete.

```powershell
uv run evalid reliability --ratings examples/reliability/scores.csv --raters random --agreement absolute --output reports/reliability.md
```

Both questions are required. They pick the ICC form, so the report cannot quietly show the most flattering one. The numbers depend only on `--agreement`; `--raters` changes what the report says they apply to (any comparable judge, or these judges only), as in McGraw and Wong (1996).

| Declared use | One judge's score | Mean of 3 judges |
|---|---|---|
| `random` + `absolute`: any comparable judge, scores read against a threshold | ICC(A,1) 0.498 [0.286, 0.665], SEM 0.71 points | ICC(A,k) 0.748 [0.546, 0.856], SEM 0.41 points |
| `fixed` + `consistency`: these judges, only the ordering matters | ICC(C,1) 0.578 [0.437, 0.703], SEM 0.61 points | ICC(C,k) 0.804 [0.700, 0.877], SEM 0.35 points |

Reading it:
- **About half the variance is real.** About half the spread in a single judge's score reflects real differences between plans.
- **The rest is error.** It splits between judge leniency (14% of the variance) and judge-by-plan noise (36%).
- **Leniency only matters for thresholds.** Scores read against a threshold suffer from it; a ranking does not. That is why the absolute figures are lower.
- **Averaging three judges helps.** The SEM falls from about 0.7 to 0.4 points.
- **The rater table shows both problems.** `judge-b`'s mean is 3.52 against about 2.9 for the others. `judge-c`'s SD is 0.68 against about 1.0.

No cutoff is applied. Whether 0.7 points of error is acceptable depends on what the score decides.
