# Story map: benchmark construction

- **Status:** living document, created 2026-12-19. Update it when a story's state changes.
- **Reads with:** the main [story map](story-map.md), where these stories form release slice 5, and the [stories](stories.md#stories-added-2026-12-19-for-benchmark-construction) with their acceptance criteria.

A specialized benchmark is a measurement instrument: a fixed, versioned set of items, built to measure a declared construct and to compare models on it. The backbone below is the lifecycle of building and maintaining one, left to right. Each column holds the stories that support that step: the ones already built, which the new stories reuse, and the new ones.

**State key:** ✅ complete locally · ◐ partly complete · ○ planned · ◌ deferred

## Backbone

| 1. Specify | 2. Label | 3. Screen and select | 4. Shrink | 5. Protect | 6. Version | 7. Score | 8. Report | 9. Document |
|---|---|---|---|---|---|---|---|---|
| Declare the construct, coverage and precision | Write and key items; check the keys | Keep the items that tell models apart | Run fewer items without losing the score | Detect contamination and memorization | Freeze, split and compare versions | Turn responses into scores by declared rules | Compare models with honest uncertainty | Tell others what the benchmark is and is not |

## What each step reuses and adds

| Step | Built, reused | New |
|---|---|---|
| 1. Specify | ✅ US-19 claim and measurement form, ✅ US-26 precision planning | ○ US-60 blueprint and coverage |
| 2. Label | ✅ labelling tool and US-12 rater agreement (the tool needs extending to record new keys and reasons), ✅ US-25 judge calibration, ✅ US-40 exact bounds | ○ US-61 key audit and key-error rate |
| 3. Screen and select | ✅ item analysis (DR-0022), ✅ exact McNemar and Holm (US-15) | ○ US-62 screening, run-corrected separation, form selection for the smallest pairwise difference between models, a split-run check against 200 random forms, saturation |
| 4. Shrink | — | ◌ US-63 deferred: needs models as IRT subjects across many model families (DR-0025) |
| 5. Protect | ✅ counterfactual pairs (US-42); ○ US-20 gateway (main map, slice 1) | ○ US-64 reference-subject comparisons, canary, holdout, perturbation, creation-date and overlap checks |
| 6. Version | ✅ stratified bootstrap and paired comparisons | ○ US-65 manifests with keyed key hashes, family-preserving splits, changelog, comparing versions by re-running the same models |
| 7. Score | ✅ judge calibration (US-25); ○ rubric scoring (US-29); ○ check-level IRT and judge severity for rubric-scored items (US-69, US-70, main map) | ○ US-66 declared rules, parse-failure counts, pass@k, pass^k and maj@k, export formats |
| 8. Report | ✅ paired comparisons (US-15, `repeated-measures`), ✅ US-26 planning | ○ US-67 leaderboard with rank intervals and a confidence set for the best |
| 9. Document | ✅ US-23 validity evidence record | ○ US-68 benchmark card |

## Release slices

| Slice | Stories | Outcome |
|---|---|---|
| **B1. A usable benchmark** | US-60, US-66, US-65, US-67, US-68 | A builder can declare a benchmark, score models on it reproducibly, freeze and split it, compare models with honest uncertainty and document it |
| **B2. A trustworthy benchmark** | US-61, US-62, US-64 | Its keys are checked, its items are chosen for what they reveal, and it is checked for contamination |
| **Deferred** | US-63 | New models scored from a small subset; needs a pool of many model families and an amendment to DR-0025 |

## Why the slices are cut this way

- **B1** is the smallest set that produces a benchmark others can use and trust to be reproducible. Scoring (US-66) and freezing (US-65) come before the leaderboard because a leaderboard is only meaningful against a fixed version and fixed rules. US-65 compares versions by re-running the same models on both, which needs no IRT; that part is exercised only once a second version exists.
- **B2** needs B1's frozen versions and scored runs. The key audit (US-61) reads the extracted-answers file that US-66 writes; item selection (US-62) needs repeated runs of the target models, at least 4 for its split-run check; the contamination checks (US-64) need the holdout split from US-65, declared reference subjects and, for the canary probe, the model gateway (US-20) from the main map's model-migration slice.
- **US-63 is deferred** because estimating full scores from a subset needs item parameters calibrated on many different models, which a builder rarely has and which DR-0025 does not target. Every other step uses paired comparisons and descriptive statistics, which work with a handful of models; the classical item statistics, α, DIF and invariance that need many subjects are used only when enough exist (US-61, US-68).
- **Generating responses:** B1 can run on imported responses. Generating them with local models needs the model gateway (US-20).

## Assumptions to validate

- **Few models:** a builder usually has a handful of models, so the benchmark steps use classical statistics and paired comparisons, and resample subject families where subjects are involved. IRT appears where the subjects are scored outputs: rubric-scored items can use check-level IRT and judge-severity adjustment (US-69, US-70).
- **Local-only:** every step runs locally. The canary and perturbation probes call models only through the gateway (US-20), so they inherit its local-model default and spend controls.
