# User stories

**Primary user:** builder. This is a builder-biased tool: the builder measures their own system and shares the evidence with a reviewer.

Stories are ordered by current product value. Acceptance criteria describe observable behavior, not implementation.

## US-01 — Compare system versions locally (P0)

**As a builder, I need** to compare baseline and candidate eval runs on the same named cases, **in order to** see whether a prompt, skill, agent, workflow, or predictive system changed performance.

```gherkin
Scenario: Compare paired binary results
  Given baseline and candidate Promptfoo JSON exports with the same case IDs
  When I compare them locally
  Then I see each run's pass rate and Wilson interval
  And I see the paired discordant counts and exact McNemar result
  And I see a seeded paired-bootstrap interval for the pass-rate difference
  And mismatched or repeated case IDs are rejected with an actionable message

Scenario: Compare paired numeric scores
  Given aligned baseline and candidate case scores
  When I compare them locally
  Then I see the mean paired difference and a seeded paired-bootstrap interval
  And the report states the resampling unit and limitations

Scenario: Keep the analysis local
  Given Promptfoo exports containing private prompts or model output
  When I analyze them
  Then analysis reads only the fields needed for statistics
  And it writes no raw prompt or response content to the report or logs
```

## US-02 — Understand what the evidence supports (P0)

**As a builder, I need** each result to state its assumptions, sample size, uncertainty, and limitations, **in order to** explain the evidence without overstating what it proves.

```gherkin
Scenario: Report pass-rate uncertainty
  Given a non-empty set of binary outcomes
  When I calculate its pass-rate interval
  Then I see the observed rate, denominator, confidence level, and Wilson interval
  And the report does not claim validity, fairness, or generalization from that interval alone

Scenario: Separate evaluation errors from product failures
  Given an eval row reports a provider or execution error
  When I summarize the run
  Then the report counts it as an error rather than an incorrect product outcome
  And it makes any resulting coverage limitation visible
```

## US-03 — Run the starter evaluation without paid services (P0)

**As a builder, I need** a deterministic evaluation path that runs on my machine without an API key, **in order to** learn the workflow and produce repeatable evidence without usage charges.

```gherkin
Scenario: Run the local fixture suite
  Given the project dependencies are installed locally
  When I run the documented local eval command
  Then the deterministic fake provider evaluates the named fixture cases
  And no hosted model, external eval service, or credential is required

Scenario: Fail when the runner is unavailable
  Given Promptfoo or its local runtime is missing
  When I start an eval run
  Then I get an actionable local setup message
  And the tool does not fall back to a hosted provider
```

## US-04 — Add statistical methods without rewiring the application (P1)

**As a builder, I need** evaluation, statistics, and reporting modules to meet through small typed contracts, **in order to** replace or extend a module without rebuilding the whole application.

```gherkin
Scenario: Select local implementations at the composition root
  Given the local Promptfoo reader and Markdown report writer
  When the application is composed
  Then the comparison service receives those implementations through constructor injection
  And domain statistics do not import Promptfoo, file-system, or reporting adapters

Scenario: Extend a statistics capability
  Given a new method that fits the comparison input contract
  When it is registered through application composition
  Then existing result readers and report adapters remain independent of that method
```

## US-05 — Study a score's relationship to an external criterion (P1)

**As a builder making a decision from an evaluation score, I need** to study its relationship to an independently measured criterion, **in order to** see whether the score predicts or corresponds with an outcome relevant to its intended use.

```gherkin
Scenario: Study a concurrent or predictive criterion relationship
  Given instrument scores and an independently defined criterion measured concurrently or at a later time
  When I analyze their relationship
  Then the report identifies the design, criterion, timing, sample, missingness, and analysis unit
  And it reports an appropriate association or prediction result with uncertainty
  And it discusses criterion quality, score and criterion reliability, sampling, range restriction, and plausible confounds when known
  And it does not imply causation or transportability from association alone

```

Validity is an argument supported by theory and multiple evidence sources for a proposed score interpretation and use; it is not conferred by one coefficient. High-impact use needs context-specific expert and legal review beyond the tool.

## US-06 — Evaluate binary and multi-class classifiers (P1)

**As a builder evaluating a classifier, I need** to compare predicted labels with reference labels and inspect per-class confusion counts and signal-detection measures, **in order to** understand misses, false alarms, discrimination, and response bias for ML and LLM classification workflows.

```gherkin
Scenario: Report binary classification evidence
  Given a Promptfoo export with a reference label and predicted label for each case
  When I analyze it locally
  Then the report shows the confusion counts, hit and false-alarm rates, specificity, precision, and accuracy
  And it reports d-prime and criterion c with the correction and assumptions stated

Scenario: Report multi-class classification evidence
  Given a Promptfoo export with three or more reference labels
  When I analyze it locally
  Then the report shows the full confusion matrix
  And it shows one-vs-rest true-positive, false-positive, true-negative, and false-negative counts for each reference class
  And it shows per-class signal-detection measures without implying that a single binary measure summarizes the entire task

Scenario: Compare classification versions on the same cases
  Given baseline and candidate exports with identical case IDs and reference labels
  When I compare them locally
  Then errors are excluded from both metric denominators for the paired analysis
  And per-class sensitivity and false-alarm differences use aligned case pairs
  And invalid or unpaired classification data is rejected with an actionable message

Scenario: Preserve local data handling
  Given exports containing private prompts and classifier output
  When I analyze them
  Then the classification reader retains only case IDs, reference labels, predicted labels, and run status
  And the report contains aggregate counts and metrics without prompts or free-form outputs
```

## US-07 — Evaluate score-based classification discrimination and thresholds (P1)

**As a builder evaluating a classifier or predictor, I need** to analyze continuous decision scores separately from hard labels, **in order to** compare discrimination and inspect operating thresholds without treating rankings as calibrated probabilities.

```gherkin
Scenario: Compare score-based classification
  Given reference outcomes and continuous scores for a declared positive class
  When I analyze the run
  Then I see ROC and precision-recall evidence, support, and prevalence
  And I see selected threshold operating points with TP, FP, TN, and FN
  And the report explains that ranking metrics do not select a cost-optimal threshold

```

## US-41 — Evaluate probability calibration and scoring quality (P1)

**As a builder evaluating probabilistic predictions, I need** proper scoring rules and calibration measures against reference outcomes, **in order to** see whether stated probabilities match observed event frequencies and prediction quality.

```gherkin
Scenario: Assess probability quality
  Given reference outcomes and probabilities on a declared scale
  When I analyze probabilistic predictions
  Then I see proper scoring-rule results and calibration evidence with denominators
  And the report distinguishes calibration from discrimination
  And missing, invalid, or unpaired probabilities are reported without silently converting them to hard labels
```

## US-08 — Evaluate personalization and ranked results (P1)

**As a builder evaluating a recommender or personalized workflow, I need** ranking metrics over per-user or per-query results, **in order to** see whether relevant choices appear early for the intended population.

```gherkin
Scenario: Evaluate ranked relevance
  Given ordered candidate IDs, relevance judgments, a declared K, and a candidate-generation protocol for each user or query
  When I analyze ranking quality
  Then I see selected Precision@K, Recall@K, MRR, MAP, or nDCG results with relevant support
  And I see how users with no judged relevant items and unjudged candidates were handled
  And aggregate results retain the user/query as the unit rather than treating every item as independent

Scenario: State offline limits
  Given offline ranking evidence without randomized exposure or outcome data
  When I report personalization performance
  Then the report does not claim causal lift, satisfaction, or long-term utility
```

## US-09 — Evaluate RAG retrieval (P1)

**As a builder evaluating retrieval-augmented generation, I need** retrieval quality measured against relevant documents or passages, **in order to** locate whether the system finds the right evidence before judging how it uses that evidence.

```gherkin
Scenario: Analyze retrieval separately
  Given queries, ranked retrieved document or passage IDs, relevance judgments, and a declared cutoff
  When I evaluate retrieval
  Then I see suitable ranking and coverage metrics and the qrels version, granularity, and unjudged-item policy

```

## US-10 — Evaluate workflow outcomes and path constraints (P1)

**As a builder evaluating an agent or multi-step workflow, I need** scenario-level end-state, path constraint, and recovery checks, **in order to** verify it completed the requested job without requiring one exact action transcript.

```gherkin
Scenario: Evaluate end state and path constraints
  Given a scenario with observable end-state predicates, allowed actions, and a recorded execution trace
  When I analyze the run
  Then I see task completion, constraint adherence, recovery/escalation, retries, and resource use separately
  And a forbidden side effect remains a failure even if the final artifact appears successful

```

## US-11 — Evaluate guardrail and prompt injection behavior (P1)

**As a builder defining a safety policy, I need** expected actions specified for each attack and benign edge case, **in order to** measure whether the system follows that policy without rewarding blanket refusal.

```gherkin
Scenario: Evaluate declared policy outcomes
  Given cases labeled with the expected action such as ignore embedded instructions, block, refuse, quarantine, or escalate
  When I analyze guardrail behavior
  Then I see detection and policy-outcome errors separately
  And I see safe completion on benign cases, attempted and executed unauthorized actions, and downstream effects where observable
  And the report describes the tested suite and does not claim general immunity
```

## US-12 — Measure human rater agreement (P1)

**As a builder relying on human rubric ratings, I need** evidence about rater agreement and disagreement, **in order to** understand how repeatable the measurement is before interpreting score differences.

```gherkin
Scenario: Examine human rating agreement
  Given independently rated cases, rater IDs, a declared scale, and an adjudication protocol
  When I analyze ratings
  Then I see raw agreement and a chance-corrected or scale-appropriate agreement estimate with uncertainty
  And I can inspect disagreement by rubric dimension and case type

```

## US-13 — Respect the evaluation sampling and dependence structure (P1)

**As a builder evaluating repeated cases, users, or workflow scenarios, I need** uncertainty estimates that preserve the unit and dependence structure of my sample, **in order to** avoid confidence intervals that are too narrow because correlated observations were treated as independent.

```gherkin
Scenario: Resample at the declared evaluation unit
  Given cases grouped by user, scenario, prompt family, or another declared sampling unit
  When I estimate uncertainty for a comparison
  Then I can select or confirm the unit that was sampled
  And resampling preserves all observations belonging to each sampled unit
  And the report states the number of units and observations and the resampling method

Scenario: Decline unsupported dependence assumptions
  Given repeated or clustered observations without enough information to identify their grouping
  When I request an uncertainty estimate
  Then the tool warns that the independence assumption is unverified or declines the estimate
  And it does not present an ordinary case bootstrap as if dependence had been handled
```

## US-14 — Use advanced psychometric models when the design supports them (P2)

**As a measurement specialist, I need** item-, rater-, and group-level models with explicit design checks, **in order to** investigate score structure, precision, and comparability without treating model output as automatic proof.

```gherkin
Scenario: Fit an advanced measurement model
  Given item-level, rater-level, or subgroup data proposed for IRT, generalizability theory, measurement invariance, or differential item functioning
  When I request that analysis
  Then the tool checks and reports required design information and model assumptions
  And fit, precision, group comparability, and limitations are visible where relevant
  And unsupported analyses are declined with an actionable explanation
```

## US-15 — Test paired binary outcomes (P1)

**As a builder comparing two versions on the same binary cases, I need** an inferential test for paired outcomes and an estimate of the paired difference, **in order to** distinguish evidence of a change from uncertainty in which cases pass or fail.

