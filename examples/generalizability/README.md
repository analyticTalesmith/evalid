# Generalizability example (rung 5b, DR-0021)

`scores.csv` is synthetic, made by `generate.py` with seed 20261221.
- **Setup:** two judge models each scored the same 50 support answers for helpfulness on a 1–10 scale, three times each (three runs at the same settings).
- **True components:**
  - cases 2.0;
  - judges: one scores 0.4 above the shared level and the other 0.4 below it, a variance of 0.32;
  - runs: no overall shift;
  - case × judge 0.3;
  - case × run 0.9;
  - residual 0.5.
- **Rounding:** scores are rounded to whole numbers and clipped to 1–10, which adds a little residual.

```powershell
uv run evalid generalizability --scores examples/generalizability/scores.csv --d-raters 1,2,3 --d-runs 1,3,5
```

| Source | Estimate | Share |
|---|---:|---:|
| Cases | 1.678 | 46.3% |
| Raters | 0.2366 | 6.5% |
| Runs | −0.0076 (counted as 0) | 0.0% |
| Case × rater | 0.3101 | 8.6% |
| Case × run | 0.801 | 22.1% |
| Rater × run | 0.0234 | 0.6% |
| Case × rater × run, with residual | 0.5733 | 15.8% |

| Raters | Runs | Eρ² (95%) | Φ (95%) |
|---:|---:|---|---|
| 1 | 1 | 0.499 [0.330, 0.626] | 0.463 [0.272, 0.602] |
| 1 | 3 | 0.686 [0.518, 0.792] | 0.624 [0.377, 0.772] |
| 3 | 1 | 0.605 [0.421, 0.734] | 0.587 [0.394, 0.715] |
| 2 (as scored) | 3 | 0.764 [0.609, 0.850] | 0.724 [0.496, 0.834] |
| 3 | 5 | 0.848 [0.727, 0.910] | 0.814 [0.615, 0.899] |

Reading it:
- **Run-to-run noise is the largest error source.** Case × run, at 0.80, is about two and a half times case × rater, at 0.31. A case's score moves more between runs of the same judge than the two judges disagree on ranking.
- **More runs help more than more judges.** One judge averaged over 3 runs ranks cases better (Eρ² 0.686) than 3 judges with one run each (0.605). The intervals overlap, so this is a direction to plan with, not a proven difference.
- **Φ is lower than Eρ².** The two judges' levels differ (raters 0.24), which matters when scores are compared with a fixed pass mark but not when cases are ranked. Adding judges averages that offset away; adding runs does not.
- **The rater component is uncertain.** It rests on two judges, so its interval runs from 0.04 to about 690; the report notes this. Φ's intervals are wider than Eρ²'s for the same reason.
- **The estimates are near their targets.** Cases 1.68 against 2.0 and case × run 0.80 against 0.9 are within sampling error for 50 cases; runs, true 0, came out slightly negative and are counted as 0.
