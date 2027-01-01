# Evaluation facets: what users vary, what they ask, and which statistics answer it

- **Date:** 2026-12-15
- **Status:** draft for the maintainer's review. It maps the platform's coverage; it decides nothing.
- **Prompted by:** the maintainer's request (2026-12-15) to name every lever a user may vary, the levels within each, the questions they ask, the statistics that answer them today, and the gaps.

## 1. Vocabulary

An evaluation is a designed study, so it is described with experimental-design terms. Each term follows generalizability theory and the design-of-experiments literature, as used in R (`lme4`, `gtheory`), SPSS (GLM, MIXED) and Python (`statsmodels`).

| Term | Meaning here | Example |
|---|---|---|
| **Unit of analysis** | What one observation is about, and what is sampled | A case (one input), a conversation, a user |
| **Facet / factor** | Something that varies across observations | Model, prompt, rater, run, time |
| **Level** | One value of a factor | `claude-opus-5-5`, `claude-opus-5-6`, `llama-3-local` |
| **Fixed facet** | The levels are the ones you care about, not a sample | The four models you might deploy |
| **Random facet** | The levels are a sample from a larger population you generalise to | Cases, raters, runs |
| **Crossed** | Every level of one facet meets every level of another | Every model answers every case |
| **Nested** | Each level of one facet occurs within one level of another | Each user's cases belong to one user |
| **Within-case (repeated-measures) factor** | Varied on the same cases, so observations are paired | Models on one suite |
| **Between-case factor** | Each level has its own cases, so groups are independent | Variants each answering their own tickets |
| **Outcome type** | What is recorded per observation | Pass/fail, class label, number, probability, ranking, preference |

Most model and prompt evaluations are **within-case designs with crossed facets** (model × asset × case × run). Their analyses must use the pairing, and most of the gaps below are there.

## 2. The facets users vary

### 2.1 System facets (what the builder changes)

| Facet | Typical levels | Usual role | Typical question |
|---|---|---|---|
| **Model provider / family** | Anthropic, OpenAI, Google, a local Llama | Fixed, within-case | Does the asset work across the models our gateway supports? |
| **Model version** | Opus 5.5 → Opus 5.6 | Fixed, within-case, ordered in time | Is the new version non-inferior before we switch? |
| **Asset** (prompt, skill, workflow, tool, program) | Absent / present (ablation), or variants | Fixed, within-case | Does the skill help over the bare model? Which prompt variant is best? |
| **Configuration** | Temperature, decoding, context size, retrieval settings | Fixed, within-case | Is the result sensitive to this setting? |
| **Asset × model** (interaction) | Skill on 5.5, skill on 5.6, bare 5.5, bare 5.6 | Two crossed fixed factors | Does the skill's benefit hold on the new model (prompt stability across models)? |

### 2.2 Input facets (what varies in the cases)

| Facet | Typical levels | Role | Typical question |
|---|---|---|---|
| **Case / item** | The suite's cases | Random, the usual unit | How hard is each case; does the suite generalise? |
| **Subgroup** (observed) | Language, user segment, region | Fixed, between-case | Does performance differ across subgroups (disparate impact)? |
| **Counterfactual attribute** (manipulated) | Names signalling identity (John Doe, Jonathan Bailey, Pedro Rodriguez, Antoine Jackson) | Fixed, within-base-case | Does changing only the name change the outcome (counterfactual fairness)? |
| **Irrelevant perturbation** | Paraphrase, typo, reordering, formatting | Fixed, within-base-case | Is the output invariant to changes that should not matter (robustness)? |
| **Intersection** of attributes | Name × language | Crossed fixed factors | Is there bias only in combinations? |

### 2.3 Measurement facets (who or what scores)

| Facet | Levels | Role | Question |
|---|---|---|---|
| **Rater** (human or LLM judge) | Raters, judges, judge versions | Random (humans) or fixed (judges) | Do raters agree? Is the judge calibrated to humans? Is it biased? |
| **Rubric dimension / item** | The rubric's items | Fixed | Do the items measure one thing? |

### 2.4 Repetition and time facets