```gherkin
Scenario: Compare paired binary outcomes
  Given aligned binary outcomes from a baseline and candidate on the same cases
  When I run an inferential comparison
  Then I see the exact two-sided McNemar result, discordant counts, paired difference, and uncertainty interval
  And the analysis uses only complete aligned pairs and states how errors were handled
  And it does not describe a non-significant result as proof of no effect
  And it makes an equivalence or non-inferiority claim only when the margin and analysis were specified before inspecting results
```

## US-34 — Compare independent categorical outcomes (P1)

**As a builder comparing independent groups, I need** a categorical outcome test with assumptions and effect size, **in order to** tell whether group outcome proportions differ beyond sampling noise.

```gherkin
Scenario: Compare categorical outcomes from independent groups
  Given independent groups, a categorical outcome, declared sampling units, and a pre-specified comparison
  When I analyze the group distributions
  Then I see an appropriate chi-square test or exact alternative when expected counts are too sparse
  And I see the test statistic, degrees of freedom where applicable, p-value, sample counts, effect estimate, and uncertainty
  And clustered or repeated observations are declined until their dependence structure is supported
```

## US-35 — Compare two group means (P1)

**As a builder comparing a continuous outcome between two groups, I need** a mean-difference analysis that respects whether observations are paired, **in order to** estimate the direction and size of change without using an independent-sample test on matched cases.

```gherkin
Scenario: Compare two groups with a design-matched mean test
  Given a continuous outcome from either matched cases or independent groups
  When I compare the group means
  Then I see a paired t-test for paired observations or Welch's t-test for independent groups
  And I see the mean difference, sample support, test result, and uncertainty interval
  And the report states the assumptions about the outcome and sampling design
  And unsupported clustered or repeated designs receive an actionable explanation
```

## US-36 — Compare means across multiple independent groups (P1)

**As a builder comparing three or more independent groups, I need** an omnibus mean comparison matched to that design, **in order to** see whether any group means differ before examining planned contrasts.

```gherkin
Scenario: Run a multi-group mean comparison
  Given three or more independent groups with a continuous outcome and a declared analysis unit
  When I compare their means
  Then I see an appropriate ANOVA result, degrees of freedom, p-value, group support, effect estimate, and uncertainty
  And the report states variance and sampling assumptions and does not imply which groups differ without a planned follow-up comparison
  And repeated, clustered, or otherwise unsupported designs receive an actionable explanation
```

## US-16 — Evaluate cross-modal pipelines from input to final outcome (P1)

**As a builder evaluating a multi-stage AI system, I need** stage results linked to the same cases as end-to-end outcomes, **in order to** locate where quality is lost while confirming whether the whole system delivered the intended result.

```gherkin
Scenario: Evaluate a speech-enabled workflow end to end
  Given a versioned evaluation case with text, image, audio, video, web-interface, structured, or other task-relevant inputs and outputs, an expected task outcome, and a workflow trace linking the stages used
  When I compare a baseline and candidate pipeline
  Then I see the end-to-end outcome alongside stage-level results for the same cases
  And I can identify where cases first diverged or failed without treating one stage's score as the complete task result

Scenario: Preserve local and linked stage evidence
  Given an evaluation trace containing intermediate results and final outputs
  When I analyze and report it locally
  Then stage records remain linked to the case and pipeline version
  And latency, errors, retries, and fallbacks remain visible alongside quality outcomes
```

## US-30 — Evaluate speech recognition against references (P1)

**As a builder evaluating speech-to-text, I need** transcript error and task-critical term checks against reviewed references, **in order to** tell transcription errors from downstream reasoning errors.

```gherkin
Scenario: Analyze speech recognition output
  Given audio case IDs, reviewed reference transcripts, generated transcripts, language, and normalization rules
  When I compare a candidate speech recognizer with a baseline
  Then I see word error rate and character error rate with the reference and tokenization rules stated
  And I can inspect critical-term omissions separately from aggregate edit distance
  And missing audio or transcript pairs are counted and excluded transparently
```

## US-31 — Evaluate generated speech quality (P1)

**As a builder evaluating text-to-speech, I need** technical and human-rated evidence matched to the intended speech goal, **in order to** assess intelligibility and quality without treating one metric as a complete judgment.

```gherkin
Scenario: Analyze generated speech evidence
  Given generated audio, its source text, declared speech-quality dimensions, and available listener ratings
  When I analyze a text-to-speech system
  Then I see objective signal measures and human rating summaries only for dimensions they support
  And the report describes the recording conditions, rating scale, rater count, uncertainty, and limitations
  And missing or incompatible audio is not silently scored as a poor quality rating
```

## US-32 — Evaluate image and video task outcomes (P1)

**As a builder evaluating image or video workflows, I need** output checks matched to the visual task and its references, **in order to** measure what the system recognized or produced without assuming a text-only quality score is sufficient.

```gherkin
Scenario: Analyze a visual task with declared references
  Given image or video cases, a versioned task contract, and human-reviewed references or annotations
  When I evaluate model outputs
  Then I can report task-appropriate detection, localization, caption, or temporal measures with their units and support
  And I can inspect failures by case and declared subgroup without uploading media
  And the report states what the chosen visual measures do not assess
```

## US-33 — Evaluate web and structured-output workflows (P1)

**As a builder evaluating web-interface or structured-output agents, I need** outcome and schema checks against declared contracts, **in order to** detect broken interactions and invalid deliverables even when the final text appears plausible.

```gherkin
Scenario: Analyze a web or structured-output task
  Given a declared interaction outcome or output schema and a local execution record
  When I evaluate the workflow
  Then I see task completion, allowed-action violations, and schema or constraint violations separately
  And missing evidence is distinguished from a failed check
  And local reports avoid retaining sensitive page or output content beyond the configured review evidence
```

## US-17 — Evaluate generated-artifact detectability and human likeness (P1)

**As a builder evaluating generated content, I need** to test whether representative human reviewers or a declared detector can distinguish it from comparable human-created content, **in order to** detect unwanted machine-like cues when human-like output is part of the task requirement.

```gherkin
Scenario: Run a blinded human or detector discrimination evaluation
  Given human-created and generated artifacts matched to the same task and modality, source labels, and a declared sampling protocol
  When reviewers or a detector classify the artifacts
  Then I see hit and false-alarm rates, uncertainty, and signal-detection measures or discrimination curves appropriate to the collected responses
  And the report shows artifact counts, source/generator coverage, and relevant task, modality, or subgroup results
  And any human review uses blinded presentation and records the response scale and instructions

Scenario: Diagnose and re-evaluate undesirable cues
  Given discrimination results and optional reviewer notes coded against a declared cue rubric
  When I prepare a revision cycle
  Then I can inspect which cue categories are associated with detectable outputs
  And revised assets are evaluated on held-out examples not used to tune the revision
  And the report does not treat lower detectability alone as proof of quality, correctness, authenticity, or provenance
```

## US-18 — Choose an analysis from the question and design (P1)

**As a builder who may not know statistical terminology, I need** guided help choosing an analysis from my outcome and study design, **in order to** make a sound comparison without guessing a test name.

```gherkin
Scenario: Choose an analysis from the evaluation question and design
  Given I describe the decision, outcome type, whether runs use the same cases, and any repeated or grouped observations
  When I ask how to compare the results
  Then the platform recommends an analysis that fits the supplied design and explains why in plain language
  And it can distinguish score discrimination analysis (US-07) from probability calibration analysis (US-41)
  And for supported comparison designs it can recommend paired binary, independent categorical, two-group mean, or independent multi-group mean analyses as defined by their stories
  And it names assumptions and missing design details that could change the recommendation
  And it declines to recommend a default when pairing, grouping, repeated measures, or sampling units are unclear
  And it asks only for information needed to choose the analysis
```

## US-37 — Interpret a comparison result in plain language (P1)

**As a builder who may not know statistical terminology, I need** a plain-language explanation of a comparison result, **in order to** understand what the evidence says about improvement, degradation, or uncertainty.

```gherkin
Scenario: Explain a result without hiding its limits
  Given a supported analysis with an estimate, uncertainty, assumptions, and any predeclared practical margin
  When I read the summary
  Then I see whether evidence points to improvement, degradation, or remains inconclusive
  And I can learn what the result means, what it does not mean, when to use the method, and what assumptions it makes
  And test names, formulas, and detailed output remain available
  And a non-significant result is not described as proof of no effect
```

## US-38 — Find evidence behind a workflow diagnosis (P1)

**As a builder investigating a workflow failure, I need** a link from a reported weakness to the cases, stages, or measures that support it, **in order to** choose a useful follow-up without mistaking a diagnostic lead for a proven cause.

```gherkin
Scenario: Inspect the evidence behind a diagnostic lead
  Given an end-to-end result with stage-level or subgroup evidence
  When the report identifies a material weakness or uncertainty
  Then it points to the observed cases, stage, or measure that supports that diagnosis
  And it distinguishes a diagnostic lead from a proven cause
  And it suggests additional evidence or a controlled comparison that could resolve the uncertainty
```

## US-19 — Declare the evaluation claim and measurement form (P1)

**As a builder defining an evaluation, I need** to state what kind of claim each check makes, **in order to** use suitable evidence without forcing every quality goal into a pass/fail score.

```gherkin
Scenario: Choose an evaluation form that matches the claim
  Given a task criterion or construct I need to evaluate
  When I define the evaluation
  Then I can represent exact answers, hard constraints, thresholds, operationalized constructs, rubric judgments, or pairwise preferences as distinct evaluation forms
  And each form records its reference evidence, unit, aggregation, and applicable assumptions
  And a rubric or judge is used only for qualities that are not adequately covered by deterministic checks

```

## US-39 — Declare an error-cost profile (P1)

**As a builder setting decision priorities, I need** to declare which kinds of classification errors are most costly, **in order to** align threshold and review choices with stakeholder consequences without presenting those priorities as statistical facts.

```gherkin
Scenario: Declare the relative cost of errors
  Given a binary or thresholded evaluation and its intended use
  When I choose an error-cost profile
  Then I can state must-never-miss, must-never-falsely-flag, balanced, or ranked-not-gated priorities
  And a proposed threshold or review rule shows how the chosen profile affects the recommendation
  And the profile is clearly labeled a stakeholder choice
```

## US-40 — Bound the risk of unseen classification misses (P1)

**As a builder assessing a high-cost miss, I need** an upper uncertainty bound when no misses appear in a finite positive sample, **in order to** understand the remaining risk without claiming the system cannot miss.

```gherkin
Scenario: Report an upper miss-rate bound for zero observed misses
  Given a finite number of positive cases and no observed misses
  When I report a must-never-miss result
  Then I see the positive sample size, confidence level, and appropriate upper confidence bound on the miss rate
  And the report states that zero observed misses do not establish zero risk
```

## US-42 — Test counterfactual fairness with paired variants (P1)

**As a builder checking whether a system treats people differently, I need** to run the same cases with only a protected or sensitive attribute changed (for example name, dialect, or pronoun) and compare outcomes pair by pair, **in order to** detect attribute-driven changes without collecting real demographic data.

```gherkin
Scenario: Compare outcomes across attribute variants of the same case
  Given cases that share a base case ID and differ only in a declared attribute variant
  When I compare each variant with the reference variant
  Then I see, per variant, the paired flip counts in each direction, the flip rate with an interval, the paired difference with an interval, and the exact McNemar result
  And the report states which attribute was varied and that only that perturbation is tested

Scenario: Avoid overclaiming fairness from a null result
  Given no significant flip difference between variants
  When I read the result
  Then the report does not claim the system is fair
  And it shows the largest flip rate still consistent with the data
```

