# Predictive, classification, ranking, and personalization metrics

## Which metrics answer which questions, and what inputs do they require?

### Takeaway
A predictive evaluation needs the reference outcomes plus model outputs in a form matched to the question: hard labels for threshold-specific error counts, continuous scores for ranking curves, probabilities for probability quality, and per-query/user ordered candidates with graded or binary relevance for top-k ranking. Store label definition, positive class, score type, threshold, evaluation split, prevalence, and averaging method alongside results so each number remains interpretable.

### Cited Findings
- A binary confusion matrix gives counts of true positives, false positives, false negatives, and true negatives; precision is TP/(TP+FP), recall/sensitivity is TP/(TP+FN), and specificity is TN/(TN+FP). These require ground-truth labels and class predictions at a specified threshold. [scikit-learn confusion matrix](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.confusion_matrix.html); [precision](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.precision_score.html); [recall](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.recall_score.html); [FDA diagnostic test guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/statistical-guidance-reporting-results-studies-evaluating-diagnostic-tests-guidance-industry-and-fda)
- Accuracy answers the fraction classified correctly overall, but weights classes according to their observed frequency; balanced accuracy averages class-wise recall and gives each class equal weight. Neither encodes a user's error costs. [scikit-learn model evaluation](https://scikit-learn.org/stable/modules/model_evaluation.html)
- ROC curves plot true-positive rate against false-positive rate over score thresholds; ROC-AUC summarizes discrimination/ranking across thresholds and needs binary truth labels and non-thresholded scores (probabilities or decision values). It is invariant to strictly monotonic score transformations, so it does not measure probability calibration. [scikit-learn ROC curve](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.roc_curve.html); [ROC-AUC](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.roc_auc_score.html); [scikit-learn calibration guide](https://scikit-learn.org/stable/modules/calibration.html)
- Precision-recall curves show precision versus recall as thresholds vary; average precision (AP) is the recall-increment-weighted mean of precision values, requiring true labels and scores. Scikit-learn AP is non-interpolated and differs from trapezoidal PR area, which can be optimistic. [scikit-learn AP](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html)
- For probabilistic prediction, a reliability diagram groups predicted probabilities and plots average predicted probability against observed positive frequency. Brier score (mean squared probability error) and log loss are proper scoring rules requiring probabilities and outcomes; they reflect probability quality but also discrimination/resolution and outcome uncertainty, so neither alone isolates calibration. [scikit-learn calibration guide](https://scikit-learn.org/stable/modules/calibration.html); [Brier score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.brier_score_loss.html); [log loss](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.log_loss.html)
- For recommendation or search, evaluate each query/user's ordered list against relevance judgments. Precision@K measures relevant items in the first K divided by K; Recall@K measures the retrieved relevant items divided by all judged relevant items; MRR rewards the reciprocal position of the first relevant result; MAP aggregates precision at relevant positions; NDCG discounts lower-ranked gains and can use graded relevance. These require user/query grouping, ranked item IDs, relevance labels (binary or graded as appropriate), and an explicit cutoff K. [NDCG definition and ranking metrics review](https://openreview.net/pdf?id=jrUUk5Fskm#page=19); [scikit-learn ranking metrics](https://scikit-learn.org/stable/modules/model_evaluation.html#multilabel-ranking-metrics)

### Inferences
- The evaluation data contract should distinguish hard prediction, decision score, probability, and ranked-list outputs; coercing one into another can silently change the question.
- Multi-class and multi-label reports need per-class results plus clearly named micro, macro, or support-weighted averaging; a single average can obscure a class of interest. [scikit-learn classification report and averaging](https://scikit-learn.org/stable/modules/model_evaluation.html#classification-report)

### Gaps
- Standard offline ranking metrics assume the supplied relevance judgments are meaningful and sufficiently cover candidate items; sources reviewed here do not prescribe a universal protocol for missing-not-at-random recommendation feedback.

## Which metrics help with rare positives or asymmetric error costs?

### Takeaway
For rare positives, show class counts and prevalence, confusion-matrix rates, and a PR curve/AP alongside ROC-AUC; PR views make the positive retrieval burden visible, while ROC remains useful for class-conditional discrimination. Asymmetric costs require an explicit cost/utility matrix or a stakeholder-selected constraint, not an automatic metric default.

### Cited Findings
- With imbalanced data, PR plots can expose early retrieval differences and the precision/recall tradeoff more directly; precision depends on class prevalence, so PR results may shift when prevalence shifts. Davis and Goadrich show ROC dominance corresponds to PR dominance but warn that PR curves should not be linearly interpolated. [Davis & Goadrich, ICML 2006](https://mark.goadrich.com/articles/davisgoadrichcamera2.pdf); [Saito & Rehmsmeier, PLOS ONE 2015](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0118432)
- There is debate about treating ROC-AUC as inherently invalid for imbalanced data: a 2024 methodological paper argues ROC retains valid class-conditional information and that PR has prevalence-specific interpretation. Present the question and operating context, not a blanket rule that ROC is always wrong or that PR is always sufficient. [The receiver operating characteristic curve accurately assesses imbalanced datasets (2024)](https://pmc.ncbi.nlm.nih.gov/articles/PMC11240176/)
- A classifier that has a low false-positive rate can still produce many false alerts when the negative population is much larger; report FPR together with counts/precision and prevalence. [FDA diagnostic test guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/statistical-guidance-reporting-results-studies-evaluating-diagnostic-tests-guidance-industry-and-fda); [Saito & Rehmsmeier](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0118432)
- F-beta weights recall more than precision when beta > 1, or precision more when beta < 1, but selecting beta is itself a value choice rather than a discovered universal cost ratio. [scikit-learn F-score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.fbeta_score.html)
- Threshold-tuning documentation warns threshold choice should use a meaningful metric, fit on validation/cross-validation data separate from model training, and can overfit if optimized on the same data. Threshold tuning changes class decisions while leaving the underlying score-based ROC/PR curves unchanged. [scikit-learn threshold tuning](https://scikit-learn.org/stable/modules/classification_threshold.html)

### Inferences
- Good rare-event presentation: positive/negative support, prevalence, confusion matrix at each named threshold, PR curve/AP, ROC curve/AUC, and one or more threshold points with explicit constraint labels (for example, “recall at observed precision”); avoid labeling one setting “best” absent a declared cost or constraint.
- Error-cost profiles should be labels or user-supplied matrices, not embedded defaults. If a user supplies costs, report expected cost under the stated prevalence and costs separately from descriptive performance metrics.

### Gaps
- No universal rule converts a prevalence shift or a particular AP into deployment utility; that depends on the target population, sampling design, and consequences of false positives and false negatives.

## How should threshold choice, calibration, and uncertainty be represented without silently choosing business costs?

### Takeaway
Keep scores, probabilities, and thresholded actions distinct. Show threshold sweeps and confusion counts/rates, allow an explicit user-selected objective or cost matrix, and report calibration plus sampling uncertainty with the evaluation design; a metric optimum is conditional on the chosen objective and validation sample.

### Cited Findings
- Scikit-learn distinguishes probability/decision score estimation from the threshold used to derive class labels; threshold may be tuned to maximize a supplied metric or cost objective, and reusing training data to tune it risks overfitting. [scikit-learn threshold guide](https://scikit-learn.org/stable/modules/classification_threshold.html)
- A reliability diagram compares mean predicted probability with observed positive frequency per bin; binning choices and finite samples affect the estimate, so show bin support and avoid reading sparse bins as precise evidence. [scikit-learn calibration guide](https://scikit-learn.org/stable/modules/calibration.html)
- Brier and log loss are proper probability scoring rules, but Brier combines reliability, resolution, and uncertainty; a lower Brier score need not mean better calibration alone. [scikit-learn calibration guide](https://scikit-learn.org/stable/modules/calibration.html)
- NIST AI RMF calls for performance assessment with associated measures of uncertainty, comparison to benchmarks, and formal reporting/documentation; it does not mandate a single confidence interval technique for all metrics. [NIST AI RMF Measure](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/)

### Inferences
- For independent, identically sampled cases, bootstrap intervals can communicate finite-sample variability for scalar metrics and curves; for clustered users, repeated entities, or time-dependent data, resampling must preserve those units/structure. Treat interval method and resampling unit as provenance. This follows from the need to quantify uncertainty but requires task-specific statistical assumptions.
- Keep descriptive estimates (e.g., recall at threshold 0.4) separate from decision utility (e.g., expected cost with user-entered costs) and fairness claims. A global aggregate alone cannot establish comparable subgroup performance; subgroup estimates need group labels, supports, uncertainty, and a defined fairness criterion.

### Gaps
- The reviewed general standards do not settle a preferred confidence interval method across all metrics, dependence structures, or deployment sampling plans. That should be selected and documented per evaluation design.

## Which ranking and personalization measures fit top-of-list questions, and what are their limits?

### Takeaway
Use top-K ranking metrics when the user cares about what appears early, and group results by query/user before aggregation. These are offline relevance measures, not direct measures of satisfaction, long-term utility, or causal impact of personalization.

### Cited Findings
- NDCG discounts relevance lower in the list and supports graded relevance; MAP averages precision at relevant ranks; ranking evaluations commonly report NDCG@K, MAP@K, Precision@K, Recall@K, and hit rate. [TMLR recommendation metrics appendix](https://openreview.net/pdf?id=jrUUk5Fskm#page=19); [information retrieval metrics overview](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-of-ranked-retrieval-results-1.html)
- Recommendation metrics depend on how test items/candidates are sampled; work on sampled recommendation evaluation specifically studies metric behavior under sampling, so candidate-set and negative-sampling protocol must be recorded for comparability. [Krichene & Rendle, Evaluation Metrics for Item Recommendation under Sampling](https://arxiv.org/abs/1912.02263)
- Offline ranking quality can be oversimplified when temporal order is ignored; leakage and static splits can misrepresent changing user preferences. [A Fresh Look at Recommender Systems from an Evaluation Standpoint](https://arxiv.org/abs/2210.04149)

### Inferences
- Record candidate universe, K, relevance-judgment scheme, per-user aggregation policy, split/time boundary, and treatment of users with no relevant test items. Report distribution or subgroup summaries in addition to a grand mean when user experience varies.
- Personalization quality claims require a defined target construct and, where relevant, online or causal study; offline ranking scores alone establish only agreement with recorded judgments on the evaluated candidate sets.

### Gaps
- This strand does not establish a universal offline metric for novelty, diversity, serendipity, satisfaction, or causal lift. Those require explicit product goals and measurements beyond supervised ranking accuracy.

## What metric misuse should the product guard against?

### Takeaway
Make every metric visibly conditional on label semantics, positive-class choice, threshold, score type, averaging, prevalence, and test-sample design. Prevent a single leaderboard score from being mistaken for calibrated confidence, cost effectiveness, fairness, or generalization.

### Cited Findings
- ROC-AUC evaluates ranking over thresholds, not calibrated probabilities or a particular operating threshold; monotonic score transformations can leave AUC unchanged. [scikit-learn calibration guide](https://scikit-learn.org/stable/modules/calibration.html)
- Trapezoidal interpolation for PR area can be optimistic relative to non-interpolated AP; libraries can give metrics with similar names but different definitions. [scikit-learn AP](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html)
- Default thresholds and scorer parameters (including positive label) can be wrong for an application; threshold tuning on reused training data overfits. [scikit-learn threshold guide](https://scikit-learn.org/stable/modules/classification_threshold.html)
- Aggregate weighted averages can follow class prevalence and obscure per-class results; macro averaging weights labels equally while micro averaging aggregates contributions. [scikit-learn averaging guidance](https://scikit-learn.org/stable/modules/model_evaluation.html#multiclass-and-multilabel-classification)
- NIST calls for documented, context-specific measurement, uncertainty, benchmarks, and limitations rather than treating a single metric as a complete account of system risk. [NIST AI RMF Measure](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/)

### Inferences
- UI safeguards: require explicit positive label and score semantics; display threshold and prevalence; expose per-class metrics/support; preserve metric definitions and averaging; distinguish score-based from decision-based reports; annotate intervals and split protocol; never turn a named metric into a business “pass” without user-defined acceptance criteria.
- Fairness is a separate evaluation question. Predictive performance metrics disaggregated by group are descriptive evidence; they do not alone establish that a system is fair or legally compliant.

### Gaps
- This research does not evaluate employment selection or make recommendations about employment decisions. It does not determine a legal fairness standard; those require jurisdiction- and use-specific analysis.