| Facet | Levels | Role | Question |
|---|---|---|---|
| **Run** (replicate) | Repeated runs of the same input | Random, within-case | How repeatable is the output (run-to-run stability)? |
| **Time** (occasion) | Daily or weekly runs in production | Ordered, within-case | Has behaviour drifted, for example after a silent vendor update? |

### 2.5 Outcome types

Pass/fail; class label (binary, multiclass, with a reject option, open-set, multilabel, ordinal); number (score, latency, cost, rating); probability; pairwise preference; ranking. Each analysis below is for particular outcome types.

## 3. Questions, the analyses that answer them, and the gaps

Status: **Have** (a command exists), **Partial** (a workaround or a subset), **Gap** (nothing yet). Ranked within each block by how often the question comes up.

### 3.1 Comparing system facets on the same cases (within-case)

| Question | Outcome | Analysis | Status |
|---|---|---|---|
| Is version B better than A, or not worse within a margin? (Opus 5.5 → 5.6) | Pass/fail | Exact McNemar, Newcombe interval, margin verdict (`compare`) | Have |
| Same, with repeated runs per case | Pass/fail | Paired t interval on per-case pass rates (`compare --repeated`, [DR-0054](../decisions/DR-0054-paired-t-interval-for-repeated-runs.md)) | Have |
| Same | Number | Paired t-test, Hedges' g (`means`) | Have, with a non-inferiority verdict (`--margin`, DR-0037); and two-sided equivalence from the same interval (DR-0062); TOST p-values: **Gap**, US-44 |
| Same | Class label | Paired accuracy comparison by declared task with a margin (`classification compare`, DR-0032) | Have; how predictions moved between classes: **Gap**, US-49 |
| Same | Probability, ranking | Paired AUC test (DeLong), paired Brier difference | **Gap**, US-48 |
| Do **three or more** models or versions differ? (3 vendors + a local model on one suite) | Pass/fail | Cochran's Q, then pairwise McNemar with Holm | Have (`repeated-measures`, DR-0035, 2026-12-15) |
| Same | Number | Repeated-measures ANOVA or a linear mixed model (case as a random effect); Friedman test for ranks | Have: RM ANOVA with Greenhouse-Geisser and Friedman (`repeated-measures`); the mixed model remains a gap |
| Same | Class label | Paired multiclass comparison (per-class McNemar, Stuart-Maxwell for the marginal distribution) | **Gap**, US-49 |
| Which of the k is best, or which are tied with the best? | Any | Pairwise comparisons against a declared reference with Holm adjustment; Bradley-Terry for preferences (`preference`) | Partial (preferences; Holm-adjusted pairwise comparisons inside `repeated-measures`; across separate results: **Gap**, US-51) |
| Does the skill's benefit hold on the new model? (asset × model **interaction**) | Pass/fail | Generalized linear mixed model (logistic, case random intercept) with an interaction term; or a per-case difference-in-differences with a cluster bootstrap | Partial: two-way RM ANOVA on 0/1 values, flagged approximate (DR-0036); the logistic GLMM: **Gap**, US-57 |
| Same | Number | Two-way repeated-measures ANOVA or a linear mixed model with an interaction | Have (`repeated-measures --factor A --factor B`, DR-0036) |
| Is the prompt stable across models? (rank order or effect consistent) | Any | The asset × model interaction above; per-model effects with a test of the asset × model interaction on shared cases; Cochran's Q and I² only when each model has its own cases | **Gap**, US-47 |
| Does a configuration change matter? | Any | As the version comparison | Have |

### 3.2 Comparing independent groups (between-case)

| Question | Outcome | Analysis | Status |
|---|---|---|---|
| Do variants that each answered their own cases differ? | Pass/fail, categories | χ² / Fisher-Freeman-Halton, Cramér's V (`categorical`) | Have |
| Same | Number | Welch t (`means`), Welch ANOVA (`anova`) | Have |
| Which groups differ after the omnibus test? | Number | Games-Howell | **Gap**, US-50 |
| Do observed subgroups differ in pass rate? (disparate impact) | Pass/fail | Newcombe and ratio intervals, Fisher, four-fifths screen, Holm (`disparity`) | Have |
| Same | Number, class label | Subgroup means (Welch ANOVA covers it); per-subgroup classification rates (equalised odds) | Partial / **Gap**, US-59 |

