# Example: measurement invariance (DR-0026)

**Synthetic data.** 400 English (`en`) and 400 Spanish (`es`) support answers, each scored 0 or 1 on 8 rubric checks. [generate.py](generate.py) (seed 20261225) draws them from a two-parameter model:
- Spanish answers are a little weaker overall (true mean −0.3 SD). That is a real difference, not a measurement problem.
- Two checks are planted to behave differently for Spanish answers:
  - `cites-policy` is harder at every quality level (uniform DIF);
  - `plain-language` barely tracks quality (non-uniform DIF): weak Spanish answers pass it more often than weak English ones, and strong ones less often.

```
uv run evalid invariance --scores examples/invariance/scores.csv --groups examples/invariance/groups.csv --reference en --focal es --output reports/invariance.md
```

## What it shows

- **Both kinds of invariance are rejected.**
  - Metric invariance: χ² 38.1 on 7 df, p 3e-6.
  - Scalar invariance: χ² 33.3 on 7 df, p 2e-5.

  So a comparison of total scores between `en` and `es` partly measures the checks, not the answers.
- **Both planted checks are found, and nothing else is:**

  | Check | a (en / es) | b (en / es) | Gap in P(1) | Absolute gap | Holm p |
  |---|---|---|---:|---:|---:|
  | cites-policy | 1.05 / 1.28 | 0.56 / 1.42 | −0.166 | 0.166 | 3e-7 |
  | plain-language | 1.74 / 0.27 | −0.06 / 0.02 | +0.060 | 0.217 | 6e-7 |

  `cites-policy` is harder for Spanish answers: the gap and the absolute gap agree. `plain-language` hardly separates Spanish answers by quality (a = 0.27 against a true 0.3). Its average gap is small, because the differences cancel, but its absolute gap is the largest of any check.
- **Mantel-Haenszel misses `plain-language`.** Run on the same files, `evalid dif` finds `cites-policy` (ETS C) but rates `plain-language` A, negligible (p 0.12). Crossing differences cancel in its common odds ratio. Use both: Mantel-Haenszel needs fewer assumptions, and this test sees what it cannot.
- **The group comparison uses the six clean checks as anchors.** On them, Spanish answers average −0.36 reference SDs (SE 0.09; true −0.3). That figure is only as good as the anchors, and the anchors were chosen from these same data.
- **Purification matters.** In development, testing each check against all the others made clean checks look significantly different in the opposite direction. One purification step, which frees the flagged checks from the anchor set, fixed that here. It cannot guarantee it.

The next step, as with DIF, is to read the Spanish answers that fail or pass these checks, and decide whether the check, the judge or the answers are at fault.
