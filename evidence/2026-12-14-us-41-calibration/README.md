# US-41 evidence: probability calibration and scoring (2026-12-14)

**Claim:** for predicted probabilities of a positive class against reference labels, the platform reports:
- **proper scoring rules:** Brier score and log loss, with intervals and the number of cases, plus a Brier skill score;
- **calibration evidence with denominators:**
  - a binned table with counts and a Wilson interval for each bin;
  - the Murphy decomposition and expected calibration error;
  - Cox calibration slope and intercept;
  - calibration-in-the-large;
  - Spiegelhalter's test, with the number of cases it used;
- **discrimination**, ROC AUC, in its own section.

The report states that calibration and discrimination are different, and never says "well calibrated". Provider errors, non-numbers and values outside the declared scale are counted and left out, never converted to labels or clipped.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Reference checks

- **scikit-learn's printed documentation examples:**
  - `brier_score_loss`: 0.0375, and 0.075 for the two-class sum;
  - `log_loss`: 0.21616;
  - `calibration_curve` with 3 uniform bins: observed (0, 0.5, 1), predicted (0.2, 0.525, 0.85).
- **Binning:** matches scikit-learn 1.x's rule (`np.searchsorted` on `np.linspace` edges), run through NumPy, for 1,001 values and 8 bin counts.
- **statsmodels GLM:** the calibration intercept, slope and Wald intervals, and the offset model for calibration-in-the-large, agree to 1e-8, including on extreme logits.
- **Murphy decomposition:** reproduces the Brier score exactly when each bin holds one forecast value.
- **Spiegelhalter's z:** no printed worked example was found (DR-0027 says so). It is checked two ways:
  - against its definition as the standardised excess of the Brier score over its expectation;
  - by simulation: about 5% rejections under calibration, and rejection of shifted probabilities.

  A fixture from R `rms::val.prob` is ticketed.
- **AUC:** reuses DeLong (DR-0011).

[checks.txt](checks.txt): 1,158 tests pass, 23 of them for this story. ruff and pyright strict are clean.

## Run

On [`examples/calibration/`](../../examples/calibration/README.md): a synthetic judge's stated probabilities for 400 answers, planted to be overconfident (true slope 0.6) and a little pessimistic ([run.txt](run.txt), [calibration-report.md](calibration-report.md)).
- **Accounting:** 400 cases used; 2 provider errors, 2 non-numbers and 1 value above 1 left out and counted.
- **Scores:** Brier 0.221 [0.198, 0.245]; log loss 0.656 [0.590, 0.723].
- **Calibration:**
  - slope 0.51 [0.35, 0.66], so the probabilities are too extreme;
  - in-the-large +0.48 [0.24, 0.72], so answers are correct more often than stated;
  - Spiegelhalter z +5.21 over 400 cases.
- **Discrimination:** AUC 0.71 [0.66, 0.76], reported separately.
- **Wrong scale declared:** the same file read with `--scale percent` produces a warning that suggests `--scale probability`.

## Review

The reviewer confirmed:
- every score against its definition and oracle;
- the sign conventions;
- the accounting;
- speed (200,000 cases in about 2 s);
- the example numbers.

It found:
- **Bin edges went the opposite way to scikit-learn.** The DR, the report and a test all claimed to match it. Current scikit-learn puts an edge value in the lower bin; the code put it in the upper bin. LLM probabilities rounded to one or two decimals sit on edges often, and 8 of the example's 10 bin counts differed. Fixed and checked against NumPy.
- **A traceback when every probability is 0.5.** Spiegelhalter's variance is then zero. This is a realistic case: a judge that always says 0.5. The test is now reported as undefined, with a warning.
- **The separation warning was wrong on ties.** It fired on all-equal and quasi-separated probabilities and claimed "perfect discrimination" next to an AUC of 0.5. Each case now gets its own reason.
- **Spiegelhalter's verdict:** it used a fixed 0.05 level and gave no denominator. Both fixed.
- **Smaller fixes:**
  - score intervals no longer go below 0;
  - `--bins` is capped;
  - the all-out-of-scale refusal now gives counts and suggests `--scale percent`;
  - a stale cause in a warning.
- **Unpaired rows:** an unlabelled row makes the shared reader refuse the run instead of counting it. That is recorded in DR-0027; counting such rows is ticketed.

While building the example, before review, Claude also found:
- a crash on a wrongly declared scale (fixed with safeguarded fits);
- a fit that reported "converged" under separation with SEs around 1e16 (now withheld).

## Limits

- Binary outcomes only.
- Equal-width bins.
- Normal intervals for the scores.
- No recalibration.
- No comparison of two models' calibration.
- Ticketed: multiclass, quantile bins, recalibration, paired comparison, bootstrap intervals, unpaired-row counting, an `rms` fixture.