### 3.3 Fairness and robustness (counterfactual, within-base-case)

| Question | Outcome | Analysis | Status |
|---|---|---|---|
| Does changing only the name change the outcome? | Pass/fail | Paired flip rate, Newcombe intervals against a reference variant, Holm across variants, margin verdict (`fairness`) | Have |
| Same | Number (a score, a length, a sentiment) | Paired differences per variant against the reference, with Holm and a margin | **Gap**, US-52 (`means` per pair is a workaround) |
| Same | Class label (a routing decision) | Per-variant flip rate of the predicted class; paired multiclass comparison | **Gap**, US-52 |
| Is there bias only in combinations? (intersectional) | Any | Crossed counterfactual attributes with an interaction test | **Gap**, US-53 |
| Is the output invariant to paraphrase or formatting? | Any | The counterfactual machinery with a perturbation attribute | Partial (pass/fail via `fairness`; named as robustness in US-52) |
| Does a judge favour a position, length or its own family? | Scores, preferences | Judge bias probes (`bias`) | Have |

### 3.4 Measurement quality (raters, judges, instruments)

| Question | Analysis | Status |
|---|---|---|
| Do raters agree? | Raw agreement, Cohen's κ, Krippendorff's α (`agreement`) | Have |
| Is the judge calibrated to humans? | Hit and false-alarm rates with intervals (`judge`); a corrected pass rate (`corrected-rate`) | Have (binary) / **Gap** (multiclass judges), US-55 |
| How reliable is a score across raters? | ICC with SEM (`reliability`) | Have |
| How much variance comes from cases, raters, runs? | G and D studies (`generalizability`) | Have |
| Do rubric items measure one thing? | Cronbach's α, item statistics (`item-analysis`) | Have |
| Item difficulty and discrimination; do items behave the same across groups? | Rasch and 2PL (`irt`), Mantel-Haenszel DIF (`dif`), measurement invariance (`invariance`) | Have |
| Which checks limit the system, where is the suite blind, and what did a prompt change do to each check? | Check-level IRT with outputs as subjects; version as the DIF group | Partial: fitting, test information, DIF and invariance built; the diagnosis and version workflow: US-69 |
| How harsh is each judge, and what is each output's score adjusted for it? | Many-facet Rasch model (outputs × checks × judges) | **Gap**, US-70 |
| Is the instrument valid for its claim? | Validity evidence record (`validity`) | Have |

### 3.5 Stability: repeatability and drift

| Question | Outcome | Analysis | Status |
|---|---|---|---|
| How repeatable is one configuration run to run? | Pass/fail, class label | Per-case consistency across runs (share of cases with unanimous runs), Fleiss' κ across runs | Partial (flaky cases in `compare --repeated`; runs as a facet in `generalizability`); a report of its own: US-45 |
| Same | Number | ICC across runs, within-case SD | Partial (`reliability` with runs as raters); US-45 |
| Has behaviour drifted over time? (silent vendor updates) | Pass/fail | p-chart or CUSUM against a baseline period; a trend test (Cochran-Armitage) | **Gap**, US-46 |
| Same | Number | Individuals / EWMA chart; Mann-Kendall trend test | **Gap**, US-46 |
| Is today's run consistent with the last accepted baseline? | Any | The paired comparison with a margin, run on a schedule (`gate`) | Have |

### 3.6 Classifiers (routers, guardrails, judges)

| Question | Analysis | Status |
|---|---|---|
| Which errors does one classifier make? (binary or multiclass) | Confusion matrix, per-class measures, accuracy with an exact interval, κ, MCC, macro, weighted and micro averages | Have (`classification report`, DR-0032) |
| How does a router handle requests it should hand off? | Coverage and selective accuracy (reject option); known-vs-unknown detection (open-set) | Have (`--reject-label`, `--unknown-label`, DR-0033) |
| Ranking, threshold, calibration of a scored classifier | `roc`, `threshold`, `calibration` | Have |
| How likely is a miss we have not seen? | Clopper-Pearson / rule of three (`plan zero-failure`, compare reports) | Have |

