# Example: item response theory (DR-0025)

**Synthetic data.** 500 support answers, each scored 0 or 1 on 10 rubric checks. [generate.py](generate.py) (seed 20261224) draws them from a two-parameter model with known values:
- `polite-tone` barely depends on answer quality (true discrimination 0.2);
- `no-personal-data` is passed by almost every answer (true difficulty −3.4).

```
uv run evalid irt --scores examples/irt/scores.csv --output reports/irt.md
```

## What it shows

| Check | Share passing | 2PL a (true) | 2PL b (true) | Flag |
|---|---:|---:|---:|---|
| correct-amount | 0.582 | 2.08 (2.0) | −0.26 (−0.2) | — |
| answers-question | 0.770 | 1.65 (1.6) | −1.06 (−1.2) | — |
| right-escalation | 0.208 | 1.64 (1.8) | 1.17 (1.0) | — |
| polite-tone | 0.552 | 0.36 (0.2) | −0.60 (−1.5) | low discrimination |
| no-personal-data | 0.916 | 1.15 (1.0) | −2.52 (−3.4) | — |

- **The checks are not equally informative.** The likelihood-ratio test of 2PL against Rasch gives χ² 77.8 on 9 df, p 4e-13, with 500 answers. A pass rate or a sum treats `polite-tone` like `correct-amount`. The 2PL shows that passing `polite-tone` says little about answer quality: it is passed about as often by weak answers as by strong ones.
- **Rarely failed checks are poorly located.** `no-personal-data` is estimated at −2.52 (SE 0.40) against a true −3.4. A check passed 92% of the time tells you little about answers above the bottom tenth. Its flag would appear only beyond ±3.
- **Precision depends on the ability level.** Test information peaks near θ = 0 (2PL SE 0.53). At the extremes the SE is about 2.5 to 3 times larger (1.26 at θ = −3, 1.57 at θ = 3). Score reliability is 0.72 for the 2PL.
- **What to do next:**
  - reword or drop `polite-tone`, or score it separately;
  - add harder checks if strong answers need separating.

  Then check, on fresh answers, that the change helps.

The report also notes that one-dimensionality and local independence are assumed, not tested, and that the scale is fixed by this sample.
