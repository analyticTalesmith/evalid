# Rung 4a evidence: score reliability across raters and judges (2026-12-14)

**Claim:** A builder with numeric rubric scores from several raters or judges can see how much of the score variance reflects real differences between cases. The ICC form is chosen from two declared questions about how the scores are used. The report gives intervals, a standard error of measurement in score units, and a rater table that exposes lenient or middle-of-the-scale raters, and applies no reliability cutoff. This covers US-24 for a two-way crossed design.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 696 tests pass, 95 of them for this slice; ruff and pyright strict are clean.

| Check | Reference | Tolerance |
|---|---|---|
| ICC(1,1), interval, F and df | NAG Library g04gaf (Mark 26.1) example on the Shrout and Fleiss (1979) data: 0.17 [−0.13, 0.72], F 1.79 on 5 and 18 df | 2 decimals, as printed |
| All six forms, F, df and 95% intervals | pingouin 0.7.0 `intraclass_corr` documentation, wine data | 3 decimals (ICC, F), 2 (intervals), as printed |
| Shrout and Fleiss coefficients | 0.17, 0.29, 0.71, 0.44, 0.62, 0.91 | 2 decimals |
| Mean squares | statsmodels two-way ANOVA | 1e-9 |
| ICC(C) intervals at 90% and 99%, 2 and 4 raters | rebuilt from statsmodels mean squares and SciPy F quantiles | 1e-7 |
| F quantile | SciPy `f.ppf`, 56 cases, including df below 1 and tails of 0.0005 | 1e-7 relative |
| Coverage | simulation of 30 cases × 3 raters: ICC(A,1) and ICC(C,1) intervals cover 92–98% | Monte Carlo |
| Identities | ICC equals its variance-component ratio; the SEM comes from the same components | 1e-9 |
| Edge cases | 3,000 random small designs: no estimate outside the valid range, no value above 1, no reversed interval | property |

## Run

[reliability-report.md](reliability-report.md), on `examples/reliability/`: 60 synthetic meal plans scored 1 to 5 by three judges ([run.txt](run.txt)).

| Score used | Form | Estimate | 95% interval | SEM |
|---|---|---:|---|---:|
| One judge | ICC(A,1) | 0.498 | [0.286, 0.665] | 0.71 points |
| Mean of 3 judges | ICC(A,k) | 0.748 | [0.546, 0.856] | 0.41 points |

The rater table shows both problems the generator built in: `judge-b` is lenient (mean 3.52 against about 2.9 for the others), and `judge-c` keeps to the middle of the scale (SD 0.68 against about 1.0).

## Review

The fresh-eyes reviewer confirmed that the ICC(A) interval matches the psych::ICC source term for term, and found these problems, all fixed:
- **Crash:** on small samples with a negative estimate, the F quantile divided by zero (3% of tiny random designs).
- **Impossible values:** ICC(A,k) could be reported as 5.0, or with reversed intervals.
- **Constant offsets:** a constant offset between raters gave NaN intervals and absurd F values, because the residual sum of squares came from subtraction.
- **Perfect agreement:** it was refused as "undefined".
- **Wording and display:**
  - the SEM wording was wrong for fixed raters;
  - variance shares could sum past 100%;
  - a non-numeric rating did not name its case;
  - "1 cases" in the report.
- **Weak tests:** they missed all of the above.

Two choices followed the reviewer's recommendations, both easy to reverse:
- Perfect agreement is reported as ICC = 1 with no interval, not refused.
- For fixed raters with absolute agreement, the k-rater SEM keeps the McGraw and Wong form, and the report states that it counts rater offsets as error.

Ticketed:
- showing the approximate degrees of freedom;
- a wider coverage grid.

## Limits

- Complete cases only (two-way crossed design); one-way and REML designs are ticketed.
- Normal-model intervals; scores are treated as interval numbers.
- No separation of repeated runs, items or occasions (generalizability theory is in rung 5).