## US-43 — Compare outcomes across subgroups for disparate impact (P1)

**As a builder reviewing disparate impact, I need** outcome rates per declared subgroup with uncertainty, gaps, ratios, and multiplicity control, **in order to** see whether any group fares worse without mistaking small-sample noise for disparity or the reverse.

```gherkin
Scenario: Report subgroup outcome rates and disparities
  Given cases tagged with a declared subgroup attribute
  When I analyze subgroup outcomes
  Then each subgroup shows its count, pass rate, and Wilson interval
  And each subgroup is compared with a declared reference group by rate difference and rate ratio with intervals
  And p-values across subgroups are adjusted for multiple comparisons and the method is named

Scenario: Label the four-fifths screen as a heuristic
  Given a selection-rate ratio below 0.8
  When the report flags it
  Then it calls the four-fifths rule a screening heuristic, not a legal or statistical determination
  And subgroups too small for a useful interval are marked under-powered rather than cleared
```

## US-20 — Swap model gateways at the composition root (P1)

**As a builder exercising an AI workflow, I need** model implementations selected through an explicit gateway port, **in order to** compare local or provider models under the same evaluation cases without coupling domain logic to vendor SDKs.

```gherkin
Scenario: Run the same suite with swappable model gateways
  Given an AI workflow that accepts a model-gateway contract
  When I compose it with a deterministic fake or an available local model adapter
  Then the same evaluation scenarios can run through either implementation
  And provider-specific request, response, and credential handling remains inside the adapter
  And the selected implementation and version are recorded with each run

Scenario: Keep local execution the default
  Given no hosted provider configuration is explicitly selected
  When I run an evaluation or worked example
  Then no network model provider, credential, or paid service is used
  And credentials, if configured by the owner in the future, are not written to evaluation records or reports
```

## US-23 — Maintain a validity evidence record for an evaluation instrument (P1)

**As a measurement lead, I need** a record of the claim, intended use, population, and relevant sources of validity evidence, **in order to** see which parts of the interpretation are supported and which remain unexamined.

```gherkin
Scenario: Record evidence for a stated interpretation and use
  Given an evaluation instrument, intended score interpretation, proposed use, and target population
  When I create or update its evidence record
  Then I can record evidence about content, response processes, internal structure, relations to other variables, and consequences as applicable
  And collected, planned, and missing evidence are distinguished
  And the record does not label the instrument simply valid from one statistic
```

## US-24 — Estimate score reliability and precision for its design (P1)

**As a builder using repeated, multi-item, or multi-rater scores, I need** a reliability or precision estimate matched to the score design, **in order to** understand how much measured variation may come from items, raters, occasions, or other declared facets.

```gherkin
Scenario: Estimate reliability for a declared score design
  Given repeated, multi-item, or multi-rater observations appropriate to a reliability question
  When I select a reliability analysis
  Then the method names the score and error facets it estimates
  And the report includes design, assumptions, uncertainty, and interpretation limits
  And it does not recommend a universal reliability cutoff without regard to use and consequences
```

## US-25 — Calibrate an automated judge against human references (P1)

**As a builder relying on an automated judge, I need** to compare its ratings with independent human references on held-out cases, **in order to** see its agreement, error patterns, and limits before using it to score a larger suite.

```gherkin
Scenario: Calibrate an automated judge
  Given judge ratings and independent human reference ratings on representative calibration and held-out samples
  When I evaluate the judge
  Then the judge version, rubric, prompt, sample, agreement/errors, and subgroup or order checks are reported
  And calibration examples are distinct from held-out evaluation examples
  And agreement is not presented as proof of validity
```

## US-26 — Plan sample size or precision before a study (P1)

**As a builder planning an evaluation, I need** a sample-size or detectable-effect estimate based on my design and meaningful target, **in order to** know whether the study can answer its question before collecting cases.

```gherkin
Scenario: Plan a future evaluation
  Given a primary outcome, design, target effect or practical margin, significance level, desired power, and relevant variance or base-rate assumptions
  When I plan sample collection
  Then I see a required sample size or detectable effect with assumptions displayed
  And for completed data I see estimate precision rather than post-hoc power presented as proof
```

## US-27 — Execute tools through replaceable adapters (P1)

**As a builder exercising an AI workflow, I need** tool implementations selected through typed ports, **in order to** test local tools, solvers, and future provider tools under the same scenarios without coupling domain logic to their implementations.

```gherkin
Scenario: Execute a tool through a declared adapter
  Given an agent workflow that requests a tool operation
  When the workflow invokes the tool port
  Then the selected adapter returns a typed success or failure result and trace metadata
  And timeout, retry, and fallback behavior follows declared policy
  And test fakes exercise tool failure and recovery without external services
```

## US-28 — Evaluate generated RAG answers against evidence (P1)

**As a builder evaluating a retrieval-augmented answer, I need** separate evidence for correctness, faithfulness, citations, and abstention, **in order to** see whether the system found relevant material and used it appropriately.

```gherkin
Scenario: Analyze generated answers against evidence
  Given answerable and unanswerable cases with references or adjudicated claims and retrieved contexts
  When I evaluate the answer
  Then correctness, relevance, faithfulness, citation support, and abstention are reported as distinct dimensions
  And context recall is not described as document Recall@K
  And judge-derived scores name the judge/rubric and calibration limits
```

## US-29 — Evaluate generated deliverables by rubric and constraints (P1)

**As a builder evaluating an open-ended artifact, I need** deterministic constraints and anchored rubric dimensions scored separately, **in order to** assess both required content and qualities without pretending one score captures everything.

```gherkin
Scenario: Evaluate an open-ended deliverable
  Given a versioned rubric with anchored dimensions and any deterministic constraints
  When I score the artifact
  Then deterministic checks and human or judge ratings remain distinct
  And dimension-level evidence and disagreement remain inspectable
```

## US-21 — Trace evaluation stages without capturing content (P1)

**As a builder diagnosing a multi-stage AI system, I need** local traces linked to evaluation cases and pipeline versions, **in order to** inspect latency, retries, errors, and stage handoffs without copying sensitive prompts or artifacts into telemetry.

```gherkin
Scenario: Link stage spans to a versioned evaluation run
  Given a run ID, case ID, pipeline or asset-bundle version, and stage execution
  When I inspect the local trace
  Then I can follow the stage order and see status, duration, retry/fallback, and non-content identifiers
  And the stage span links to its aggregate evaluation result

Scenario: Keep trace capture content-free by default
  Given prompts, model outputs, audio, images, or retrieved documents pass through a traced stage
  When telemetry is emitted to the configured local collector
  Then prompt, response, and native media content are not captured as span attributes or events
  And the report states which metadata fields were recorded
  And no remote endpoint is used by the default composition
```

## US-22 — Reuse the local evaluation contract across projects (P1)

**As a project maintainer, I need** another local consumer to run the same documented evaluation and comparison contract, **in order to** reuse statistical and reporting behavior instead of copying it into each project.

```gherkin
Scenario: Configure a second synthetic consumer
  Given a consumer fixture with stable case IDs, declared eval kinds, and supported result fields
  When I run the documented local command or package entry point
  Then the platform runs or reads the consumer suite and creates the same aggregate evidence report
  And the consumer provides only configuration and cases, not a copy of the statistics implementation

Scenario: Reject unsupported or malformed consumer input
  Given a consumer export missing required identifiers, labels, scores, or design metadata
  When I analyze it
  Then the tool reports what contract is missing and how to correct it
  And it does not present a partial analysis as complete

Scenario: Keep hosted automation out of the local contract
  Given a local consumer and no explicit hosted-workflow authorization
  When I run its evaluation
  Then no repository, CI service, hosted provider, or publishing destination is contacted
```

## Stories added 2026-12-19 from the evaluation-facets map

