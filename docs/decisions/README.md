# Decision records

Each record states one hard-to-undo choice: the decision, the reason, the alternatives rejected, and what would make it worth revisiting. Accepted records are never rewritten; later changes are added as dated amendments at the end of the record.

One exception, on 2026-12-28: before publication, personal and private project names were replaced with general ones, and naming research was removed from DR-0043. No decision changed.

- [ADR-0001: Modular monolith and explicit dependency injection](ADR-0001-modular-monolith-and-dependency-injection.md): the boundaries of the local statistics and reporting application.

## Scope, process and dependencies

- [DR-0001: Pin a patched transitive cross-spawn dependency](DR-0001-cross-spawn-security-override.md)
- [DR-0003: Cross-modal, end-to-end evaluation scope](DR-0003-cross-modal-end-to-end-evaluation.md)
- [DR-0004: Ladder-first sequencing; private remote with CI off](DR-0004-ladder-first-sequencing.md)
- [DR-0005: Decision-first statistics order within the ladder](DR-0005-decision-first-statistics-order.md)
- [DR-0006: Standard-library statistics at runtime; SciPy and statsmodels as test oracles](DR-0006-standard-library-runtime-with-reference-oracles.md)
- [DR-0012: Evaluation-kind catalog and declaration checks](DR-0012-evaluation-kind-catalog.md)
- [DR-0041: Mutation testing for the statistics and hardening code](DR-0041-mutation-testing.md)
- [DR-0042: Static security analysis](DR-0042-static-security-analysis.md)
- [DR-0043: Product name Evalid](DR-0043-product-name-evalid.md)

## Comparing versions and gating changes

- [DR-0007: One gate command; the reusable workflow is a thin wrapper](DR-0007-gate-command-and-reusable-workflow.md)
- [DR-0028: Comparing categorical outcomes across independent groups](DR-0028-independent-categorical-comparison.md)
- [DR-0029: Comparing a continuous outcome between two groups](DR-0029-two-group-mean-comparison.md)
- [DR-0030: Comparing a continuous outcome across three or more independent groups](DR-0030-multi-group-mean-comparison.md)
- [DR-0034: A long-format results table with declared within-case factors](DR-0034-declared-design-results-table.md)
- [DR-0035: Comparing conditions on the same cases (repeated measures)](DR-0035-repeated-measures-comparison.md)
- [DR-0036: Two crossed within-case factors: the interaction](DR-0036-two-factor-interaction.md)
- [DR-0037: A plain-language reading of comparison results](DR-0037-plain-language-reading.md)
- [DR-0054: A paired t interval for repeated-run comparisons](DR-0054-paired-t-interval-for-repeated-runs.md)
- [DR-0055: The gate blocks regressions and critical failures, and warns on inconclusive](DR-0055-gate-policy.md)
- [DR-0056: Suites that change, accepted baselines and a wheel-based CI recipe](DR-0056-gate-in-a-real-pipeline.md)
- [DR-0057: Limits on latency, cost and score in the gate](DR-0057-gate-limits.md)
- [DR-0061: Calls and cost of a plan](DR-0061-calls-and-cost-of-a-plan.md)
- [DR-0062: `compare` follows the gate on errors and edited cases, and can say "equivalent"](DR-0062-compare-follows-the-gate.md)

## Classifiers and routers

- [DR-0002: Classification metrics and label contract](DR-0002-classification-metrics-and-label-contract.md)
- [DR-0010: Error-cost profiles drive threshold proposals on scored classifications](DR-0010-error-cost-profiles-and-threshold-proposals.md)
- [DR-0011: ROC and precision-recall evidence for scored classifiers](DR-0011-roc-and-precision-recall-for-scored-classifiers.md)
- [DR-0027: Probability calibration and scoring rules](DR-0027-probability-calibration-and-scoring.md)
- [DR-0032: Classification tasks are declared, not inferred](DR-0032-classification-task-taxonomy.md)
- [DR-0033: Reject option and open-set classification](DR-0033-reject-option-and-open-set.md)

