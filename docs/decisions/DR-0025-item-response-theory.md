# DR 0025: Item response theory for 0/1 items (Rasch and 2PL)

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** roadmap rung 5f; the IRT part of US-14

## Context

The maintainer chose to build IRT (rung 5f) and then measurement invariance as multi-group IRT (rung 5g) before US-41, as a differentiator: common evaluation tools report pass rates, not item behaviour.

In this platform the subjects are usually scored outputs, and the items are rubric checks or test cases. A few hundred outputs is normal, and that is enough for a Rasch model and usually for a two-parameter model. Models as subjects, of which there are usually too few, are not the target.

## Decision

`eval-platform irt --scores FILE [--exclude-item ...] [--output reports/irt.md]` fits two models to the DR-0022 item scores CSV, whose items must be scored 0 or 1:
- **Rasch:** one common discrimination, estimated, with item difficulties. This is the model R `ltm::rasch` fits by default.
- **Two-parameter logistic (2PL):** P(1 | θ) = 1 / (1 + exp(−a(θ − b))), with a discrimination a and a difficulty b for each item.

### Estimation

- **Method:** marginal maximum likelihood with θ ~ N(0, 1), integrated by 21-point Gauss-Hermite quadrature, the R ltm default.
- **Optimiser:** BFGS with an analytic gradient, on the slope-intercept scale (aθ + c, with b = −c/a).
- **Standard errors:** from the inverse of the Hessian, which is found by central differences of the analytic gradient. The SE of b uses the delta method, as in ltm.
- **Missing responses:** a subject without a score on some items is kept, and the missing items are left out of their likelihood (missing at random). Subjects with no scores are dropped and counted.
- **Ability scores:** empirical Bayes (posterior mode) with its standard error, as ltm's `factor.scores` gives, by Newton steps halved until the log-posterior increases.
- **Orientation:** the likelihood is the same at (a, c) and (−a, c), so the fit is turned so that the Rasch slope, or the sum of the 2PL slopes, is positive. Scores are summarised by empirical reliability, var(θ̂) / (var(θ̂) + mean SE²).

### Report

- **Models:** log-likelihood, number of parameters, AIC and BIC (smaller is better, as in ltm), and the likelihood-ratio test of 2PL against Rasch on J − 1 df, with the sample size.
- **Items:** share scoring 1; Rasch difficulty with SE; 2PL discrimination and difficulty with SEs.
- **Flags** (2PL point estimates):
  - negative discrimination;
  - low discrimination, a < 0.65 (Baker 2001, "low" or below);
  - difficulty outside ±3, where the item says little about these subjects.
- **Test information** and the SE of θ at θ = −3 … 3, for both models.

**Refused**, with what would make the data analysable:
- fewer than 3 items;
- a score other than 0 or 1;
- an item whose scores are all 0 or all 1;
- fewer than 10 subjects.

**Warnings:**
- fewer than 100 subjects (Rasch) or 200 (2PL);
- a fit that did not converge;
- a Hessian that cannot be inverted;
- an estimate with |a| > 4 or |b| > 6 (unstable: a near-perfect item, or one that splits subjects almost perfectly);
- a Rasch common discrimination less than twice its SE (difficulties undefined, not shown);
- a 2PL log-likelihood below the Rasch one (a failed fit).

When a fit failed, did not converge or is unstable, the likelihood-ratio test is not reported.

**Notes:**
- Unidimensionality and local independence are assumed, not tested.
- The θ scale is fixed by this sample (mean 0, SD 1), so b and θ are not comparable across runs without linking.
- Missing responses are treated as missing at random.

## Reason

- **Reference checks:**
  - **Rizopoulos (2006, JSS 17(5)), LSAT data** (Bock and Lieberman 1970; 1,000 subjects, 5 items). The paper prints:
    - the Rasch fit (difficulties, common discrimination and their SEs, log-likelihood, AIC and BIC);
    - the 2PL log-likelihood, AIC and BIC, and the likelihood-ratio test;
    - for each observed response pattern, the count, the expected count, the empirical Bayes score and its SE.

    The counts are transcribed into the test. Four-decimal values are matched to 1e-4, and three-decimal values to 1e-3.
  - **The 2PL item parameters, which the paper does not print:** matched against SciPy's `scipy.optimize.minimize` on the marginal likelihood computed by NumPy: on the same 21-point rule (to 1e-4), and on a 101-point Gauss-Hermite rule, effectively exact for these data, to check the quadrature error.
  - **Quadrature:** Gauss-Hermite nodes and weights matched against `numpy.polynomial.hermite.hermgauss`.
  - **Simulation:** parameters recovered from a known 2PL.
- **Built in-house** because the runtime is standard library only, and the data sizes (hundreds of subjects, tens of items) are small enough.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Rasch and 2PL by marginal ML** | Standard, checkable against ltm and SciPy, enough for rubric checks | Binary items only |
| 3PL (guessing) | Fits multiple-choice guessing | Unstable at these sample sizes; rubric checks have no guessing floor |
| Graded response or partial credit models | Polytomous items | More parameters; ticketed |
| Joint or conditional ML | No distributional assumption (CML) | JML is inconsistent; CML is Rasch-only |
| A new runtime dependency (girth, py-irt) | Less code | Breaks the standard-library-only runtime |

## Consequences

- Ticketed:
  - item fit statistics (S-X²);
  - checks of dimensionality and local dependence;
  - export of ability scores per subject;
  - polytomous models;
  - 3PL;
  - linking across runs.
- Rung 5g builds multi-group IRT (measurement invariance) on this fitter.

## Revisit when

Items are polytomous, the subjects are models rather than outputs, or a consumer needs scores comparable across runs.
