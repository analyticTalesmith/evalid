# DR 0026: Measurement invariance as multi-group IRT

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** roadmap rung 5g; the invariance part of US-14

## Context

Mantel-Haenszel DIF (DR-0024) flags single items, and only for DIF in the same direction at every ability level. Measurement invariance asks the question for the whole instrument: do the rubric checks measure the same ability in the same way in two groups (languages, customer segments, model families)? If they do not, comparing the groups' scores compares different things.

The maintainer chose to build invariance on the rung 5f IRT fitter (DR-0025), for 0/1 items. The multi-group factor-analysis route, for continuous scores, is ticketed: it needs a new estimator and probably a new dev dependency as its reference.

## Decision

`eval-platform invariance --scores FILE --groups FILE --reference G --focal G [--exclude-item ...] [--output reports/invariance.md]` reads the DR-0022 item scores (0/1) and the DR-0024 groups file.

It fits three nested multi-group 2PL models by marginal maximum likelihood, using the same quadrature and optimiser as DR-0025:

1. **Configural:** every item has its own a and b in each group. Both groups have ability ~ N(0, 1), because the scale cannot be identified otherwise.
2. **Metric** (equal discriminations): each a is shared across groups and each b is free. The focal group's ability SD σ is estimated; its mean is fixed at 0, because the free b's absorb it.
3. **Scalar** (equal discriminations and difficulties): a and b are shared. The focal group's mean μ and SD σ are estimated. This is the model under which comparing group scores is meaningful.

**Tests:**
- likelihood-ratio tests of metric against configural, and of scalar against metric, each on J − 1 df;
- AIC and BIC for all three models.

**Items:**
- Each item is tested in two stages (Thissen, Steinberg and Wainer 1988), each a likelihood-ratio test on 2 df with Holm adjustment across items:
  1. The item's a and b are freed in the focal group, with every other item kept as an anchor.
  2. One purification step: the items flagged in stage 1 are freed from the anchor set. A flagged item is then tested by constraining it again; an unflagged item is tested by freeing it as well.

  The stage-2 tests are reported. Without purification, one item with DIF made clean items look significant in the opposite direction; this was found in development.

  Stage 2 needs at least 3 anchors. With 2, freeing either one leaves a model as general as the configural one, so both tests make the same comparison and cannot single out either item. With fewer than 3 anchors, the stage-1 tests are reported, with a warning that their anchors are themselves suspect. This rule was added after review: before it, a run with every item flagged reported every item as clean.
- The report gives the focal-minus-reference differences in a and b. It also gives an effect size: the average absolute difference in the chance of scoring 1 at the same ability, weighted by the focal group's estimated ability distribution.
- This test catches DIF that changes direction with ability (non-uniform DIF), which Mantel-Haenszel misses.

**Group comparison:** the focal mean and SD, with SEs, from the scalar model with only the anchor items held equal (partial invariance).
- The mean and SD need at least 2 anchors; with fewer, the focal ability scale is not identified, so they are not given. They are also not given when that model did not converge.
- If every fit converged, neither level test rejects, and no item is flagged after Holm, the report says the comparison is supported by these tests, which is not proof of invariance. The item condition was added after review: the level tests are omnibus tests on J − 1 df, so with many items one item can be flagged while neither level test rejects.
- Otherwise it says the total scores may reflect the items rather than the groups. It gives the anchor-based mean, and says that this rests on the anchors themselves being invariant, and that the anchors were chosen from these data.

**Refused:**
- the DR-0025 refusals, applied within each group (an item constant in one group cannot be fitted);
- the DR-0024 group refusals;
- fewer than 50 subjects with any scores in either group (missing responses are handled by the likelihood, so incomplete subjects count);
- an item with no scores, or one score value only, in either group.

**Warnings:**
- fewer than 200 subjects in either group;
- any fit that did not converge;
- fewer than 3 anchors left after stage 1.

**Notes:**
- One purification step reduces, but does not remove, contamination between items with DIF. Iterative purification is ticketed.
- A non-significant test is not proof of invariance.
- Unidimensionality and local independence are assumed in both groups.

## Reason

- **Reference checks.** No published, printed worked example of multi-group IRT invariance tests has been found to transcribe. The checks are:
  - **SciPy oracle:** an independent NumPy and SciPy implementation of the same multi-group marginal likelihood, maximised with `scipy.optimize.minimize`. It covers the configural, metric and scalar models, with and without missing responses, and the purified models behind the item tests and the group mean. It checks the computation, not the method choices (which parameters each model fixes, how stage 2 is defined, the effect size); those follow Thissen, Steinberg and Wainer (1988). A fixture of numbers precomputed with R's `mirt` (`multipleGroup`, `DIF(scheme = "drop")`) would check them too, and is ticketed.
  - **Exact identity:** the configural log-likelihood equals the sum of the two single-group 2PL fits. Those fits are themselves checked against the printed LSAT results (DR-0025).
  - **Simulation:**
    - with no DIF, item tests reject at about the nominal rate, and their mean χ² is about 2;
    - with every item flagged, the mean is withheld and stage-1 tests are reported;
    - planted uniform DIF is found with the right sign;
    - planted non-uniform DIF is found by the item test, while Mantel-Haenszel (DR-0024) misses it;
    - a planted difference in group means is recovered under scalar invariance.
- **Builds on DR-0025 and DR-0024**, so it adds no new input format.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Multi-group 2PL, nested models, item LR tests** | Covers uniform and non-uniform DIF and gives an instrument-level verdict on comparability | No printed worked example; more fits |
| Multi-group CFA (configural, metric, scalar) | Standard for continuous scores | New estimator; needs a dev dependency as its reference; ticketed |
| Lord's χ² or Raju's area on separately fitted, linked models | Classic | Needs linking; less powerful than LR |
| Logistic-regression DIF | Simple | Matches on observed total, not latent ability |

## Consequences

- Ticketed:
  - more than two groups at once;
  - iterative purification;
  - multi-group CFA for continuous scores;
  - a per-item test of a alone;
  - a fixture precomputed with R `mirt` to check the method choices;
  - speed: 20 items with 500 subjects per group take about 100 seconds with no progress output.

## Revisit when

A consumer needs more than two groups, polytomous items, or continuous scores.
