# DR 0016: Judge-corrected pass rate (Rogan-Gladen with the Lang-Reiczigel interval)

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** rung 3 (Rogan-Gladen corrected pass rates); reads US-25 judge calibration (DR-0015)

## Decision

`eval-platform corrected-rate` estimates the true failure rate of a suite that only the judge has scored, correcting the judge's verdicts for its held-out error rates.

### Inputs

- Every input of `eval-platform judge` except `--order-check`: holdout, optional calibration, judge, reference, positive label, judge threshold, judge version, rubric, prompt, dimension, confidence. The calibration is re-run in-process from those files with the same checks (DR-0015), so no intermediate file can drift from them.
- `--suite FILE`: a ratings CSV (DR-0014) holding the judge's verdicts on the suite, under the same judge rater ID and dimension. Other raters in it are ignored and named. Judge labels are mapped exactly as in calibration: the same threshold, and the same refusal of labels the reference never uses. A suite case with no judge rating is counted and excluded. The suite must be the holdout's dimension, and must share no case ID with the holdout or the calibration file (in any dimension, ignoring letter case): the interval assumes the suite count and the two error rates come from separate cases.

### Method

With the held-out hit rate Se (sensitivity for the positive, failing label), specificity Sp = 1 − false-alarm rate, and the suite's apparent failure rate AP (judge positives ÷ judged suite cases):

- **Point estimate** (Rogan and Gladen 1978): π = (AP + Sp − 1) / (Se + Sp − 1), set to 0 when negative and 1 when above 1, with a note saying so.
- **Interval**: Lang and Reiczigel (2014), as implemented in the R package asht `prevSeSp` (with its correction of the paper's equation 4): Agresti-Coull-style adjusted counts for AP, Se and Sp; a delta-method variance carrying the uncertainty of all three; a bias shift; each limit clipped to [0, 1]. When the bias shift leaves the clipped point outside the interval (very small suites), the interval is widened to contain it and a note says so. A zero-width interval at 0 or 1 gets a note that it is not certainty. Se is estimated from the holdout's reference positives and Sp from its reference negatives.
- **Corrected pass rate** = 1 − π, with limits 1 − upper and 1 − lower.
- The apparent pass rate (1 − AP) is shown beside it with a Wilson interval, labelled as uncorrected.

### Refusals and warnings

- Refused when Youden's J = Se + Sp − 1 is 0 or below: the judge is no better than chance, so its verdicts carry no information about the true rate. Also refused when the adjusted J used by the interval (Se and Sp pulled towards 0.5 by the Agresti-Coull-style counts) is 0 or below, which can happen when the raw J is just above 0.
- Warned when Se or Sp is below 0.5, or the confidence level is outside 0.90–0.99: the interval was developed and checked for those ranges.
- Warned when J is below 0.5: the correction divides by J, so small J makes the estimate unstable and the interval wide.
- The DR-0015 small-holdout warnings are carried over.

## Reason

- Rogan-Gladen is the standard correction for misclassification by an imperfect test; a judge is such a test.
- The plain Rogan-Gladen variance treats Se and Sp as known. At the DR-0013 budget (about 40 positives and 80 negatives held out) their uncertainty dominates. Lang-Reiczigel carries it and is closed-form, so it needs no simulation at run time. In exact-enumeration checks at the label budget (true failure rates 0 to 0.10), coverage was at or above nominal; it is conservative (wider than needed) when specificity is high or the holdout small.
- Reference checks exist: the five worked examples documented for asht `prevSeSp` (for example Example 1, 95% interval 0.349 to 0.372), plus exact coverage by enumeration at the label budget and a property test that limits are ordered inside [0, 1].

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Lang-Reiczigel interval** | Carries all three uncertainties; good coverage near 0; closed form; published examples | Approximate; developed for Se and Sp of at least 0.5 |
| Rogan-Gladen delta method only | Simple | Under-covers near 0 and with small calibration samples |
| Parametric bootstrap of the three binomials | Flexible | Percentile intervals misbehave at the 0 boundary; slower; seed-dependent |
| Exact limits (Reiczigel et al. 2010) | Exact for known Se and Sp | Treats Se and Sp as known, which they are not here |
| Read rates from a saved judge report | Decoupled steps | The report is Markdown; a parsed copy could drift from the files |

## Consequences

- The report states the assumptions: the suite's case mix resembles the holdout's (rates differ by case type); the judge version, rubric and prompt are unchanged (hashes shown); and the judge's error rates on the suite match those on the holdout.
- Correcting the difference between two versions, and gating on corrected rates, need paired error modelling and are not part of this decision.

## Revisit when

- A consumer's suite comes as a Promptfoo export rather than a ratings CSV.
- A consumer needs a corrected comparison between two versions, or a gate on corrected rates.
- The judge's error rates differ by case type enough to need correction per stratum (a first step, ticketed: compare the suite's case-type mix with the holdout's and warn on large shifts).
- An all-pass or all-fail suite needs a one-sided limit rather than a zero-width two-sided one (ticketed).
