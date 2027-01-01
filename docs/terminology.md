# Terminology

One primary term per idea. Classification and comparison commands, their reports, decision records from DR-0032 on and the `advise` catalogue use the primary terms; synonyms are listed so readers from other fields can map them. Some earlier reports (`judge`, from DR-0015) still use signal-detection words such as hit rate and false-alarm rate; renaming them is ticketed. Names in R, scikit-learn and SPSS are given where they differ.

Decision records: [DR-0032](decisions/DR-0032-classification-task-taxonomy.md) (classification), [DR-0034](decisions/DR-0034-declared-design-results-table.md) (designed comparisons). Study-design vocabulary: [evaluation facets](research/evaluation-facets.md).

## Study design

| Term | Definition | Synonyms |
|---|---|---|
| **Unit of analysis** | What one observation is about and what is sampled: a case, conversation, user | Experimental unit, sampling unit |
| **Case** | One input to the system under evaluation, with its reference answer when there is one | Example, test case, row |
| **Item** | A case together with its key and scoring rule: the unit that item analysis, IRT and benchmark construction describe | Question, test item |
| **Item family** | An item with its intended variants, near-duplicates and perturbed copies, kept together in one split | Item cluster |
| **Subject** | What an item score describes: a scored output in rubric use, or a model configuration (model, version, prompt, decoding settings) when cases are the items (DR-0022); IRT here uses outputs as subjects (DR-0025) | Respondent, examinee, person |
| **Subject family** | Subjects that are not independent, such as configurations of one model or models from one developer; resampled as a whole | Cluster of subjects |
| **Form** | A chosen set of items administered together | Test form, subset |
| **Factor** | A declared source of variation in a designed comparison: model, asset, prompt. Commands take it as `--factor` (R `aov`/`ez`: `within =`; SPSS: within-subjects factor) | Independent variable |
| **Facet** | A source of variation in a measurement design, including ones not compared: rater, run, time, item. Used in generalizability theory; a factor is a facet that is deliberately varied | |
| **Level** | One value of a factor | Arm, treatment |
| **Condition (cell)** | One combination of levels, one per factor; with a single factor, a level | Treatment combination |
| **Within-case (paired) design** | Every level is applied to the same cases. Its analyses are called repeated-measures analyses (Cochran's Q, repeated-measures ANOVA), and the command keeps that standard name | Repeated measures, matched, crossed with cases |
| **Between-case (independent) design** | Each level has its own cases | Independent groups |
| **Fixed / random facet** | Fixed: the levels studied are the ones of interest. Random: the levels are a sample from a population generalised to | |
| **Crossed / nested** | Crossed: every level of one facet meets every level of another. Nested: each level of one occurs within one level of another | |
| **Baseline / candidate** | In a two-level comparison, the reference level and the level being judged against it | Control / treatment |
| **Reference label** | The correct class for a case, from the evaluation data | Ground truth, gold label, actual, observed (caret: `reference`; scikit-learn: `y_true`) |
| **Margin** | A difference declared before the study as too small to matter | Non-inferiority margin, equivalence bound, smallest effect of interest |

## Classification tasks

| Term | Definition | Examples |
|---|---|---|
| **Classification task** | Each case is assigned one or more labels from a declared set of classes | |
| **Class** | One permitted label in the declared set | Category, label value |
| **Binary classification** | Exactly two mutually exclusive classes, one declared the **positive class**. "A or not A" (detection) and "A or B" are the same task; only which class is positive differs | Guardrail block/allow, judge pass/fail, fraud/legitimate |
| **Positive class** | The class whose detection the measures describe: sensitivity is the share of positive cases predicted positive | Event (R yardstick: `event_level`; caret: `positive`; scikit-learn: `pos_label`) |
| **Multiclass classification** | Three or more mutually exclusive classes, declared up front; each case has exactly one reference class (closed set) | A router that always sends a request to one of four agents |
| **Reject option** | The classifier may abstain by predicting a declared reject label instead of a class (Chow 1970) | Router fallback, "unsure", hand-off to a human |
| **Open-set classification** | A case's reference may be none of the declared classes, recorded as a declared unknown label | Out-of-scope or off-topic requests |
| **Invalid prediction** | Output that is not a declared class, the declared reject label or the declared unknown label: malformed, empty or an undeclared label. Counted as an incorrect prediction, never dropped | Parse failure, out-of-vocabulary output |
| **Error (run error)** | The system failed to produce an output (timeout, exception). Excluded from the measures and counted separately | |
| **Multilabel classification** | A case may carry several classes at once. Not supported yet | Tagging |
| **Ordinal classification** | The classes are ordered, so some errors are worse than others. Not supported yet; weighted κ would apply | Severity 1 to 5 |

## Classification measures

For a class treated as positive and every other class as negative (one-vs-rest): TP true positives, FN false negatives, FP false positives, TN true negatives, n cases.

| Term | Definition | Synonyms | R / scikit-learn / SPSS |
|---|---|---|---|
| **Confusion matrix** | Counts of cases by reference class (rows) and predicted class (columns) | Error matrix, contingency table | caret `confusionMatrix` (prediction rows); scikit-learn `confusion_matrix` (reference rows); SPSS Crosstabs |
| **Sensitivity** | TP / (TP + FN): share of the class's cases predicted as the class | Recall, true positive rate, hit rate | yardstick `sens`, `recall`; scikit-learn `recall_score` |
| **Specificity** | TN / (TN + FP): share of other cases not predicted as the class | True negative rate | yardstick `spec` |
| **False-positive rate** | FP / (FP + TN) = 1 − specificity | False-alarm rate, fall-out | |
| **Positive predictive value (PPV)** | TP / (TP + FP): share of predictions of the class that are right | Precision | caret "Pos Pred Value"; yardstick `ppv`, `precision` |
| **Negative predictive value (NPV)** | TN / (TN + FN) | | caret "Neg Pred Value" |
| **Prevalence** | (TP + FN) / n: share of cases whose reference is the class | Base rate, support (as a count) | |
| **Detection prevalence** | (TP + FP) / n: share of cases predicted as the class | | caret "Detection Prevalence" |
| **F1 score** | Harmonic mean of PPV and sensitivity: 2TP / (2TP + FP + FN) | F-measure, Dice coefficient | |
| **Balanced accuracy** | (sensitivity + specificity) / 2 for a class | | caret "Balanced Accuracy" |
| **d′ and criterion c** | Signal-detection discriminability z(sensitivity) − z(false-positive rate) and response bias −(z(sensitivity) + z(false-positive rate)) / 2, with 0.5 added to each one-vs-rest cell | d-prime, bias | |
| **Accuracy** | Share of cases predicted correctly, over all classes | Overall agreement, 1 − error rate | |
| **No-information rate (NIR)** | Accuracy of always predicting the most prevalent class: the largest prevalence | Majority-class baseline | caret "No Information Rate" |
| **Cohen's κ** | (accuracy − chance agreement) / (1 − chance agreement), with chance from the row and column shares | Kappa | caret "Kappa"; scikit-learn `cohen_kappa_score`; SPSS Crosstabs κ |
| **Matthews correlation coefficient (MCC)** | Correlation between reference and predicted classes; the multiclass form is Gorodkin's R_K. 1 perfect, 0 chance, −1 total disagreement (binary) | Phi coefficient (binary case) | yardstick `mcc`; scikit-learn `matthews_corrcoef` |
| **Macro average** | Unweighted mean of a per-class measure over the declared classes | | scikit-learn `average="macro"`; yardstick `estimator = "macro"` |
| **Weighted average** | Mean of a per-class measure weighted by each class's reference count | Support-weighted | scikit-learn `average="weighted"`; yardstick `"macro_weighted"` |
| **Micro average** | The measure computed from summed TP, FP, FN over classes. For single-label multiclass with no invalid predictions, micro sensitivity, PPV and F1 all equal accuracy | | |
| **Coverage** | Share of cases where the classifier did not abstain (reject option) | | |
| **Selective accuracy** | Accuracy over the cases the classifier did not abstain on | Accuracy at coverage | |
| **Unknown detection** | In open-set classification: sensitivity, specificity and PPV of predicting the unknown label, with cases whose reference is unknown as positives | Out-of-scope detection, novelty detection |
| **Known-class accuracy** | Accuracy on cases whose reference is a declared class; a prediction of the unknown or reject label counts as incorrect. Not closed-set accuracy, where the unknown option is unavailable | In-scope accuracy |

## Comparison measures

| Term | Definition | Synonyms |
|---|---|---|
| **Paired difference** | Candidate minus baseline on the same cases | |
| **Exact McNemar test** | Tests whether two paired pass/fail (or correct/incorrect) outcomes differ, from the discordant pairs | |
| **Confidence interval** | A range from a procedure that covers the true value in the stated share of repeated samples | CI |
| **One-sided bound** | A limit on one side only: "the effect is at least L" or "at most U", each wrong at most α of the time. For an effect size with a floor of 0 tested one-tailed (Cramér's V, η²), the reports give a two-sided interval at 1 − 2α (90% for α = 0.05), whose two ends are the one-sided bounds at 1 − α; the lower end is above 0 exactly when the test detects a difference (Steiger 2004). The R package effectsize reports the lower one alone by default (`alternative = "greater"`) | Lower or upper confidence bound; one-sided confidence interval |
| **Verdict** | The decision read from an interval against a declared margin: improved, equivalent, non-inferior, inconclusive, regressed | |
| **Equivalent** | The whole interval lies within the margin on both sides, so a change that large is ruled out in either direction (two one-sided tests, each at 2.5% with a 95% interval). Not proof that the two are identical | About the same; within margin; TOST |
| **Plain-language reading** | The report's reading of one comparison for a non-statistician ([DR-0037](decisions/DR-0037-plain-language-reading.md)): evidence of improvement or degradation (a detected difference whose interval lies on one side of no change, given a declared direction); about the same (equivalent); not worse by more than the margin; inconclusive; borderline (test and interval disagree); not tested (no case-to-case variation); or, for an interaction, the effect differs. Without a declared direction: higher or lower. For an omnibus test across groups (`categorical`, `anova`): evidence that the groups differ, or inconclusive. For one classifier run: a description, not a verdict | Interpretation |
| **Detected / not detected** | Whether a test, after any multiplicity adjustment, rejects no difference at the stated level. "Not detected" never means "no difference" | Significant / not significant |
