# DR 0033: Reject option and open-set classification

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** US-06; extends [DR-0032](DR-0032-classification-task-taxonomy.md). Terms are defined in [the terminology](../terminology.md).

## Context

Routers rarely meet only the classes they route to. Two different things happen, and DR-0032's ticket keeps them apart:
- **Reject option** (Chow 1970): the classifier may abstain, for example by handing off to a human or answering "unsure". Abstaining is a property of the *prediction*. The case still has a true class; the classifier declined to name it.
- **Open-set classification** (Scheirer et al. 2013): a case's true answer may be *none* of the declared classes, such as an out-of-scope request. This is a property of the *reference*, and the right prediction is the unknown label.

A router can have both. Folding either into the classes, or into invalid predictions, hides the trade-off that matters: answering less often to be right more often, and catching out-of-scope requests without turning away in-scope ones.

## Decision

Two optional declarations, for either task:

```
--reject-label NAME    a prediction meaning "the classifier abstained"; never a reference
--unknown-label NAME   a reference and a prediction meaning "none of the declared classes"
```

- Each must differ from the classes and from each other. A reference equal to the reject label is refused: a case's truth cannot be "abstain". The task's class count (two for binary, three or more for multiclass) counts the declared classes only.
- Predictions are valid when they are a class, the unknown label or the reject label; anything else stays an invalid prediction (DR-0032).

### Reject option measures

| Measure | Definition | Interval |
|---|---|---|
| Coverage | Cases not rejected / all cases | Clopper-Pearson |
| Selective accuracy | Correct / cases not rejected | Clopper-Pearson |
| Rejections by reference class | Count of the reject column in each reference row | |

A rejection is never correct, so accuracy over all cases is unchanged in meaning: it is coverage × selective accuracy. The report shows all three, so a classifier cannot look better by abstaining more, or worse by abstaining honestly.

### Open-set measures

- **Unknown detection:** a binary task, unknown versus known. Positive: the reference is the unknown label; detected: the prediction is the unknown label. Reported: sensitivity (out-of-scope cases caught), specificity (in-scope cases not turned away), and PPV, each with exact intervals.
- **Known-class accuracy:** correct / cases whose reference is a declared class, with an exact interval. A prediction of the unknown or reject label, or an invalid one, counts as incorrect. This is not closed-set accuracy in the open-set literature's sense, where the unknown option is unavailable; it is accuracy on in-scope cases with every option open.

The unknown label gets its own row and column in the confusion matrix. Overall accuracy counts a correct unknown prediction as correct.

### Effect on the existing measures

- **Kappa and MCC:** the unknown label is a category. Rejections form a category of their own, as invalid predictions do.
- **Per-class rows and the macro and weighted averages:** cover the declared classes. The unknown label is reported through unknown detection instead, so it does not enter the averages.
- **No-information rate:** the largest reference share, including unknown.
- **Comparison:** each run's reject and open-set measures are shown side by side. No paired test of coverage is made yet (ticketed in the architecture journal's classification follow-ups).
- **Binary tasks:** the negative class's row is shown, in both runs of a comparison, whenever a negative-class case is predicted invalid, rejected or unknown. One-vs-rest counts such a prediction on a negative case as a true negative for the positive class, so the positive class's specificity would hide it.

## Alternatives rejected

- **One label for both** (a "none" that is both a hand-off and an out-of-scope answer): it conflates "I don't know which" with "it is none of them". A consumer that uses one label for both declares it as `--unknown-label`; that is then read as a claim about the reference, and the report says so.
- **Treat rejections as invalid predictions:** a designed hand-off would look like malformed output.
- **Drop rejected cases from accuracy:** that is selective accuracy, and reporting it alone rewards abstention. Coverage must sit beside it.
- **Risk-coverage curves:** they need a confidence score per prediction; labels have none. With scores, `threshold` (US-07, US-39) covers the trade-off.

## Limits

- One reject label and one unknown label.
- No paired test of coverage or selective accuracy between runs.
- Rejections are counted by reference class, but whether the classifier rejected the cases it would have got wrong cannot be known from labels alone.
