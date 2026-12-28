# DR-0011: ROC and precision-recall evidence for scored classifiers

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** US-07 (rung 2). Reuses the scored input of [DR-0010](DR-0010-error-cost-profiles-and-threshold-proposals.md).

## Decision

1. **Input.** Same as DR-0010: reference label in metadata, numeric score in `response.output`, `--positive` names the positive class. Errors and unusable scores are counted and excluded. At least two positives and two negatives are required.
2. **ROC AUC** is the Mann-Whitney probability that a random positive scores above a random negative, with ties counting one half. Its interval uses the DeLong (1988) variance (structural components, midranks) on the logit scale, which keeps it inside (0, 1) (Pepe 2003). At AUC = 0 or 1 (or when every component is equal), DeLong's variance is zero, so no interval is given and the report says why. AUC = 0 most likely means the positive label is reversed. Interval coverage is checked by a seeded Monte Carlo simulation (DR-0006).
3. **Average precision** follows the step definition, Σ (Rₖ − Rₖ₋₁) Pₖ over distinct thresholds (no interpolation). It is shown beside the exact expected AP of a random ranking of the same counts, (1/n)·Σₖ [1 + (k−1)(P−1)/(n−1)]/k. That value approaches the prevalence only as n grows: with 3 positives and 4 negatives it is 0.580, not 0.429. AP is descriptive and has **no interval**, because no standard interval is well behaved at small n. AP and the curve come from one sorted sweep, so they take O(n log n) time.
4. **Operating points.** The rule is the same as DR-0010: flag at or above the threshold. Points are shown at thresholds the user picks (`--threshold`, repeatable). Without them, the report uses the observed scores at the quartiles (nearest rank, deduplicated), labelled as quartiles and not as recommendations. Each point shows TP, FP, TN, FN, sensitivity, false-positive rate and precision. The ROC and PR curves are listed as a table of at most 21 points, including both ends.
5. **Non-claims.** The report states that:
   - ranking metrics do not select a cost-optimal threshold (use `threshold` with a declared profile);
   - precision depends on the sample's prevalence, which a curated suite sets;
   - scores are rankings, not calibrated probabilities (US-41);
   - this is one run, not a comparison of two.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Hanley-McNeil standard error | Simple; published worked example | Assumes exponential score distributions; less accurate than DeLong |
| **DeLong, logit scale** | Distribution-free; standard (pROC default variance); stays inside (0, 1) | Degenerate at perfect separation |
| Bootstrap interval for AUC and AP | Covers AP too | Degenerate at perfect separation as well; poor at small n; random |
| scikit-learn as a test oracle | Reference AP and ROC | New dev dependency; its documented worked examples serve instead |

## Revisit when

- A consumer needs to compare the AUCs of two runs (paired DeLong).
- A consumer needs an interval for AP.
- Multi-class ROC is needed.
