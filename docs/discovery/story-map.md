# Story map

- **Status:** living document, created 2026-12-19. Update it when a story's state changes.
- **Reads with:** the [stories](stories.md) (acceptance criteria), the [product backlog](../product-backlog.md) (order and state) and the [evaluation-facets map](../research/evaluation-facets.md) (which statistic answers which question).

The backbone is what a builder does, left to right, when evaluating an AI system. Each column holds the stories that support that activity. The rows are release slices: the first is what is built; each later slice is the next outcome worth shipping on its own.

**State key:** ✅ complete locally · ◐ partly complete · ○ planned · ◌ deferred

## Backbone

| A. Plan the study | B. Run the system | C. Compare versions and conditions | D. Check stability | E. Check fairness | F. Evaluate classifiers, routers and guardrails | G. Trust the measurement | H. Evaluate task outputs | I. Decide and share |
|---|---|---|---|---|---|---|---|---|
| Declare the claim, choose the method, size the study | Execute the suite against models and tools | Detect and size a difference, or show there is none | Know how much results move run to run and over time | Find attribute-driven or group-level differences | Measure errors by declared task type | Show that raters, judges and instruments deserve trust | Score what the system actually produced | Turn evidence into a ship decision others can read |

## Release slices

| Slice | A. Plan | B. Run | C. Compare | D. Stability | E. Fairness | F. Classifiers | G. Measurement | H. Task outputs | I. Decide |
|---|---|---|---|---|---|---|---|---|---|
| **Built** (rungs 1–5 and the cycle 1 foundations) | ✅ US-19, US-26, US-18, US-39 | ✅ US-03, US-04 | ✅ US-01, US-15, US-34, US-35, US-36, US-13 | ◐ (flaky cases inside US-13) | ✅ US-42, US-43 | ✅ US-06, US-07, US-41, US-40 | ✅ US-12, US-24◐, US-25, US-23, US-14◐ | ◐ meal-planner constraints | ✅ US-02, US-37, US-22◐; ◐ US-38 |
| **1. Model migration** (Opus 5.5 → 5.6, several vendors plus a local model) | ○ US-54 | ○ US-20 | ○ US-44, US-47, US-56 | ○ US-45 | | ○ US-49 | | | ○ US-51 |
| **2. Stability and fairness in depth** | | ○ US-21 | ○ US-50, US-57 | ○ US-46 | ○ US-52, US-53, US-59 | ○ US-48 | ○ US-55, US-05, US-69, US-70 | | |
| **3. Task suites** | | ○ US-27 | | | | ○ US-11 | | ○ US-08, US-09, US-28, US-10, US-29, US-58 | ○ US-38 (workflow diagnosis) |
| **4. Modalities** | | ○ US-16 | | | | | ○ US-17 | ○ US-30, US-31, US-32, US-33 | |
| **5. Benchmark construction** ([own map](story-map-benchmark-construction.md)) | ○ US-60 | | | | | | ○ US-61, US-62, US-64; ◌ US-63 | ○ US-66 | ○ US-65, US-67, US-68 |
| **Deferred** | | | | | | | | | Stakeholder report and publishing |

## Why the slices are cut this way

- **Slice 1, model migration,** answers the question a builder asks when a new model version ships: does everything that worked still work, on quality, cost and latency, and does each asset still help? It needs a real way to run one suite through several models (US-20), verdicts that can say "equivalent" as well as "not worse" (US-44), the effect of an asset on each model (US-47), all metrics in one decision (US-56), how noisy one configuration is (US-45), how a router's predictions moved (US-49), an adjustment across the many comparisons (US-51), and a plan for how many cases to run (US-54). The rest is built: the repeated-measures and interaction analyses, the classification taxonomy, the gate and the plain-language readings. One part is approximate: for pass/fail outcomes the interaction is analysed on 0/1 values (DR-0036) until US-57 adds the logit-scale model in slice 2.
- **Slice 2** deepens what slice 1 starts: drift over time once runs are scheduled, fairness beyond pass/fail (including robustness to paraphrase and classifier error rates by subgroup), check-level IRT for one system's eval suite and judge-severity adjustment (US-69, US-70), post hoc comparisons, paired comparisons of scored classifiers, multiclass judges, the proper model for pass/fail interactions, and local traces to see where a run went wrong.
- **Slice 3** adds task-specific measures on top of the shared statistics. Guardrails (US-11) come first because they reuse the classification work directly.
- **Slice 4** extends the same measures to speech, images, video and the web.
- **Slice 5** turns the measurement tools into a way to build specialized benchmarks: blueprint, key checks, item selection, subset scoring, contamination checks, versions, scoring rules, leaderboards and a benchmark card. It has its own [story map](story-map-benchmark-construction.md) with two slices; subset scoring (US-63) is deferred because it needs models as IRT subjects. Two of its stories also serve model migration and can be pulled into slice 1 if wanted: scoring with pass@k (US-66) and the leaderboard with rank intervals (US-67). The leaderboard needs frozen versions (US-65) and declared scoring (US-66), so pulling it forward brings both.

## Pulled forward

US-20 (swap model gateways) and US-21 (local traces) sit in cycles 03 and 05. They are pulled into slices 1 and 2 because those slices cannot run on real models without them, in the same way the ladder pulled cards forward ([DR-0004](../decisions/DR-0004-ladder-first-sequencing.md)).

## Gaps known but not yet stories

- **US-24 for one-way and multi-facet designs** and the **US-14 follow-ups** (more than two groups, iterative purification, multi-group CFA) are extensions of existing stories, tracked on those stories rather than as new ones.
- **The stakeholder report** stays deferred until its privacy and publishing boundaries are reviewed.
- **A linear mixed model for numeric outcomes** (case and other facets as random effects) is not a story yet; `repeated-measures` and the two-factor interaction cover the balanced, complete designs.
- **Clustered dependence beyond repeated runs:** US-13 is complete for repeated runs (each case's runs averaged into one pass rate, with a paired t interval; DR-0054), but other commands refuse clustered units rather than model them. The map shows US-13 as built for what it delivers; reconciling its scope is ticketed.
- **A run-to-run noise floor for US-42:** the shipped pass/fail counterfactual check counts flips without separating them from the flips a nondeterministic model makes against itself. US-52 adds that floor for scores and labels; the same change for pass/fail is ticketed.
