# Example: probability calibration (DR-0027)

**Synthetic data.** A judge states the probability that each of 400 support answers is correct. [generate.py](generate.py) (seed 20261226) draws:
- the stated probabilities;
- the reference labels, from a true chance whose log-odds are 0.3 + 0.6 × the stated log-odds.

So the judge ranks answers usefully but is **overconfident**: its probabilities are too extreme (true slope 0.6). It is also a little **pessimistic** overall (true intercept +0.3).

The export also holds:
- two provider errors;
- two outputs that are not numbers;
- one probability above 1.

These show how inputs are counted rather than converted. Case content is the placeholder `synthetic`.

```
uv run evalid calibration --run examples/calibration/judge-probabilities.json --positive correct --output reports/calibration.md
```

## What it shows

Checked by `tests/test_calibration_example.py`.

- **Accounting.** 400 cases are used: 252 correct, 148 incorrect. Left out and counted: 2 provider errors, 2 non-numbers, 1 outside the 0–1 scale.
- **Scoring rules.**
  - Brier 0.221 [0.198, 0.245].
  - Log loss 0.656 [0.590, 0.723].
  - Brier skill +0.05: only a little better than always predicting the 63% base rate.
- **Calibration.**
  - **Calibration slope 0.51** [0.35, 0.66]: well below 1, so the stated probabilities are too extreme. The planted value is 0.6.
  - **Calibration-in-the-large +0.48** [0.24, 0.72]: answers are correct more often than the judge says. It predicts 0.549 on average against an observed 0.630.
  - **Spiegelhalter's z** +5.21, p 2e-7.
  - In the table, the lowest bin (mean stated 0.06, 22 answers) is actually correct 41% of the time, and the highest (0.95, 42 answers) only 83%.
- **Discrimination is separate.** ROC AUC 0.71 [0.66, 0.76]: the judge orders answers usefully even though its numbers are wrong. A recalibration (ticketed) could fix the numbers without changing the order.

The report never says "well calibrated". It gives the evidence with its denominators.