## Judges, raters and labeling

- [DR-0013: Calibration label budget of about 150 human labels](DR-0013-calibration-label-budget.md)
- [DR-0014: Ratings file and rater-agreement methods](DR-0014-ratings-file-and-agreement-methods.md)
- [DR-0015: Judge calibration against human references](DR-0015-judge-calibration-against-human-references.md)
- [DR-0016: Judge-corrected pass rate (Rogan-Gladen with the Lang-Reiczigel interval)](DR-0016-judge-corrected-pass-rate.md)
- [DR-0017: Local labelling and double-review tool (FastAPI + React)](DR-0017-local-labelling-tool.md)
- [DR-0018: Score reliability across raters and judges (ICC and standard error of measurement)](DR-0018-score-reliability-icc.md)
- [DR-0019: Judge bias probes: position, verbosity, self-preference, central tendency](DR-0019-judge-bias-probes.md)
- [DR-0020: Pairwise preference with the Bradley-Terry model](DR-0020-pairwise-preference.md)
- [DR-0021: Generalizability study for raters and repeated runs](DR-0021-generalizability-study.md)

## Fairness

- [DR-0008: Counterfactual pairs: input contract and analysis](DR-0008-counterfactual-pairs-contract.md)
- [DR-0009: Subgroup disparity analysis](DR-0009-subgroup-disparity-analysis.md)

## Measurement quality of a suite

- [DR-0022: Classical item analysis](DR-0022-item-analysis.md)
- [DR-0023: Validity evidence record](DR-0023-validity-evidence-record.md)
- [DR-0024: Differential item functioning (Mantel-Haenszel)](DR-0024-differential-item-functioning.md)
- [DR-0025: Item response theory for 0/1 items (Rasch and 2PL)](DR-0025-item-response-theory.md)
- [DR-0026: Measurement invariance as multi-group IRT](DR-0026-measurement-invariance.md)

## Stability over time and across models

- [DR-0048: Run-to-run repeatability of one configuration](DR-0048-run-to-run-repeatability.md)
- [DR-0049: Drift across scheduled runs](DR-0049-drift-across-scheduled-runs.md)
- [DR-0058: Drift alerts for scheduled runs](DR-0058-drift-alerts.md)
- [DR-0059: Critical checks, recorded models and repeats in several files](DR-0059-fit-a-real-consumer.md)
- [DR-0050: One suite across several models: the runner runs it, Evalid reads the matrix](DR-0050-run-the-matrix-elsewhere.md)
- [DR-0051: Is an asset's effect consistent across models?](DR-0051-asset-effect-consistency-across-models.md)

## Agent tuning

- [DR-0052: A sealed holdout and attempt counting for agent tuning](DR-0052-sealed-holdout-and-attempt-counting.md)
- [DR-0053: Several candidates in one holdout verdict](DR-0053-several-candidates-in-one-holdout-verdict.md)

## Interfaces: guidance, JSON, MCP, badges and inputs

- [DR-0031: Analysis guidance from a catalogue of declared designs](DR-0031-analysis-guidance-catalogue.md)
- [DR-0044: JSON results with a versioned envelope](DR-0044-json-results.md)
- [DR-0045: A local MCP server built on the standard library](DR-0045-local-mcp-server.md)
- [DR-0046: The verdict badge and the pull-request comment](DR-0046-verdict-badge-and-comment.md)
- [DR-0047: Generic JSONL and Inspect AI logs as inputs](DR-0047-jsonl-and-inspect-inputs.md)
- [DR-0060: From blind hand labels to `compare`](DR-0060-hand-labels-to-compare.md)

## Local release

- [DR-0038: Trust boundaries for a local release](DR-0038-local-trust-boundaries.md)
- [DR-0039: Packaging for a local release](DR-0039-local-release-packaging.md)
- [DR-0040: Performance for a local release](DR-0040-local-release-performance.md)