### 3.7 Across all of the above

| Need | Status |
|---|---|
| Multiplicity: many models, variants or subgroups compared at once | Partial (Holm inside `fairness`, `disparity` and the pairwise comparisons of `repeated-measures`; across separate results: US-51) |
| Dependence: cases clustered by user or conversation (US-13) | Partial (paired t interval on per-case pass rates for runs; clusters refused elsewhere) |
| Planning: how many cases for a k-model or interaction study | **Gap**, US-54 (`plan` covers one-proportion and paired two-version designs) |
| Cost and latency beside quality in one decision | Partial (`means` per metric; no joint report: US-56) |

## 4. The gaps, ranked

**Update 2026-12-19:** the remaining gaps now have stories (US-44 to US-59), placed in release slices by the [story map](../discovery/story-map.md), except the linear mixed model for numeric outcomes and clustered dependence beyond the case bootstrap, which the story map lists as known gaps. Rank-based pairwise comparisons after Friedman's test are part of US-50.

**Update 2026-12-15:** items 1, 2 and 3 are built: `repeated-measures` (DR-0034, DR-0035), the classification taxonomy with reject option and open set (DR-0032, DR-0033), and the two-factor interaction (DR-0036, logistic mixed model still open). Plain-language readings (US-37, DR-0037) now open the `means`, `repeated-measures` and interaction reports.

Ranked by how often the question arises in model and asset evaluation, and by how much the alternative misleads:

1. **Three or more models or versions on the same cases:** Cochran's Q and pairwise McNemar for pass/fail; a linear mixed model (or repeated-measures ANOVA) and Friedman for numbers; computed Holm adjustment. This is the "three vendors plus a local model" question, and today it can only be answered pair by pair, adjusted by hand.
2. **Classification by declared task type:** a single-run report for binary and closed-set multiclass, then reject-option and open-set measures (the classification proposal). Routers, guardrails and judges all depend on it.
3. **Asset × model interaction (does the skill still help on the new model?):** a mixed model with an interaction term, or a per-case difference-in-differences with a cluster bootstrap. This is the Opus 5.5 → 5.6 question when a skill or workflow is involved.
4. **Equivalence and non-inferiority for numbers (TOST):** lets "5.6 is not worse on score, latency and cost" be a verdict, as it already is for pass rates.
5. **Run-to-run repeatability as its own report:** per-case consistency, Fleiss' κ or ICC across runs, and the share of unstable cases.
6. **Drift over time:** control charts and trend tests over scheduled runs.
7. **Counterfactual fairness for numbers and class labels, and intersectional attributes.**
8. **Paired AUC and calibration comparisons** for scored classifiers across versions.
9. **Post-hoc comparisons** (Games-Howell; pairwise after Cochran's Q or Friedman).
10. **Planning for k-arm and interaction designs.**

Items 1, 3, 5 and 6 share a foundation: a long-format result table (case × model × asset × run × time → outcome) with declared facets, and a design declaration saying which facets are crossed, nested, fixed or random. Building that once makes each analysis a module over it. That suggests:
- **Foundation:** a declared-design input (CSV, and Promptfoo exports labelled by provider and prompt) recording facets and levels;
- **Then:** the analyses that read it, with the `advise` catalogue gaining the facet dimensions (number of within-case conditions, interaction, time).

## 5. Existing stories this touches

- **US-06** (classifiers): the taxonomy and the single-run report.
- **US-13** (dependence): clustered units, nested facets.
- **US-20** (gateway swapping): runs the same suite through several models; produces the data for gap 1.
- **US-24 and US-12** (reliability, agreement): repeatability across runs.
- **US-42 and US-43** (fairness): numeric and label outcomes, intersections.
- **US-26** (planning): k-arm and interaction designs.
- **US-18** (guidance): new dimensions for within-case conditions, interaction and time.

New stories were needed for five of these, as of 2026-12-15:
- k-condition within-case comparison: built since (`repeated-measures`, DR-0034, DR-0035);
- interaction (asset × model): built since (DR-0036), with the logit-scale model in US-57;
- equivalence for numbers: US-44;
- repeatability: US-45;
- drift: US-46.
