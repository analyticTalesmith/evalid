# DR 0032: Classification tasks are declared, not inferred

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** US-06 (binary and multiclass classifiers); supersedes the command name and the inferred class set of the original `compare-classification` slice. Terms are defined in [the terminology](../terminology.md).

## Context

`compare-classification` compared two runs on the same cases. It inferred the class set from the reference labels it saw and never recorded the task type or the positive class. That had three consequences:
- **A router could be mis-scored.** A prediction of a valid class that happened to have no reference case in the sample was counted as unrecognised output.
- **Binary and multiclass looked alike.** Measures that only make sense with a declared positive class (sensitivity, PPV) were printed per class with no task stated.
- **There was no single-run report.** Every analysis needed two runs.

The maintainer asked (2026-12-15) for precise, conventional names: binary classification ("A or not A", "A or B") is one task; a router that always sends a case to one of four classes is another. The request was for the precision of R, scikit-learn and SPSS.

## Decision

### Command

```
eval-platform classification report  --run RUN.json
        --task binary --classes fraud,legitimate --positive fraud
        [--confidence 0.95] [--output reports/classification.md]

eval-platform classification compare --baseline A.json --candidate B.json
        --task multiclass --classes billing,technical,sales,legal
        [--confidence 0.95] [--bootstrap-iterations 10000] [--seed 0] [--output ...]
```

- `--task binary` needs exactly two classes and `--positive`. `--task multiclass` needs three or more classes and refuses `--positive`: two classes declared as multiclass are refused with a pointer to `--task binary`.
- The classes are declared, never inferred. A reference label outside them is refused, naming the label. A declared class with no reference cases is kept, with zero prevalence.
- `compare-classification` is removed. Calling it exits 2 and names the new command. No consumer depends on it.

### Outcomes per case

- **Run error** (no output): excluded from every measure and counted.
- **Invalid prediction** (output that is not a declared class): an incorrect prediction, shown as its own column of the confusion matrix and counted. It is never dropped, because dropping it would reward a classifier for malformed output. The invalid values themselves are not printed: model output never reaches a report.
- **What enters the domain** (amends DR-0002): the reader keeps a prediction only if it is label-shaped, one line of at most 128 characters, so a declared class that has no reference case is still recognised. Any other output (free-form text, which may echo the prompt) becomes no prediction before a domain record is created, and counts as invalid.

### Measures (single run)

| Measure | Method | Reference |
|---|---|---|
| Confusion matrix | Reference classes as rows, predicted classes and invalid predictions as columns | scikit-learn orientation |
| Accuracy | Clopper-Pearson exact interval | caret `confusionMatrix` |
| No-information rate and P[accuracy > NIR] | Largest prevalence; one-sided exact binomial test | caret |
| Cohen's κ | Large-sample standard error (Fleiss, Cohen and Everitt 1969), normal interval; invalid predictions as a category of their own | caret "Kappa"; the `agreement` command's κ |
| MCC | Gorodkin's R_K from the confusion matrix, invalid predictions as a category; point estimate | scikit-learn `matthews_corrcoef` |
| Per class (one-vs-rest) | Sensitivity, specificity, PPV, NPV with Clopper-Pearson intervals; prevalence, detection prevalence, F1, balanced accuracy, d′ and c | caret "Statistics by Class" |
| Macro and weighted averages | Of sensitivity, PPV and F1 over the declared classes; an undefined per-class value (no reference cases, or never predicted) counts as 0 and is listed | scikit-learn `average="macro"`/`"weighted"`, `zero_division=0` |

For a binary task the positive class's measures are the headline. The negative class's row is added when there are invalid predictions: one-vs-rest counts an invalid output on a negative case as a true negative for the positive class, so specificity alone would hide it, while the negative class's own sensitivity shows it. For multiclass every class is reported, with the averages.

### Measures (two runs, same cases)

- Each run's single-run measures over the cases where both runs produced output.
- **Accuracy difference:** exact McNemar test on correct/incorrect pairs and the Newcombe paired interval, as `compare` uses for pass rates.
- **Per class:** paired-bootstrap intervals for the differences in sensitivity and false-positive rate (unchanged), and the candidate's exact miss bound.

### Checks

- **Two-class:** caret's printed `confusionMatrix` example (measuring-performance page, section 17.2): accuracy 0.846 (0.8221, 0.8678), NIR 0.804, P 0.0003424, κ 0.6081, sensitivity 0.9337, specificity 0.8246, PPV 0.5648, NPV 0.9808, prevalence 0.1960, detection prevalence 0.3240, balanced accuracy 0.8792, F1 0.7038.
- **Multiclass:** scikit-learn's printed `classification_report` example (precision, recall, F1 by class; accuracy 0.60; macro 0.50, 0.56, 0.49; weighted 0.70, 0.60, 0.61).
- **Oracles:** scikit-learn's printed examples above and in `matthews_corrcoef`'s documentation (scikit-learn itself is not a dependency); an independent NumPy implementation of R_K from its covariance definition; statsmodels (`cohens_kappa`, `proportion_confint(method="beta")`); SciPy (`binomtest`).

## Alternatives rejected

- **One command per task** (`binary-classification`, `multiclass-classification`): the type is in the name, but it doubles the commands, and the reject-option and open-set variants would still need flags.
- **Keep `compare-classification` and add `--task`:** the least change, but the name stays imprecise and there is still no single-run report.
- **Infer the task from the number of labels seen:** this is the behaviour that mis-scored routers. A sample can miss a class.
- **Drop invalid predictions:** rewards malformed output.
- **Average only the defined per-class values:** inflates macro PPV for a classifier that never predicts a class. scikit-learn's zero convention is stricter and reproducible.

## Limits and tickets

- **Next slice:** the reject option (coverage and selective accuracy) and open-set classification (known-versus-unknown detection plus accuracy on known-class cases), declared with `--reject-label` and `--unknown-label`.
- MCC and the averaged measures have no interval yet (a case bootstrap is ticketed).
- No paired test for κ or MCC between runs; no test of overall marginal homogeneity (Stuart-Maxwell).
- Multilabel, ordinal (weighted κ) and hierarchical tasks are named in the terminology but not supported.
