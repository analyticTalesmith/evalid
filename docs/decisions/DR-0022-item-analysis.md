# DR 0022: Classical item analysis

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** roadmap rung 5c (item analysis); the classical-test-theory part of US-14

## Decision

`eval-platform item-analysis` checks whether a set of items that are added up into one score hang together, and which items do not. It answers this for two kinds of item set:
- **Rubric items:** each output is scored on several rubric items, and the items are summed into one quality score.
- **Eval cases as items:** several systems, checkpoints or runs answer the same eval cases, and each case is scored, for example 0 or 1.

### Input: item scores CSV

UTF-8, one row per score. A byte-order mark and CRLF line endings are accepted.

| Column | Required | Meaning |
|---|---|---|
| `subject_id` | yes | What the total score describes: an output in rubric use, a system or run when eval cases are the items. |
| `item_id` | yes | The item: a rubric item, or an eval case. |
| `score` | yes | A plain decimal number. A blank cell means "not scored": it is counted, then left out. |

The reader refuses the following, naming the line:
- any other column;
- a second score for the same subject and item;
- a non-numeric score.

This is a new file. The DR-0014 ratings file and the DR-0021 scores file have rater and run columns, which have no place here.

### Statistics

Items are listed in the order they first appear in the file. The analysis uses complete subjects only, meaning subjects with a score on every item (listwise deletion). Dropped subjects are counted in the report, including subjects whose every score is blank. Constant items and equal totals are detected exactly on the decimal scores as written, not in floating point.

- **Cronbach's α:** α = k/(k−1) · (1 − Σ item variances / total-score variance). Its interval is Feldt's F-based interval (Feldt, Woodruff and Salih 1987), with df n−1 and (n−1)(k−1). α equals ICC(C,k) with items as raters, and the report says that α is a lower bound on reliability only when the items measure the same thing equally well and their errors are uncorrelated; correlated errors, such as one judge scoring every item in one pass, can make it overstate. A negative α gets its own note.
- **Per item:**
  - the mean (the item's difficulty; for 0/1 items, the share scoring 1) and standard deviation;
  - the corrected item-total correlation: the item against the sum of the other items, with a Fisher z interval;
  - α if the item is deleted.
- **Flags:** these are screening aids, not tests, and the report says so.
  - negative item-total correlation: the item runs against the rest, so it may be reverse-scored or measure something else;
  - item-total correlation below 0.2, a common screening level;
  - deleting the item raises α;
  - for 0/1 items, a mean of 0.05 or less, or 0.95 or more: almost no one fails, or almost no one passes, so the item tells subjects apart little;
  - zero variance: the item cannot correlate.
- **No automatic deletion.** The report warns that dropping items because α-if-deleted is higher capitalises on chance and can narrow what the score covers.
- **Refused, with what would make it analysable:**
  - fewer than 2 items;
  - fewer than 3 complete subjects;
  - zero variance in the total score;
  - a confidence level outside (0, 1).
- **Warnings:**
  - fewer than 30 complete subjects;
  - more than 10% of subjects dropped as incomplete.

## Reason

- A summed rubric score is only as good as its items. An item that does not track the others adds noise, or measures another construct. When eval cases are the items, a case that every system passes, or one whose result runs against overall ability, wastes budget or misleads.
- Every number has a reference check:
  - **pingouin** `cronbach_alpha` docstring example, on the `cronbach_alpha` dataset of 15 subjects × 10 items: α = 0.5917188485995826, 95% interval [0.195, 0.84]. The data are transcribed into the test.
  - **Identity:** α equals ICC(C,k) from the rung 4a code, and α-if-deleted equals ICC(C,k−1) on the reduced matrix. Both were implemented and checked independently.
  - **SciPy** `pearsonr` gives the corrected item-total correlations and their Fisher z intervals (`confidence_interval()`).
  - **KR-20:** for 0/1 items α equals KR-20, computed in the test from its own formula.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Complete subjects, α with Feldt interval, corrected item-total r** | Standard classical item analysis, checkable against pingouin and SciPy | Drops incomplete subjects |
| Pairwise covariances (pingouin's default) | Uses more data | Can give an inconsistent covariance matrix; the interval's n is ambiguous |
| McDonald's ω | Does not assume equal loadings | Needs a factor model; no standard-library reference; ticketed |
| IRT difficulty and discrimination | Item parameters independent of the sample | Needs many subjects and a model fit; ticketed (US-14) |
| Reuse the DR-0021 scores file, with `dimension` as the item | No new file | Does not fit eval cases as items; carries rater and run columns that mean nothing here |

## Consequences

- Command: `eval-platform item-analysis --scores FILE [--exclude-item ...] [--confidence] [--output reports/item-analysis.md]`.
- Ticketed: McDonald's ω, IRT, DIF, polychoric correlations for ordinal items, and the item discrimination index from upper and lower groups.

## Revisit when

A consumer's items are clearly not equally weighted measures of one construct (use ω or a factor model), or there are enough subjects for IRT.
