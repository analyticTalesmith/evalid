# DR-0008: Counterfactual pairs: input contract and analysis

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** US-42 (rung 2)

## Decision

1. **Input.** One Promptfoo export holds every variant. Each test's metadata adds three single-line labels beside `case_id`: `base_case_id` (the case before perturbation), `attribute` (what was varied, such as `name` or `dialect`) and `variant` (its value). Rows without them are rejected with the missing key named. One run per variant: a repeated `(base_case_id, variant)` is rejected (repeats are out of scope).
2. **Reference.** The reference variant is named on the command line (`--reference`), so it is chosen before results are read. One attribute per analysis; when an export holds several, `--attribute` selects one and the others are listed.
3. **Per variant, against the reference, on bases that have both and no error:** flip counts in each direction; flip rate (pairs whose outcome changed) with a Wilson interval; pass-rate difference with the Newcombe method-10 interval; exact McNemar; McNemar p-values Holm-adjusted across the variants of the attribute.
4. **No fairness claim.** The report never says the system is fair. A null result reads as "not detected at this sample size", with the largest flip rate (Wilson upper limit) and differences still consistent with the data. The report states which attribute was varied and that only this perturbation was tested.
5. **Optional margin.** With `--margin m`, each variant gets an equivalence-style verdict on the pass-rate difference: `within_margin` (interval inside -m..+m), `beyond_margin` (interval entirely beyond +-m) or `inconclusive`. The report adds that a difference within the margin can still hide flips in both directions. Checking a two-sided 95% interval against +-m is two one-sided tests at 2.5% per side; the report says so. Intervals and verdicts are per variant and not adjusted across variants; only p-values are Holm-adjusted. When the test and the interval disagree (exact McNemar is more conservative, so a variant can be "not significant" while its interval excludes zero), the explanation says the methods disagree rather than choosing one. Whether to adjust intervals across variants is decided with US-43.
7. **Assumptions stated as assumptions.** The tool cannot check that variants differ only in the attribute, and with one run per variant the flip rate includes run-to-run noise; the report states both.
6. **Holm, not Bonferroni or Benjamini-Hochberg.** Holm controls the family-wise error rate like Bonferroni but is uniformly more powerful; FDR control suits large screening families, not a handful of variants. US-43 reuses the same function.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Variants as separate exports (one file per variant) | Reuses the two-file `compare` | Pairing by base ID across files is fragile; many files per attribute |
| **One export, metadata labels, reference by flag** | One Promptfoo run; pairing explicit; reference fixed before results | New metadata keys for consumers to add |
| Reference marked in metadata | Self-describing export | Could be chosen after seeing results; less visible in review |
| Report only net pass-rate difference | Simple | Balanced flips in both directions look like "no effect" |

## Consequences

- Promptfoo suites generate variants with a vars matrix and copy the three labels into metadata.
- Gating on fairness results, repeated runs and intersectional (multi-attribute) variants are later work.

## Revisit when

A consumer needs repeated runs per variant, several attributes changed together, or a fairness gate.