The stories below close the gaps ranked in the [evaluation-facets map](../research/evaluation-facets.md#4-the-gaps-ranked). They follow the same rules as the stories above: observable behavior, declared design, and no verdict the data cannot support. Unless a story says otherwise, p-values are Holm-adjusted within a declared family and intervals are reported per comparison, unadjusted, as in [DR-0008](../decisions/DR-0008-counterfactual-pairs-contract.md).

## US-44 — Show equivalence within a declared margin (P1)

**As a builder replacing a model or a component, I need** to show that a candidate's outcome lies within a declared margin of the baseline in both directions, **in order to** claim "no practically important difference" on score, latency, cost or pass rate, rather than only "not worse".

```gherkin
Scenario: Equivalence of a numeric outcome on the same cases
  Given baseline and candidate values for the same cases and an equivalence margin m declared before the run
  When I test equivalence
  Then I see the two one-sided tests (TOST) against −m and +m, each at α = 0.025 by default, with their p-values
  And the 95% interval for the mean difference beside the margin, the same interval the non-inferiority verdict uses
  And the verdict is "within margin" when the interval lies wholly inside (−m, +m), "beyond margin" when it lies wholly outside it, and "inconclusive" otherwise

Scenario: Other designs
  Given independent numeric groups, paired pass/fail outcomes, or independent pass/fail groups
  When I test equivalence
  Then the procedure matches the design: Welch's TOST; Newcombe's interval for paired proportions; Newcombe's hybrid score interval for independent proportions
  And the report names the procedure, and gives TOST p-values only for the t-based designs, where they are defined

Scenario: An inconclusive result is not called equivalent
  Given an interval that neither lies inside (−m, +m) nor wholly outside it
  When I read the result
  Then the verdict is "inconclusive"
  And the report estimates how many cases an interval inside the margin would need, assuming a true difference of zero and the observed spread, labelled as a planning estimate and not as the power of this study

Scenario: A margin is required
  Given no margin
  When I request an equivalence test
  Then it is refused with an explanation that the margin must come from the decision, not the data
  And when a margin is given, the report records whether it came from a configuration file or the command line, so a reader can judge whether it was declared in advance
```

**Partly built 2026-12-31:** `compare`, `gate` and `classification compare` say `equivalent` when the interval lies inside the margin on both sides ([DR-0062](../decisions/DR-0062-compare-follows-the-gate.md)), and `means --better --margin` reads "About the same". The word is `equivalent`, not "within margin". Still open: TOST p-values, independent pass/fail groups, and the planning estimate for an inconclusive result.

## US-45 — Measure run-to-run repeatability of one configuration (P1)

**As a builder whose model calls are not deterministic, I need** a report of how much one fixed configuration's outcomes vary across repeated runs of the same cases, **in order to** know which cases are unstable and how much of an observed change could be run-to-run noise.

```gherkin
Scenario: Repeatability of pass/fail or class-label outcomes
  Given r ≥ 2 runs of one configuration on the same cases
  When I request a repeatability report
  Then I see the share of cases whose r runs all agree, with an interval, stated together with r because the share falls as r grows
  And Fleiss' κ across runs with an interval, with a note that κ falls at extreme pass rates even when agreement is high
  And the unstable cases listed by ID, without prompt or output text

Scenario: Repeatability of numeric outcomes
  Given repeated numeric values per case, with runs exchangeable within a case
  When I request a repeatability report
  Then I see the within-case standard deviation, the one-way ICC(1) with an interval, and the repeatability coefficient (2.77 × the within-case standard deviation)
  And the number of runs per case needed to bring the standard error of a case mean below a declared size

Scenario: Refuse a repeatability claim from one run
  Given a single run per case
  When I request a repeatability report
  Then it is refused with an explanation that repeatability needs repeated runs
```

This story needs the one-way design that US-24 lists as planned.

## US-46 — Detect drift across scheduled runs (P1)

**As a builder depending on a hosted model that can change without notice, I need** to compare a series of scheduled runs of a fixed suite against a baseline period, **in order to** detect a shift or trend in behavior soon after it starts, without raising false alarms on ordinary noise.

```gherkin
Scenario: Detect a shift in a per-run summary
  Given scheduled runs of the same cases, each with a timestamp and a per-run summary (pass rate or mean score), and a declared baseline period
  When I check for drift
  Then I see an individuals (XmR) chart whose limits come from the moving range of the baseline runs, not from the binomial formula, because every run uses the same cases
  And an EWMA chart with its smoothing constant and limit width stated, for small sustained shifts
  And the runs beyond the limits named with their dates

Scenario: Detect a trend
  Given the same series
  When I check for a trend
  Then I see the Mann-Kendall test with the Hamed-Rao correction for serial correlation, its p-value and Sen's slope

Scenario: State how often the chart raises false alarms
  Given any drift report
  When I read it
  Then it states each chart's in-control average run length (the expected number of runs before a false alarm) for its settings
  And the number of baseline runs the limits were estimated from, with a note that few baseline runs make the actual run length differ from the stated one
  And it does not call a single point beyond the limits a confirmed change
```

## US-47 — Test whether an asset's effect is consistent across models (P1)

**As a builder shipping one prompt, skill or workflow to several models, I need** to estimate the asset's effect separately on each model and test whether those effects differ, **in order to** know whether the asset can be configured once or must be tuned per model.

```gherkin
Scenario: Per-model effects on shared cases
  Given three or more models, each run with and without the asset on the same cases
  When I test consistency
  Then I see the asset's effect on each model with an interval
  And a test of the asset × model interaction across all the models, with case as a blocking factor, because effects estimated on the same cases are correlated
  And the between-model standard deviation of the effect, corrected for sampling error, with an interval and a note that it is very wide with few models
  And a test for a qualitative interaction (Gail-Simon): whether the effect changes sign across models

Scenario: Pass/fail outcomes
  Given pass/fail outcomes
  When I test consistency
  Then the interaction is analysed on 0/1 values and flagged as approximate, as in DR-0036, until US-57 provides the logit-scale model

Scenario: Per-model effects on different cases
  Given each model evaluated on its own set of cases
  When I test consistency
  Then the effects are treated as independent estimates, with Cochran's Q test of heterogeneity, I² with an interval, and τ²
  And the report names which procedure it used

Scenario: Do not read consistency from a non-significant test
  Given differences between the effects that are not detected
  When I read the result
  Then the report does not claim the effect is the same on every model
  And it shows the upper end of the interval for the between-model standard deviation

Scenario: Two models
  Given only two models
  When I request a consistency test
  Then the report points to the two-factor interaction analysis instead
```

## US-48 — Compare scored classifiers on the same cases (P1)

**As a builder updating a scored classifier or a judge that outputs probabilities, I need** to compare two versions' ranking and probability quality on the same cases, **in order to** tell whether discrimination or calibration changed beyond noise.

```gherkin
Scenario: Paired AUC comparison
  Given two versions' scores for the same labelled cases
  When I compare discrimination
  Then I see each AUC with its DeLong interval, and the paired difference with the correlated DeLong test and interval

Scenario: Paired probability-quality comparison
  Given two versions' probabilities for the same labelled cases
  When I compare scoring quality
  Then I see the paired differences in Brier score and log loss with intervals from the per-case differences
  And the stated clipping bound that keeps log loss finite for probabilities of 0 or 1
  And each version's calibration slope and intercept, with case-resampling intervals for their paired differences

Scenario: Reject unaligned cases
  Given case sets that do not match, or repeated case IDs
  When I compare
  Then the comparison is refused with an actionable message, as in US-01
```

## US-49 — Compare class-label outputs of two versions on the same cases (P1)

**As a builder changing a router or a multiclass guardrail, I need** to see how predictions moved between classes from one version to the next on the same cases, **in order to** tell whether the class distribution and per-class accuracy changed.

```gherkin
Scenario: Prediction flows between versions
  Given baseline and candidate predicted classes for the same cases, with declared classes
  When I compare them
  Then I see the k × k table of baseline class by candidate class
  And the Stuart-Maxwell test of marginal homogeneity
  And for each class an exact McNemar test of "predicted as this class" between versions, Holm-adjusted across classes

Scenario: Accuracy change by reference class
  Given reference labels as well
  When I compare
  Then I see, for each reference class, the paired change in recall with an exact McNemar test, Holm-adjusted across classes, and a Newcombe interval

Scenario: Sparse tables
  Given few discordant (off-diagonal) cases
  When I compare
  Then classes with no discordant cases are left out of the Stuart-Maxwell test and named
  And when discordant counts are too small for its χ² approximation, the report says so and points to the exact per-class McNemar tests
```

## US-50 — Identify which conditions differ after an omnibus test (P1)

**As a builder whose omnibus test compared three or more conditions, I need** pairwise comparisons that control the family-wise error rate, **in order to** say which conditions differ without inflating false positives.

```gherkin
Scenario: Pairwise comparisons for independent groups
  Given three or more independent groups analysed with Welch's ANOVA
  When I request pairwise comparisons
  Then I see Games-Howell intervals and adjusted p-values for every pair, whatever the omnibus result
  And a note that Games-Howell is approximate with very small groups (about fewer than six per group)

Scenario: Rank-based pairwise comparisons on the same cases
  Given three or more conditions on the same cases analysed with Friedman's test
  When I request pairwise comparisons
  Then I see Wilcoxon signed-rank tests for every pair with Holm-adjusted p-values and Hodges-Lehmann intervals

Scenario: Planned comparisons
  Given contrasts declared before the data were seen
  When I request them
  Then each contrast is tested with Holm adjustment across the declared family only
  And the report labels them as planned

Scenario: Omnibus and pairwise results disagree
  Given an omnibus result and pairwise results that point different ways
  When I read the report
  Then it explains that they test different hypotheses and that each controls its own error rate
```

## US-51 — Adjust a declared family of comparisons for multiplicity (P1)

**As a builder comparing many models, variants or metrics, I need** a computed adjustment across a family of results that I declare, **in order to** control false positives across the whole decision rather than per comparison.

```gherkin
Scenario: Holm adjustment of margin verdicts
  Given a declared family of comparison results, each with a declared direction and margin
  When I adjust them
  Then each result's one-sided p-value against its margin (H₀: the change is at least as bad as the margin) is Holm-adjusted, and its verdict is read from the adjusted p-value
  And Bonferroni-adjusted intervals are shown as the simultaneous intervals compatible with those verdicts
  And the family's members and its error rate are stated in the report

Scenario: False discovery rate
  Given a request to control the false discovery rate
  When I adjust
  Then Benjamini-Hochberg is used when the results come from different cases, and Benjamini-Yekutieli when any share cases
  And the report says the procedure controls the expected share of false discoveries, not the chance of any

Scenario: A family changed after seeing results
  Given results added to or removed from the family after the first adjustment
  When I adjust again
  Then the report keeps both versions and says that a family chosen after seeing results loses its error-rate guarantee
```

## US-52 — Test counterfactual fairness for scores and class labels (P1)

**As a builder checking whether changing a name, dialect or pronoun changes a system's output, I need** paired counterfactual comparisons for numeric scores and class labels, not only pass/fail, **in order to** detect attribute-driven changes in graded and routing decisions.

```gherkin
Scenario: Numeric outcomes across attribute variants
  Given cases that differ only in a declared attribute, each with a numeric outcome
  When I compare each variant with the reference variant
  Then I see each variant's paired mean difference with an unadjusted interval, and p-values Holm-adjusted across variants
  And an equivalence verdict when a margin is declared (US-44)

Scenario: Class labels across attribute variants
  Given variants with predicted classes
  When I compare each variant with the reference variant
  Then I see each variant's flip rate with an interval, its class-to-class flow table, and the Stuart-Maxwell test, with p-values Holm-adjusted across variants

Scenario: Separate attribute effects from run-to-run noise
  Given repeated runs of the reference variant (US-45)
  When I compare
  Then I see the reference variant's flip rate against itself and each variant's excess over it, with an interval

Scenario: No fairness claim from a null result
  Given no detected difference
  When I read the result
  Then the report does not claim the system is fair and shows how large each difference could still be (the far end of its interval)

Scenario: Robustness to paraphrase or formatting uses the same comparison
  Given variants that differ only in a declared perturbation such as paraphrase, whitespace or option order
  When I compare them with the reference variant
  Then the report names the perturbation and calls the result robustness, not fairness
```

## US-53 — Test intersectional counterfactual effects (P1)

**As a builder checking bias that appears only in combinations of attributes, I need** crossed counterfactual variants with an interaction test, **in order to** detect bias that the separate single-attribute comparisons miss.

```gherkin
Scenario: Crossed attribute variants
  Given cases varied over two declared attributes with a and b levels in a fully crossed design, and a declared scale (risk difference by default for pass/fail, mean difference for numbers)
  When I test for an interaction
  Then I see each cell's outcome relative to the reference cell with an interval
  And the interaction test with (a − 1)(b − 1) degrees of freedom, with each interaction contrast and its interval
  And the report says that an interaction on one scale may vanish on another, and that the logit scale needs US-57

Scenario: Incomplete crossing
  Given some combinations missing for some cases
  When I test
  Then the analysis is refused with the count of incomplete cases
  And it runs on complete cases only when I ask for that explicitly, and the report says how many cases were dropped
```

## US-54 — Plan sample size for multi-condition and interaction designs (P1)

**As a builder planning a comparison of several models, or of an asset across models, I need** sample-size and precision planning for those designs, **in order to** run enough cases to detect the difference I care about before paying for the runs.

```gherkin
Scenario: Several conditions on the same cases
  Given the number of conditions, α, the target power, the smallest difference that matters, the planned adjustment, and whether power is for the omnibus test or for each pairwise comparison after adjustment
  And for numeric outcomes an assumed standard deviation and correlation between conditions, or for pass/fail outcomes assumed discordance rates
  When I plan
  Then I see the number of cases needed, and every assumption behind it

Scenario: An interaction
  Given the smallest difference-in-differences that matters, α, the target power and an assumed variance
  When I plan
  Then I see the number of cases needed
  And the ratio to the cases a main effect of the same size would need (about four in a balanced 2 × 2 design)

Scenario: Check the plan by simulation
  Given any plan
  When I request a check
  Then a seeded simulation reports the achieved power at the planned size
```

## US-55 — Calibrate a multiclass judge against human references (P1)

**As a builder using a model as a judge that assigns one of several categories, I need** the judge's agreement with human reference labels per category, **in order to** know which categories the judge can be trusted on and correct the category shares it reports.

```gherkin
Scenario: Per-category judge accuracy
  Given judge labels and human reference labels for the same items, with declared categories
  When I calibrate the judge
  Then I see the confusion matrix, per-category recall and precision with intervals, and Cohen's κ with an interval

Scenario: Corrected category shares
  Given the judge's labels on a new, unlabelled set
  When I request corrected shares
  Then I see the shares corrected with the estimated misclassification matrix, with intervals that include the calibration uncertainty
  And the report states the assumption that the judge's error rates per true category carry over to the new set (label shift only)

Scenario: Refuse an impossible correction
  Given a misclassification matrix that is near-singular, or corrected shares outside 0 to 1
  When I request corrected shares
  Then the correction is refused with the reason, as the binary correction refuses when Youden's J is at most 0 (DR-0016)
```

## US-56 — Weigh quality, cost and latency in one decision (P1)

**As a builder deciding whether to switch models, I need** one report that applies a declared margin to each of quality, cost and latency on the same cases, **in order to** decide on all three together without an opaque composite score.

```gherkin
Scenario: A decision on several metrics
  Given baseline and candidate results for the same cases and a declared margin and direction for each metric
  When I request the joint decision
  Then I see each metric's paired difference, interval and verdict
  And the overall verdict passes only when every required metric passes (intersection-union test, so no further adjustment is needed)

Scenario: No hidden weighting
  Given any joint decision
  When I read it
  Then no single weighted score replaces the per-metric verdicts
```

## US-57 — Test a pass/fail interaction with a model for binary outcomes (P2)

**As a builder testing whether a skill's benefit on pass rate holds on a new model, I need** the interaction tested on the logit scale with case as a random effect, **in order to** avoid treating pass/fail as a continuous 0/1 outcome.

```gherkin
Scenario: Logistic mixed model with an interaction
  Given pass/fail outcomes for two crossed factors on the same cases
  When I test the interaction
  Then I see the interaction as a conditional (case-specific) odds ratio with an interval, and a likelihood-ratio test
  And the estimation method (adaptive Gauss-Hermite quadrature, with the number of points)
  And the estimates agree with R's lme4::glmer within a stated tolerance on a published dataset

Scenario: Fitting problems are reported
  Given a model that does not converge, is singular, or has complete or quasi-complete separation (for example a cell where every case passes)
  When I read the result
  Then the report says which problem occurred and does not show estimates as if they were reliable
```

## US-58 — Measure how far a generated plan is from the best feasible plan (P2)

**As a builder of a planning system such as the meal planner, I need** each generated plan compared with the best feasible plan for the same request, **in order to** measure how much quality is lost, not only whether constraints were met.

```gherkin
Scenario: Optimality gap per request
  Given a request, its hard constraints, a declared objective and direction, and a local solver that finds the best feasible plan
  When I evaluate a generated plan
  Then I see whether every hard constraint holds
  And for a feasible plan its objective value, the solver's best value and the relative gap: (best − plan) / |best| when maximizing, (plan − best) / |best| when minimizing, or the absolute gap when the best value is 0

Scenario: Compare versions
  Given two versions' plans for the same requests
  When I compare them
  Then the paired change in feasibility is tested with an exact McNemar test
  And the paired difference in gap is reported with an interval on requests where both plans are feasible, with the number of requests left out

Scenario: A solver that cannot prove optimality
  Given a solver that stops at a time limit
  When I read the result
  Then the gap is reported against the solver's best bound and labelled as an upper bound
```

## US-59 — Compare a classifier's error rates across subgroups (P1)

**As a builder checking whether a guardrail or router errs more for some groups, I need** each subgroup's error rates for the same declared classifier compared with intervals, **in order to** detect unequal misses or false alarms that an overall rate hides (equalized odds), not only unequal outcome rates.

```gherkin
Scenario: Error rates by subgroup for a binary classifier
  Given reference labels, predictions, a declared subgroup for each case and a declared reference subgroup
  When I compare subgroups
  Then I see each subgroup's true-positive and false-positive rates with exact intervals
  And each subgroup's difference from the reference subgroup in each rate with a Newcombe interval
  And p-values Holm-adjusted across subgroups and both rates

Scenario: Multiclass classifiers
  Given a declared multiclass task
  When I compare subgroups
  Then I see per-class recall by subgroup, with the classes too sparse in a subgroup to estimate named

Scenario: No equal-treatment claim from a null result
  Given no detected difference
  When I read the result
  Then the report does not claim equal treatment and shows how large each difference could still be (the far end of its interval)
  And it says that equalized odds and equal outcome rates cannot both hold when base rates differ, unless the classifier ignores the label

## Stories added 2026-12-19 for benchmark construction

The stories below let a builder create a specialized benchmark: a fixed, versioned set of items with keys and scoring rules, built to measure a declared construct and to compare models on it. They reuse the platform's labelling and rater agreement, paired comparisons, planning and validity record, and add the steps those tools do not cover. Classical item statistics, IRT, DIF and invariance need many subjects, which a handful of models does not provide; the stories use them only when enough subjects exist. Their own story map is [story-map-benchmark-construction.md](story-map-benchmark-construction.md).

Terms, as in [terminology](../terminology.md): an **item** is a case with its key and scoring rule; a **subject** is one model configuration (model, version, prompt, decoding settings) whose responses are scored, as DR-0022 allows (US-69 and US-70 use outputs as subjects instead); a **subject family** groups subjects that are not independent, such as configurations of one model or models from one developer; an **item family** groups an item with its intended variants, near-duplicates and perturbed copies; a **form** is a chosen set of items. Item, key and response text never appear in reports; items are named by ID and family.

Three rules apply to every story here:
- **Subjects are clustered.** Where a story resamples or counts subjects (US-61), it does so by subject family, reports the number of families, and needs at least the number the story states.
- **Intervals declare their target.** A score's interval either treats the items as a sample from the construct's item population (the default; the item bootstrap, with each item's runs averaged first, which already includes run-to-run variation) or treats this fixed benchmark as the target (only the within-item variance from sampling responses). The report names which.
- **Models are not IRT subjects here.** A builder usually has a handful of models, too few to calibrate items on, and DR-0025 does not target models as subjects. These stories therefore use classical statistics and paired comparisons for benchmark questions. IRT is used where the subjects are scored outputs (US-69, US-70). Only US-63 needs models as IRT subjects, and it is deferred.

## US-60 — Declare a benchmark blueprint and check item coverage (P1)

**As a builder creating a specialized benchmark, I need** to declare what the benchmark must cover and how precise it must be, and check the items against that declaration, **in order to** build a benchmark that measures the intended construct and can separate the models I care about.

```gherkin
Scenario: Declare a blueprint
  Given a blueprint file naming the construct, its intended use, one or more coverage dimensions with author-declared levels (for example skill × difficulty band × source, where difficulty band is the author's a-priori label, not an empirical difficulty), and a target count with an absolute tolerance in items for every cell of the full crossed grid
  When I validate the blueprint
  Then unknown dimensions, levels or cells, cells of the grid without a target, and negative counts or tolerances are refused with the line that caused them

Scenario: Check items against the blueprint
  Given an item file with each item's ID, item family, content hash, creation date and a level of every coverage dimension
  When I check coverage
  Then I see, for each cell, the target, the actual count and whether it is inside the tolerance
  And items with a missing or undeclared level are listed by ID and the check fails

Scenario: Size each subscore for one model's precision
  Given a declared 95% interval half-width h for each subscore the benchmark will report, and an anticipated accuracy p (default 0.5, the least favorable)
  When I check coverage
  Then I see, for each subscore, the items needed by the normal approximation, n = 1.96² p(1 − p) / h², rounded up (385 items for h = 0.05 at p = 0.5), and the subscores that fall short

Scenario: Size the benchmark for comparing models
  Given the smallest paired accuracy difference worth detecting, an assumed discordance rate, α and power
  When I check coverage
  Then I see the items needed for a paired comparison of two models (Connor's method, US-26), and whether the benchmark and each subscore reach it

Scenario: Find duplicates and near-duplicates
  Given the declared normalization (case folding, whitespace, Unicode NFKC) and a near-duplicate rule (Jaccard similarity of word 5-gram sets, default threshold 0.8)
  When I check coverage
  Then exact duplicates and near-duplicate pairs are listed by ID and similarity
  And the check fails until each pair is removed or placed in one item family, which US-65 keeps within one split

Scenario: Coverage is a design check, not an inference
  Given any coverage report
  When I read it
  Then it reports counts against targets and makes no claim that the items measure the construct; that evidence belongs in the validity record (US-23)
```

## US-61 — Audit answer keys and estimate the key-error rate (P1)

**As a builder whose keys were written or labelled by people or models, I need** items whose keys are likely wrong flagged for blind adjudication, and the benchmark's key-error rate estimated, **in order to** fix key errors before they distort every score, and to state how many errors probably remain.

```gherkin
Scenario: Flag items where strong subjects agree on another answer
  Given an extracted-answers file from US-66 (each subject's normalized answer per item, without response text), subjects from at least m distinct subject families, and a declared rule such as "at least j of the m highest-ranked subjects, one per family, give the same non-key answer"
  When I check keys
  Then subjects are ranked by their rest score, which leaves the item being checked out
  And each flagged item is listed by ID with the modal alternative answer's count among the m subjects, as a description, without an interval, because subjects trained on similar data are not independent
  And no key is changed

Scenario: Flag items that discriminate negatively, when there are enough subjects
  Given item scores from at least 30 complete subjects (DR-0022), for example many models or configurations imported as results
  When I check keys
  Then items with a negative corrected item-total correlation are listed as a second, separately labelled signal, with the correlation's approximate standard error and a note that items on which larger models do worse can be negative without a key error

Scenario: Estimate the key-error rate from a random audit
  Given a seeded random sample of unflagged items, of a declared size, adjudicated in the same way as the flagged items
  When I summarize the key audit
  Then I see the error rate among flagged items and among audited unflagged items, each with a Clopper-Pearson interval (for example, 0 errors in 59 audited items gives a one-sided 95% upper bound below 5%)
  And the benchmark's estimated key-error rate, combining the two strata weighted by their sizes, with an interval

Scenario: Blind adjudication
  Given flagged and audit items
  When I export them for adjudication
  Then they open in the labelling tool, extended to record a decision (keep, re-key with the new key, accept several valid keys, or remove), the adjudicator, a reason, and whether the adjudicator was shown the subjects' answers, which are hidden until a first decision is recorded

Scenario: Too few subjects
  Given fewer subjects or subject families than the declared rule needs
  When I check keys
  Then the agreement check is refused with the number needed, and only the audit sample runs
```

## US-62 — Select items that separate the target models (P1)

**As a builder whose benchmark must separate the models I care about, I need** items screened and a form selected for how well it tells those models apart, within the blueprint, **in order to** make a benchmark that is short, not saturated, and still covers the construct.

```gherkin
Scenario: Input with runs
  Given per-run item scores in the declared-design results table (DR-0034), with the item as the case, the model as a factor and a run column
  When I screen or select items
  Then every model must have at least 2 runs on every item, and items or models short of runs are listed and left out

Scenario: Screen out items that carry no information
  Given those scores
  When I screen items
  Then items passed in every run by every model and items failed in every run by every model are listed separately
  And items with a pass rate over all models and runs of 0.05 or less, or 0.95 or more, are listed as near-floor or near-ceiling, as in DR-0022

Scenario: Measure how much each item varies between models
  Given M target models with r_m ≥ 2 runs each on an item and per-model pass rates p̂_m
  When I request item separation
  Then the item's separation is the unweighted sample variance of the p̂_m (divisor M − 1) minus (1/M) Σ p̂_m(1 − p̂_m) / (r_m − 1), an unbiased estimate of the variance of the models' true pass rates when runs are independent and exchangeable
  And each item's test of equal pass rates across models (Fisher-Freeman-Halton on the M × 2 table of passes and fails over runs), with p-values Holm-adjusted across items
  And the report says that with deterministic decoding the runs do not vary and the correction and the split-run guard below protect against nothing

Scenario: Select a form for how well it separates the models
  Given a target form length, the blueprint (US-60) and at most one item per item family
  When I select items
  Then items are first screened by separation, then added greedily within each blueprint cell to maximize, on the selection runs, the smallest standardized paired difference in form accuracy between any two target models, until every cell meets its target within its tolerance
  And the report says that per-item separation alone would not do, because items that favour different models cancel in the form score

Scenario: Infeasible blueprint
  Given a form length and blueprint targets that no selection can meet
  When I select items
  Then the selection is refused with the cells that cannot be filled

Scenario: Guard against selecting on noise
  Given at least 4 runs per model and item
  When I select items
  Then the runs are split at random, with a seed, into a selection half and a check half of at least 2 runs each, and selection uses the selection half only
  And on the check half I see, for the selected form, the number of target-model pairs whose paired accuracy difference is detected (a paired permutation test over items on per-item mean differences, Holm-adjusted across pairs)
  And the same count for 200 seeded blueprint-stratified random forms of the same length, with the selected form's percentile among them
  And with fewer than 4 runs the selection runs on all runs and every selection statistic is labelled optimistic

Scenario: Say what selection does to the benchmark
  Given any selected form
  When I read the report
  Then it says that choosing items on which the current models differ tilts the benchmark toward those models' differences, that the form may separate future models less well, and that its scores estimate accuracy on the selected items, not on the construct's whole item population

Scenario: Report saturation
  Given any selected form
  When I read the report
  Then I see, from the check half when the runs were split, the highest-scoring model's score with its interval, its distance from the attainable ceiling (1 minus the estimated key-error rate from US-61, or 1 when no audit was run, which the report says), and the share of items every model passes in every run
```

## US-63 — Estimate full-benchmark scores from a small subset (P3, deferred)

**Deferred (2026-12-19):** this story needs IRT calibration with models as subjects across many model families, which DR-0025 does not target and lists as a reason to revisit it and beyond what most builders have. It is kept for a builder maintaining a benchmark across many models, for example from imported public results. Building it first requires amending DR-0025.

**As a builder who cannot afford to run every item for every new model, I need** a small anchor subset and an estimate of each new model's full-benchmark score from it, with an interval that includes every source of uncertainty, **in order to** cut evaluation cost while knowing how much precision is lost.

```gherkin
Scenario: Calibrate and choose an anchor subset
  Given full responses from calibration subjects that meet the 2PL threshold, a reported dimensionality check, and a target subset size s
  When I build the subset
  Then items are chosen within blueprint strata to maximize 2PL test information over the calibration subjects' ability range, and the item parameters, the subset and the seed are recorded with the benchmark version (US-65)

Scenario: Estimate a new model's full score
  Given a new subject's responses on the anchor subset only
  When I estimate its full-benchmark score
  Then its ability is estimated by Warm's weighted likelihood with the item parameters fixed, which shrinks extreme subjects less than a posterior mode
  And the full score is estimated as (Σ observed anchor scores + Σ over unseen items of P_i(θ̂)) / N
  And its interval combines three named components: the ability estimate's standard error, the Bernoulli variance of the unseen items, Σ P_i(1 − P_i) / N², and item-parameter uncertainty from a seeded parametric bootstrap of the calibration

Scenario: Validate against the honest baseline
  Given calibration subjects
  When I validate the estimator
  Then each subject family in turn is left out of calibration and scored from the subset, and, when subjects have release dates, calibration on older subjects is tested on newer ones
  And I see the mean absolute error and the empirical coverage of the intervals with a Wilson interval, for the IRT estimate and for the plain accuracy of a seeded blueprint-stratified random subset of the same size
  And the estimator is accepted only when the upper end of the coverage interval reaches the nominal level

Scenario: A new model outside the calibration population
  Given a new subject whose ability estimate lies outside the calibration subjects' range, or whose person-fit statistic l_z* (Snijders 2001) is below −1.645
  When I estimate its score
  Then the estimate is flagged as an extrapolation and the report recommends running the full benchmark
  And the report says that on a short subset the absence of a flag is weak evidence of fit
```

## US-64 — Check a benchmark for contamination and memorization (P1)

**As a builder publishing or reusing a benchmark, I need** checks for signs that a model has seen the items, each compared with subjects that could not have seen them, **in order to** know whether a score measures the construct or memory of the items.

```gherkin
Scenario: Reference subjects
  Given subjects declared as reference subjects, whose training cutoff precedes the benchmark's first release
  When I run any comparison below
  Then the subject's effect is reported as a difference-in-differences against the reference subjects, so that a split or a perturbation that is simply harder for every model is not read as contamination
  And without reference subjects the raw difference is reported with that limitation stated

Scenario: Embed and probe a canary
  Given a benchmark version
  When I freeze it (US-65)
  Then a unique canary string is embedded in every exported file
  And a canary probe, run through the model gateway (US-20), reports whether a model completes the canary from its prefix, with the number of prompts used

Scenario: Compare the public split with the private holdout
  Given a public split and a private holdout assigned at random within blueprint cells by item family (US-65), and subjects scored on both
  When I compare them
  Then for each subject I see the public-minus-holdout accuracy difference, its difference-in-differences against the reference subjects, and a one-sided 95% interval from a stratified item bootstrap
  And a subject is flagged when the lower end of that interval is above 0, with p-values Holm-adjusted across subjects
  And the report names which subjects were evaluated through hosted APIs, which may have logged the holdout, so it stays private only under local models

Scenario: Perturbed copies
  Given perturbed copies of items that keep the answer logic (paraphrased wording, renamed entities, changed numbers with recomputed keys), each in its original's item family, with keys checked through US-61
  When I compare original and perturbed items
  Then for each subject and perturbation type I see the original-minus-perturbed accuracy difference, its difference-in-differences against the reference subjects with an interval, and p-values Holm-adjusted across perturbation types

Scenario: Items created after a model's training cutoff
  Given item creation dates (US-60) and each subject's declared training cutoff
  When I compare items created before and after the cutoff
  Then I see the accuracy difference with a stratified item-bootstrap interval and its difference-in-differences against the reference subjects

Scenario: Overlap with a local corpus
  Given a local text corpus supplied by the builder, and the declared tokenization (Unicode NFKC, lower case, words split on whitespace and punctuation)
  When I check overlap
  Then each item's share of word 13-grams found in the corpus is reported by ID, and items with any match are flagged
  And items shorter than 13 words are listed as not checkable, not as clean
  And no item text leaves the machine

Scenario: No clean bill of health
  Given checks that find nothing
  When I read the report
  Then it does not claim the benchmark is uncontaminated, and it lists which checks were run and what each cannot detect
```

## US-65 — Freeze, version and split a benchmark, and compare versions (P1)

**As a builder maintaining a benchmark over time, I need** immutable versions with recorded splits, and a sound way to compare results across versions, **in order to** keep results reproducible and comparable as items are fixed, added or retired.

```gherkin
Scenario: Freeze a version
  Given items, keys, scoring rules (US-66) and a blueprint
  When I freeze a version
  Then a public manifest records each public item's ID, item family, blueprint cell, split and a SHA-256 hash of its content, plus the scoring rules, the seed and the version label, and has a hash of its own that every scored run records
  And keys are recorded only as HMAC-SHA-256 values under a secret key kept outside the repository and every export, one key for the whole benchmark so that unchanged keys can be compared across versions, because an unsalted hash of a short key ("B", "42") is reversed by lookup
  And the private holdout's rows are written only to a private manifest that is never exported

Scenario: Refuse results against a changed benchmark
  Given a run whose recorded manifest hash differs from the version it claims
  When I analyse it
  Then it is refused with the items whose hashes differ

Scenario: Stratified splits
  Given declared split proportions (for example dev, test and private holdout) and a seed
  When I freeze a version
  Then whole item families are assigned at random within each blueprint cell, so variants and perturbed copies never cross splits, and the report shows the target and actual proportions per split and cell

Scenario: A changelog between versions
  Given two frozen versions
  When I compare their manifests
  Then each item is classed as shared (same ID, content hash, key value and scoring rule), added, removed, re-keyed (with the adjudication reason from US-61) or changed in content

Scenario: Compare versions by re-running the same models
  Given the same models scored on two versions, with stored responses re-scored under one set of scoring rules
  When I compare the versions
  Then for each model I see its score on each version and the difference, with an interval from one bootstrap over the union of items, stratified by changelog class and blueprint cell
  And the difference broken down by changelog class, so a reader sees how much comes from added, removed and re-keyed items

Scenario: Check that unchanged items behave the same
  Given a declared equivalence margin
  When I compare a model's results on the shared items between its two runs
  Then I see the paired difference with an equivalence test (US-44), using exact McNemar for one run per item and a paired permutation test over items for several, Holm-adjusted across models
  And a difference that is not detected is not reported as stability unless the equivalence test shows it

Scenario: Scores from different versions are not put on one scale
  Given scores from two versions
  When I compare a model on one version with a model on the other
  Then the comparison is restricted to the shared items, and refused when they are fewer than the paired sample size declared in the blueprint (US-60, Connor's method) needs, and the report says which
```

## US-66 — Score responses with declared rules, including pass@k (P1)

**As a builder turning model responses into benchmark scores, I need** each item scored by a declared rule, with parse failures counted rather than hidden, and sampling-based scores estimated without bias, **in order to** produce scores that are reproducible and comparable across models and sampling budgets.

```gherkin
Scenario: Exact match after declared normalization
  Given items with exact-match keys and a declared normalization (case folding, whitespace, punctuation, Unicode NFKC, number formats)
  When I score responses
  Then each response is scored 1 or 0, and the report shows how many verdicts each normalization rule changed

Scenario: Numeric answers with tolerance
  Given numeric keys, a declared extraction rule (default: the last number in the response, parsing fractions, percentages and scientific notation) and declared absolute and relative tolerances
  When I score responses
  Then a response is correct when |x − key| ≤ max(absolute tolerance, relative tolerance × |key|), and the rule and tolerances are shown in the report

Scenario: Multiple choice with a declared extraction rule
  Given multiple-choice items and a declared rule for extracting the chosen option
  When I score responses
  Then the extracted option is compared with the key

Scenario: Parse failures are counted, not hidden
  Given any rule and a response from which no answer can be extracted
  When I score it
  Then it scores 0 and is counted as unparseable, and each subject's unparseable share is reported beside its score

Scenario: Judge- and rubric-scored items
  Given items whose rule names a calibrated judge (US-25) or a rubric (US-29), with the judge's or rubric's version
  When I score responses
  Then the judge's or rubric's verdict is used and the report names it
  And items needing code execution take pass/fail results computed elsewhere, because executing code is out of scope

Scenario: Unbiased pass@k and pass^k
  Given n ≥ k sampled responses per item, c of them correct
  When I request pass@k
  Then each item's pass@k is estimated as 1 − C(n − c, k) / C(n, k) (Chen et al. 2021), computed in the stable product form 1 − Π from i = n − c + 1 to n of (1 − k / i), not by the plug-in 1 − (1 − c/n)^k, which underestimates it
  And pass^k, the chance that all k samples are correct, is estimated as C(c, k) / C(n, k)
  And the benchmark-level value is the item mean with an interval for the declared target, reported with n and k
  And k > n is refused

Scenario: Majority vote
  Given n ≥ k sampled responses per item
  When I request maj@k
  Then each item's maj@k is the mean, over all k-response subsets, of whether the most common parsed answer is correct, computed exactly when there are at most 10,000 subsets and otherwise by a seeded Monte Carlo estimate with its standard error
  And unparseable responses do not vote, a tie or a subset with no parsed answer counts as incorrect, and the report says that maj@k and pass@k answer different questions

Scenario: Output for the measurement tools
  Given any scored run
  When I export it
  Then item scores are written in the DR-0022 format with one row per subject and item (the mean over runs or samples, as declared), per-run scores are also written to the declared-design results table (DR-0034) with the item as the case and a run column, for US-62, the manifest hash (US-65) goes in a sidecar metadata file, and the extracted answers go in a separate file for US-61
  And a decision record fixes these formats

Scenario: Scores reproduce
  Given a frozen version and stored responses
  When I score them again
  Then the score file is byte-identical, which the report confirms by hash
```

## US-67 — Publish a leaderboard with rank uncertainty (P1)

**As a builder reporting how models compare on a benchmark, I need** a leaderboard that shows the uncertainty in scores and ranks and the set of models that could be best, **in order to** avoid declaring a winner or an ordering the benchmark cannot support.

```gherkin
Scenario: Scores
  Given item scores for several subjects on the same items of one benchmark version, with each item's runs averaged per subject
  When I build the leaderboard
  Then each subject's score is shown with an interval for the declared target (US-66), and each subject's configuration, run count and scoring rule are shown
  And the blueprint's subscores are shown as columns with their intervals, and contamination flags from US-64 beside each subject

Scenario: Rank intervals
  Given a leaderboard
  When I read the ranks
  Then each subject's rank is shown with a 95% marginal confidence interval built by inverting paired comparisons with every other subject (Mogstad, Romano, Shaikh and Wilhelm 2024), labelled as holding for that subject alone, not jointly for all

Scenario: The set of models that could be best
  Given a leaderboard
  When I read it
  Then I see a 95% confidence set for the best subject by Hsu's multiple comparisons with the best: a subject is excluded only when its one-sided paired interval against the best of the other subjects, at α/(K − 1), lies wholly below 0
  And when that set has more than one subject, the leaderboard names no single best model

Scenario: Resolution of the benchmark
  Given a leaderboard
  When I read it
  Then it states the number of items and the smallest paired difference detectable between the two top-scoring subjects with 80% power at two-sided α = 0.05, given their observed discordance (US-26)

Scenario: Refuse mixed leaderboards
  Given results from different benchmark versions, splits or scoring rules
  When I build a leaderboard
  Then it is refused with the differing manifest hashes; comparisons across versions are reported by US-65, not on a leaderboard
```

## US-68 — Document a benchmark with a benchmark card (P1)

**As a builder sharing a benchmark with others, I need** a benchmark card generated from the benchmark's records, with the parts only I can write required, **in order to** let others judge what the benchmark measures, how it was built and where it should not be used.

```gherkin
Scenario: Generate the card from the records
  Given a frozen version (US-65) and whatever records exist for it
  When I generate the card
  Then it states the construct and intended use from the blueprint, the version, manifest hash and changelog, item counts per split and blueprint cell, the range of item creation dates, the labelling process with rater agreement (Cohen's κ for two raters, Krippendorff's α for more or with missing ratings, each with an interval), the key audit's adjudicated changes and estimated key-error rate, the per-model score standard errors and the leaderboard's resolution as the benchmark's precision, Cronbach's α and DIF or invariance results only when they were run with enough subjects (DR-0022, DR-0024, DR-0026), saturation, and the contamination checks run with their results

Scenario: Records that do not exist
  Given an analysis that was never run for this version
  When I generate the card
  Then its section says "not run" rather than failing or being left out

Scenario: Required author fields
  Given card fields that cannot be derived from records: item sources and their licences, how items were collected and annotated (including annotator recruitment and pay), personal or sensitive data in items and how it was handled, out-of-scope uses, known limitations, the maintenance and deprecation plan, and a contact for issues
  When I generate the card
  Then each missing field is listed, and the card is marked incomplete until all are filled

Scenario: Link the validity evidence
  Given a validity evidence record for the benchmark (US-23)
  When I generate the card
  Then the card links it and summarizes which claims have evidence and which do not

Scenario: Keep content out of the card
  Given any card
  When it is written
  Then it contains no item, key or response text, and it is written as Markdown for people and as JSON with a published schema for tools
```

## Stories added 2026-12-19 for measuring an eval suite's checks

In these stories the **subjects are scored outputs** (one run of the system on one case) and the **items are the checks applied to each output**: rubric criteria, workflow stage checks and constraints. A few hundred outputs is a normal evaluation run, so one agent or prompt provides enough subjects; no model is a subject. This is the design DR-0025 targets.

## US-69 — Diagnose an eval suite's checks with IRT (P1)

**As a builder evaluating one agent workflow or prompt with many pass/fail checks, I need** to know which checks limit the system, which checks carry no information, where on the quality scale the suite can no longer see differences, and what a prompt change did to each check beyond its overall effect, **in order to** improve both the system and the eval suite.

```gherkin
Scenario: Input
  Given pass/fail check scores per output in the DR-0022 format, and an output map giving each output's case, run and system version
  And for every check a declared rule for outputs where it does not apply (for example a later-stage check after an earlier stage failed): scored as a fail, or the check assigned to a separate stage scale
  When I diagnose the suite
  Then blank scores without a declared rule are refused, because a check that applies only after an earlier stage succeeds is not missing at random

Scenario: Check difficulty and discrimination
  Given outputs from one system version
  When I diagnose the suite
  Then checks that every output passes or every output fails are left out of the fit and listed, since DR-0025 cannot fit them
  And for the rest I see each check's pass rate, 2PL difficulty and discrimination with intervals, ordered by pass rate, so the checks the system fails most are first
  And checks with a negative discrimination are listed as suspect, with a note that this often means a broken check
  And checks with a discrimination interval that includes 0, or a pass rate of 0.05 or less or 0.95 or more, are listed as carrying little information for ranking outputs, with a note that a required gate may still belong in the suite
  And below 200 outputs (100 for a Rasch model) the report carries DR-0025's warning; below 10 the fit is refused, as DR-0025

Scenario: Local dependence between checks
  Given a fitted model
  When I read the diagnosis
  Then Yen's Q3 is reported for every pair of checks, and pairs above the average Q3 by more than 0.2 are listed, because one stage's failure forcing another's inflates discrimination and information

Scenario: Where the suite is precise and where it is blind
  Given a fitted model
  When I read the diagnosis
  Then the test information is computed on a grid of θ from −4 to 4 in steps of 0.05, and the θ range where the standard error 1/√I is at most a declared value (default 0.5, about 0.75 local reliability on this sample's scale) is shown
  And I see the share of outputs that pass every check and the share that fail every check, which the suite cannot rank at all
  And the share of outputs whose posterior standard error exceeds the threshold, split into those above and below the precise range, with a recommendation to add harder checks when the share above exceeds a declared value (default 10%)

Scenario: Quality per output, with its precision
  Given a fitted model
  When I export output scores
  Then each output's θ estimate (posterior mode, as DR-0025) and standard error are written by output ID, for the case drill-down (US-38) to read, without output text

Scenario: Check dimensionality
  Given a fitted model
  When I diagnose the suite
  Then a parallel analysis is reported: eigenvalues of the inter-check tetrachoric correlation matrix (smoothed to the nearest positive definite matrix when needed, with a 0.5 continuity correction for empty cells) compared with the 95th percentile of eigenvalues from 200 seeded column permutations, which keep each check's pass rate
  And it agrees with R's psych::fa.parallel with cor = "tet" on a stored fixture within a stated tolerance
  And when more than one dimension is retained, the report does not present one θ as the system's quality, and suggests fitting the checks of each workflow stage as a separate scale while noting that the dimensions found need not match the stages

Scenario: What a prompt change did to each check
  Given outputs from two versions of the system on the same cases, at least 200 per version
  When I compare the versions
  Then the primary result for each check is the paired change in pass rate with an exact McNemar test, Holm-adjusted across checks, which uses the shared cases and includes checks that one version always passes
  And the overall change is the focal version's mean and standard deviation of θ in reference-version units, with standard errors, from the multi-group 2PL model of DR-0026, with the number of anchor checks left after purification, withheld under DR-0026's conditions (fewer than 2 anchors, or no convergence)
  And checks whose parameters changed beyond that overall change come from DR-0026's purified item tests, Holm-adjusted, each read as "better or worse on this check than the overall change predicts"
  And the report says that this split into an overall change and per-check changes is defined relative to the anchor checks, and that the multi-group model treats the versions' outputs as independent although they share cases

Scenario: Repeated runs on the same case
  Given more than one output per case for one version
  When I diagnose the suite
  Then the report warns that outputs of one case are not independent and that standard errors are understated, and offers fitting one seeded run per case
```

## US-70 — Adjust for judge severity with a many-facet Rasch model (P2)

**As a builder whose outputs are scored by several LLM judges or human raters, I need** each judge's severity estimated and each output's score adjusted for which judges scored it, **in order to** compare outputs fairly when judges differ in harshness and not every judge scores every output.

```gherkin
Scenario: Estimate judge severity
  Given pass/fail ratings of outputs on checks by two or more judges, in a design whose judge–output graph is connected (every judge reachable from every other through chains of shared outputs)
  When I fit a many-facet Rasch model (outputs × checks × judges) by marginal maximum likelihood
  Then I see each judge's severity with a standard error, identified by constraining severities to sum to zero, and each check's difficulty
  And infit and outfit mean squares for each judge, with values below 0.5 flagged as too predictable (halo or central tendency) and above 1.5 as erratic (Wright and Linacre's productive range), and a note that mean squares lose sensitivity with very many ratings
  And the estimates agree with R's TAM (tam.mml.mfr) on a named published dataset within a stated tolerance that allows for TAM's marginal-likelihood fit statistics

Scenario: Adjusted output scores
  Given a fitted model
  When I export output scores
  Then each output's measure, adjusted for the severity of the judges that scored it, is written with its standard error by output ID
  And the report says the model treats judges' ratings of one output and check as independent, so standard errors shrink as judges are added even when the judges agree only because they are alike (for example LLM judges from one model family), and that a hierarchical rater model would not make that assumption

Scenario: Judges that apply a check differently
  Given a request for judge × check interactions and enough ratings in each judge-check cell
  When I fit the model
  Then I see interaction terms, constrained to sum to zero, with standard errors and p-values Holm-adjusted over all of them, flagging a judge that is harsher on one check than its overall severity predicts

Scenario: Disconnected designs
  Given judges whose outputs are not connected by any chain of shared outputs
  When I fit the model
  Then it is refused with the disconnected subsets named, because comparing their severities would rest on assuming the subsets' outputs are of the same quality

Scenario: Severity is relative
  Given any fit
  When I read the report
  Then it says that severity is relative to the other judges, so judges that are all lenient look unbiased, and points to judge calibration against human references (US-25) and to the generalizability study for the share of score variance due to judges
```

Ordered-scale ratings need a rating-scale or partial-credit model, which DR-0025 does not provide; they are ticketed for after this story.


## US-71 — Keep a sealed holdout and count attempts when an agent tunes an asset (P0)

**As a builder who lets an AI agent tune a prompt, skill or workflow against my eval suite, I need** the agent to tune on development cases only, a verdict that comes from cases it never tuned on, and a record of how many variants it tried, **in order to** trust an improvement that would otherwise be the luckiest of many tries on the same cases.

```gherkin
Scenario: Split the cases once
  Given a run file listing the suite's cases, a holdout fraction, a seed, the number of holdout verdicts I will allow, a confidence and an optional margin
  When I split the cases
  Then a manifest records which cases are for development and which are held out, the settings, and a SHA-256 seal of both, so the confidence and margin cannot be loosened later
  And splitting again onto an existing manifest is refused, and agents are not offered the split

Scenario: An attempt on the development cases
  Given a manifest and a baseline and candidate run
  When I record an attempt
  Then the runs are compared on the development cases only, the attempt is added to the manifest's log, and the report says it is attempt k
  And the report says the best of several attempts on the same cases overstates the improvement, so an attempt is not a verdict
  And results for held-out cases in the runs are ignored, with a warning that running on them shows the holdout to whoever ran it

Scenario: A verdict on the holdout
  Given a manifest whose seal is intact and fewer verdicts than allowed
  When I ask for a verdict
  Then the runs are compared on the held-out cases only, at a Bonferroni-adjusted confidence of 1 − α/m for m allowed verdicts, so the chance of any false improvement across all of them stays at most α, provided each candidate was chosen without looking at earlier holdout verdicts
  And the report gives the verdict number, the adjusted confidence and how many development attempts preceded it, and never which held-out cases passed
  And a run that lacks a held-out case, or has an error on one, is refused, because a result on part of the holdout is not a holdout result

Scenario: Limits
  Given a manifest whose split no longer matches its seal, or that has used all its verdicts
  When I ask for a verdict
  Then it is refused, saying what changed or that a new holdout is needed
  And the documentation says sealing is for honest use: the seal catches an accidental edit but anyone can recompute it, anyone with access to the files can read the held-out cases or edit the log, and only keeping the holdout out of the agent's reach makes it truly sealed
```

## US-72 — Give one holdout verdict on several candidates at once (P1)

**As a builder whose agent has narrowed its tuning to a few promising variants, I need** one holdout verdict that tests all of them against the baseline and says which beat it, **in order to** spend one verdict on the shortlist without the most fortunate of several candidates passing by chance.

```gherkin
Scenario: Several candidates in one verdict
  Given a manifest with a verdict left, a baseline and k candidate runs that each cover every held-out case
  When I ask for a verdict on all k candidates
  Then each candidate is compared with the baseline on the held-out cases, and the k comparisons share the verdict's error rate α/m by Holm's step-down procedure, so the chance that any candidate is falsely shown better stays at most α/m for this verdict (nominal), provided the candidates were chosen without seeing held-out results
  And the whole verdict counts as one of the m allowed

Scenario: Several candidates with a non-inferiority margin
  Given the split fixed a margin
  When I ask for a verdict on k candidates
  Then each candidate is tested for non-inferiority first and for improvement only after it passes, and Holm's procedure runs across candidates as a graphical procedure (Bretz et al. 2009), so neither claim needs a separate share of α
  And with one candidate the result is exactly the single-candidate verdict

Scenario: What the verdict says
  Given a verdict on several candidates
  When I read it
  Then it gives each candidate's verdict and the confidence it was finally tested at, never which held-out cases passed
  And it says that passing candidates were not compared with each other, so it does not show which one is best
  And the gate passes when at least one candidate is improved or non-inferior

Scenario: Repeated runs
  Given runs that repeat each case
  When I ask for a verdict on several candidates
  Then it is refused for now, because the bootstrap interval is too narrow at the levels Holm's procedure reaches
```

## US-73 — Block a pull request on regressions and critical failures, and warn on the rest (P0)

**As someone who runs evals in CI, I need** the gate to block a change that makes results worse or fails a critical case, and to warn me when the evidence can't settle it, **in order to** keep the gate switched on without it stopping harmless changes.

```gherkin
Scenario: The default gate
  Given a committed gate config with a margin and no other policy
  When the comparison is regressed
  Then the gate blocks
  And when it is inconclusive the gate passes with a warning that says how large a decline can't be ruled out, and never calls the change safe
  And when it is non-inferior or improved the gate passes

Scenario: Critical cases
  Given a config that lists critical tags
  When any case carrying one of them, in either run, fails or errors in any run of the candidate
  Then the gate blocks whatever the overall comparison says, even if the case also failed in the baseline
  And a listed tag that no case carries is refused, so a typo can't switch the check off

Scenario: Strict mode
  Given a config with block_on = "not_shown_safe"
  When the comparison is inconclusive
  Then the gate blocks

Scenario: Results that must not pass as merely inconclusive
  Given a candidate with new errors
  When counting those errors as failures makes the comparison regressed
  Then the gate blocks
  And when counting them makes it inconclusive, the gate treats it as inconclusive and names the errors
  And a repeat that the baseline has and the candidate lacks, unless the config declares fewer, counts like a new error, and blocks on a critical case
  And when repeated runs can't support a verdict at all, the gate blocks if the observed decline is at least the margin

Scenario: What CI shows
  Given any gate result
  When I read the job summary, the pull-request comment or the JSON summary
  Then it says passed, warning or blocked, with the reasons, and lists no case IDs
  And in GitHub Actions a warning also adds an annotation to the run, since the check stays green
```

## US-74 — Run the gate in a real pipeline as the suite grows (P0)

**As someone who runs evals in CI, I need** the gate to keep working when tests fail, cases are added and baselines move, **in order to** rely on it without repairing the pipeline by hand.

```gherkin
Scenario: Failing tests reach the gate
  Given a suite command that runs Promptfoo and some tests fail
  When the workflow runs
  Then the gate step still runs and decides
  And a suite that crashes stops the job

Scenario: The suite changes
  Given a candidate run with cases the baseline doesn't have
  When the gate runs
  Then it compares the shared cases and reports the added ones, with a warning if any of them failed
  And a removed or edited case is refused unless the config allows it, and then the gate can only pass with a warning, or in strict mode blocks
  And a removed or edited critical case blocks
  And a run that stopped early is refused

Scenario: Cached responses
  Given a candidate export with responses served from a cache
  When the gate would otherwise pass
  Then it passes with a warning that says how many

Scenario: Accept a baseline
  Given a candidate run
  When I run evalid baseline accept
  Then the baseline holds outcomes and no prompts or outputs, with a record of when, which commit and which models
  And accepting a candidate that the gate blocks, or that removes or edits cases, needs a reason, which is recorded and shown in later reports
  And the gate refuses a baseline that no longer matches its record

Scenario: Install without access to the Evalid repository
  Given a wheel committed to my repository
  When the recipe workflow runs
  Then it installs Evalid offline and gates the change
```

## US-75 — Limit latency, cost and score in the gate (P1)

**As someone who runs evals in CI, I need** the gate to stop a change that is much slower, costlier or lower-scoring, **in order to** not ship one just because its pass rate held.

```gherkin
Scenario: A limit is exceeded
  Given a gate config with a limit on latency, cost or score
  When the interval for the change is entirely beyond the limit
  Then the gate blocks and shows the change, its interval and the limit

Scenario: The runs don't settle it
  Given the interval includes the limit, or some compared cases weren't measured
  When the gate would otherwise pass
  Then it passes with a warning, or in strict mode blocks

Scenario: The limit can't be checked
  Given a run that records no usable value of the metric
  When the gate runs
  Then it refuses and says which run and which limit
```

## US-76 — Raise an alert when a scheduled suite drifts (P1)

**As someone who runs the same suite every night, I need** the job to fail when the results have shifted for the worse, **in order to** hear about a silent model change without reading a report each morning.

```gherkin
Scenario: Record a run
  Given a run of the suite
  When I run evalid drift with --add-run
  Then one row is added to the series, with no prompts, outputs or case IDs
  And a run that is cached, stopped early, missing too many results, older than the last row, or of a changed suite, prompt or model is refused
  And adding the same run again changes nothing

Scenario: Alert on the latest run
  Given a series with runs after the baseline, and --alert-on with the side that is worse
  When the latest run is beyond a limit of either chart on that side
  Then the command exits 1 and names the run, the chart and the first signal
  And an earlier signal, a signal on the other side, or a trend alone doesn't fail it

Scenario: Still collecting the baseline
  Given a series without a run after the baseline
  When I add a run or ask for alerts
  Then the command says how many runs it has and exits 0

Scenario: The baseline never varied
  Given a baseline whose runs all have the same value
  When I ask for alerts
  Then a latest run with that value is quiet
  And one that differs on the worse side alerts, unless it is a pass rate that moved by a case or two
```

## US-77 — Gate a project the way it is set up (P1)

**As someone with an existing suite, I need** the gate to use my named checks, my model names and my saved repeats, **in order to** protect the project without rebuilding its evals.

```gherkin
Scenario: A check that must never fail
  Given critical_checks in the gate config
  When the candidate fails one of them on any case, even a case that passed
  Then the gate blocks and says which check and how many cases
  And a check that gave no result, or was removed from a case, blocks too
  And a check that no case runs is refused

Scenario: The project's own code picks the model
  Given responses that record the model that answered
  When the candidate ran on another model than the baseline
  Then the gate warns and names both
  And drift refuses to add the run to the series

Scenario: Repeats saved as separate files
  Given one file per repeat
  When I name them with a * in the file name
  Then they are read as repeats of one suite
  And files from another model, prompt or version of a case, or the same run twice, are refused
```

## US-78 — Know what a study costs before running it (P1)

**As someone paying per model call, or waiting on a local model, I need** a plan to show its calls and cost, **in order to** choose a suite I can afford and know what it can still detect.

```gherkin
Scenario: The cost of a plan
  Given a plan, my repeats, judge calls per output and price per call
  When I run evalid plan
  Then it shows the model calls, the judge calls and the total cost
  And a paired plan counts both versions, or one with a saved baseline

Scenario: A budget smaller than the plan
  Given a budget in money or in calls that doesn't cover the plan
  When I run evalid plan
  Then it says how many cases the budget covers
  And what that many cases can detect, bound or estimate

Scenario: A cost that would be understated
  Given judge calls and a price, but no price for the judge
  When I run evalid plan
  Then it refuses and says which price is missing
```

## US-79 — Trust a quick comparison as much as the gate (P1)

**As a builder or agent checking a change with `compare`, I need** it to catch what the gate would catch in the same two runs, and to say when two versions are about the same, **in order to** not report a change as safe when it isn't.

```gherkin
Scenario: The candidate crashes on cases the baseline passed
  Given new errors that amount to a regression when counted as failures
  When I run evalid compare with a margin and --gate
  Then it exits 1
  And the report, the JSON and the badge show the new errors beside the verdict

Scenario: A case was edited between the runs
  Given a case whose inputs or checks changed under the same ID
  When I run evalid compare
  Then it refuses and says how many cases were edited, without showing their content

Scenario: The two versions are about the same
  Given an interval that lies inside the margin on both sides
  When I read the result
  Then the verdict is equivalent
  And a decline shown inside the margin is still mentioned

Scenario: A guardrail case is deleted
  Given a case that ran a critical check in the baseline
  When the candidate's suite no longer has it, even with case changes allowed
  Then the gate blocks
```
