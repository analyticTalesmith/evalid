# DR 0027: Probability calibration and scoring rules

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** US-41 (roadmap rung 6.1). Reuses the scored input of [DR-0010](DR-0010-error-cost-profiles-and-threshold-proposals.md) and the AUC of [DR-0011](DR-0011-roc-and-precision-recall-for-scored-classifiers.md).

## Decision

`eval-platform calibration --run FILE --positive LABEL [--scale probability|percent] [--bins 10] [--confidence 0.95] [--output reports/calibration.md]` reads the same Promptfoo export as `roc`:
- each case's reference label comes from its metadata;
- the predicted probability of the positive class comes from the numeric output;
- `--scale` declares the scale: 0–1 (`probability`, the default) or 0–100 (`percent`).

### Input accounting

Nothing is converted to a hard label or clipped. The report counts each of these, and leaves them out:
- cases with a provider error;
- cases whose output is not a number;
- cases whose number is outside the declared scale.

At least 2 positives and 2 negatives must remain; the refusal gives the counts left out, and suggests `--scale percent` when values fell outside 0–1. A row with no reference label, or a duplicate case id, makes the shared scored reader (DR-0010) refuse the whole run rather than count it as unpaired; counting unpaired rows would change that reader and is ticketed.

### Scoring rules (proper)

- **Brier score:** the mean of (y − p)², the binary form (scikit-learn's default; half of the two-class sum). The Brier skill score is 1 − BS / (ō(1 − ō)), against always forecasting the observed base rate in this sample.
- **Log loss:** the mean of −(y ln p + (1 − y) ln(1 − p)). If any case had p = 0 for an event that happened, or p = 1 for one that did not, the log loss is infinite. The report says how many such confident misses there were, rather than clipping.
- **Intervals:** both scores get an interval for the mean (normal approximation, with the sample SD of the per-case scores), with the number of cases. The lower bound is truncated at 0, since neither score can be negative.

### Calibration (do stated probabilities match observed frequencies?)

- **Table:** probabilities are split into `--bins` equal-width bins. The edges are i/bins and each value is placed by a left-side search, as in scikit-learn's `calibration_curve` (1.x, `np.searchsorted` on `linspace` edges): a value on an edge goes to the lower bin, and 0 to the first. `--bins` is between 2 and 1000. (The first version put edge values in the upper bin and claimed this matched scikit-learn; review found it did not, and LLM probabilities rounded to one or two decimals sit on edges often.) Each bin shows:
  - its count (the denominator);
  - its mean predicted probability;
  - its observed rate with a Wilson interval;
  - a mark when the mean prediction falls outside that interval.
- **Murphy (1973) decomposition over the same bins:** reliability, resolution and uncertainty, plus the within-bin remainder BS − (REL − RES + UNC). The remainder is zero when every bin holds a single forecast value.
- **Expected calibration error:** the case-weighted mean |observed − predicted| over the bins. It is labelled as dependent on the bins and biased upward in small bins.
- **Calibration-in-the-large:** the mean predicted probability against the observed rate.
- **Calibration intercept and slope (Cox 1958):** a logistic regression of y on logit(p), fitted by Newton-Raphson with step halving, with Wald intervals. Calibration-in-the-large is the intercept with the slope fixed at 1 (logit(p) as an offset), found by bisection on its score, which is monotone. A slope below 1 means overconfident predictions, too extreme. A slope above 1 means underconfident ones. Cases with p of exactly 0 or 1 have no logit; they are left out of this fit and counted. The fit is withheld, with a warning, when fewer than 2 positives or 2 negatives remain, when every such probability is the same, or when the probabilities separate the outcomes completely or overlap only at one tied value (the slope then has no finite estimate).
- **Spiegelhalter's (1986) z-test:** z = Σ(y − p)(1 − 2p) / √Σ(1 − 2p)² p(1 − p), with a two-sided p-value, over the cases with p strictly between 0 and 1 (the report gives that count). It is the Brier score minus its expectation under calibration, standardised. It is undefined, with a warning, when every such p is 0.5. Its verdict uses the report's own level (1 − `--confidence`).

### Discrimination (does the probability rank positives above negatives?)

- AUC with the DeLong interval, reused from DR-0011.
- The report keeps discrimination and calibration in separate sections, and says that either can be good while the other is poor.

### No verdict

The report never says "well calibrated". It gives the evidence, the denominators and the tests.

**Warnings:**
- fewer than 100 usable cases;
- bins with fewer than 10 cases, whose rates are imprecise;
- confident misses;
- a fit that did not converge;
- with `--scale percent`, when at least 90% of values are at most 1, which suggests 0–1 probabilities declared as percent.

## Reason

- **Reference checks:**
  - **scikit-learn's printed examples:**
    - `brier_score_loss`: 0.0375 on (0, 1, 1, 0) and (0.1, 0.9, 0.8, 0.3), and 0.075 for the two-class sum;
    - `log_loss`: 0.21616;
    - `calibration_curve` with 3 uniform bins: observed (0, 0.5, 1) and predicted (0.2, 0.525, 0.85).
  - **statsmodels GLM** (binomial, logit link) for the calibration slope, the intercept and their Wald intervals, and for the calibration-in-the-large intercept, fitted with an offset.
  - **Exact identity:** with one forecast value per bin, the Murphy decomposition must reproduce the Brier score.
  - **Simulation for Spiegelhalter's z:** under calibrated predictions it rejects at about the nominal rate, and it rejects miscalibrated ones. No printed worked example of z was found; the formula is the one given in Spiegelhalter (1986).
  - **AUC:** already checked in DR-0011.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Fixed equal-width bins plus binning-free measures (Cox, Spiegelhalter)** | Readable table with denominators; the main tests do not depend on bins | The table and ECE depend on the bins |
| Equal-count (quantile) bins | Even denominators | Edges change between runs, which makes comparison harder; ticketed as an option |
| Loess or isotonic calibration curve | Smooth | More machinery; harder to read with denominators |
| Hosmer-Lemeshow test | Familiar | Depends on bins and has known power problems; Spiegelhalter's z is used instead |
| Recalibrating the probabilities | Useful downstream | Out of scope: this reports, it does not fix |

## Consequences

- Ticketed:
  - multiclass probabilities;
  - quantile bins;
  - recalibration;
  - comparing the calibration of two models on the same cases;
  - counting unlabelled rows as unpaired instead of refusing the run;
  - a fixture precomputed with R `rms::val.prob` for Spiegelhalter's z;
  - bootstrap intervals for the scores at small n.

## Revisit when

A consumer brings multiclass probabilities, or needs a decision about which of two models is better calibrated.
