# DR 0015: Judge calibration against human references

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** US-25 (rung 3); feeds the Rogan-Gladen corrected pass rate and a consumer's judge

## Decision

`eval-platform judge` compares a binary automated judge with a human reference, using the ratings CSV of DR-0014.

### Inputs

- `--holdout FILE` (required): the held-out ratings. Every reported accuracy figure and interval comes from this file only.
- `--calibration FILE` (optional): ratings used to build or tune the judge (rubric anchors, prompt examples, threshold choice). It must be the same dimension as the holdout and share no case ID with it in any dimension, comparing IDs without letter case (rubric anchors and prompt examples are case content, whatever dimension they were labelled on); overlap is refused. It gets the same rater, label and scale checks as the holdout. Its figures are shown as counts and point rates only, labelled optimistic. Without it, the report says that separation could not be checked.
- `--judge RATER` and `--reference RATER`: rater IDs in the files. The reference is one human rater or an adjudicated rater ID (for example `adjudicated`); it must not be the judge. Other raters are ignored and named.
- `--positive LABEL`: the reference label the judge should catch (for example `fail`). It must appear among the holdout's reference ratings, and the holdout must also hold reference negatives, so hit and false-alarm rates are always defined. Every other reference label is negative.
- Judge labels must be labels the reference uses (or the positive label). Any other judge label (`error`, `refused`, `Fail`) is refused with the list of such labels: an abstention is not a negative verdict, and mapping it is the user's decision, to be applied identically wherever the judge is used.
- `--judge-threshold T` (optional): when the judge's ratings are numeric scores, a score at or above `T` counts as positive. `T` must be finite. The judge and the order-check rater are checked separately: both numeric with a threshold, both labels without. Choosing `T` belongs to the calibration set (see `eval-platform threshold`); it is never chosen on the holdout here.
- `--judge-version TEXT`, `--rubric FILE`, `--prompt FILE` (required): the report records the version text and each file's name, size and SHA-256, with CRLF read as LF so Windows and Linux checkouts match. It never copies rubric or prompt text, which may hold private material.
- `--order-check RATER` (optional): the judge's ratings of the same cases from a run with the presentation order changed (for example candidate and reference swapped, or rubric sections reordered).
- `--dimension NAME`: required when a file has more than one dimension.

### Held-out measures

- Confusion counts against the reference: hits, misses, false alarms, correct rejections.
- Hit rate (sensitivity), false-alarm rate, precision and accuracy, each with a Wilson interval; a rate with no cases to divide by is shown as undefined, not 0.
- Cohen's κ between judge and reference (binary), with the large-sample interval of DR-0014; not shown when either side gives every case one verdict (κ is then 0 or undefined by construction).
- Youden's J (hit rate − false-alarm rate) as a point value; Rogan-Gladen correction needs it above 0.
- The missed and falsely flagged case IDs, for error review.
- By case type: the confusion counts, hit rate and false-alarm rate with Wilson intervals. Descriptive: no test across types.
- Order check: the share of cases whose verdict changes with order (Wilson), the direction counts, and an exact McNemar p-value for a one-directional shift.
- Warnings, not refusals, when the holdout has fewer than 30 reference positives or negatives, or fewer than 100 cases (DR-0013 plans about 120).

## Reason

- One ratings format serves human agreement (US-12), judge calibration and the labelling tool.
- Two files mirror the threshold command's `--holdout` and make "calibration examples are distinct from held-out examples" checkable.
- Wilson intervals on hit and false-alarm rates are the inputs Rogan-Gladen needs; κ is reported because readers expect it, but the error rates are the decision-relevant figures.
- Hashes identify the exact rubric and prompt without moving their text into reports (CLAUDE.md, secrets and confidential data).

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Two files, holdout required** | Separation checkable; mirrors `threshold --holdout` | Two files to manage |
| A `split` column in one ratings file | One file | Changes the DR-0014 contract; easy to mislabel |
| Majority vote of several humans as reference | No adjudicator needed | Ties need a rule; an adjudicated rater ID already covers it |
| Choose the judge threshold here from the calibration file | One command | Duplicates `threshold`; ticketed if a consumer needs it |
| Copy the prompt into the report | Self-contained | Prompts can hold private data |
| Test case-type differences (Fisher with Holm) | A verdict per subgroup | Groups are small at the label budget; use `disparity` when a claim is needed |

## Consequences

- Agreement with the reference is not proof of validity: the report says the judge reproduces these reference labels on these cases, and that the reference itself may be wrong or the cases unrepresentative.
- Rogan-Gladen correction (next) reads the held-out hit and false-alarm rates from this analysis. It must:
  - treat the hit rate as sensitivity for the positive (failing) label, so a corrected pass rate is one minus the corrected failure prevalence;
  - carry the uncertainty of both rates into its interval (not combine Wilson endpoints), since the correction is unstable as Youden's J approaches 0;
  - apply the same judge label mapping and missing-rating rule to the suite as here;
  - say that it assumes the suite's case mix resembles the holdout's (rates differ by case type).

## Revisit when

- A consumer's judge produces more than two labels or ordinal scores that should stay ordinal.
- A consumer needs the threshold chosen and checked in one step.
- Several human references disagree often enough that one reference label is not credible (use agreement first, US-12).
