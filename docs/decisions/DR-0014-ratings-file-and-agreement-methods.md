# DR 0014: Ratings file and rater-agreement methods

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** US-12 (rung 3); the ratings file is also the input for US-25 judge calibration and the labelling tool

## Decision

### Ratings file

A UTF-8 CSV with a header row and one row per rating. A byte-order mark and CRLF line endings are accepted.

| Column | Required | Meaning |
|---|---|---|
| `case_id` | yes | The rated case. |
| `rater` | yes | A pseudonymous rater ID (for example `r1`, `judge-v2`). Reports show it, so do not use names. |
| `rating` | yes | The rating. A blank cell means "not rated" and is counted, not analysed. |
| `dimension` | no | Rubric dimension. Each dimension is analysed separately; never pooled. A blank cell is an error when the column exists. |
| `case_type` | no | Case group for the disagreement breakdown. One case has one type. |
| `notes` | no | Free text for the people labelling. Read and discarded; never reported. |

Any other column, a duplicate column, a row with extra or missing fields, a blank `case_id` or `rater`, a second rating by the same rater of the same case and dimension, or a case with two different `case_type` values is refused with the line number. Rater IDs, case IDs, dimensions and ratings are compared exactly (after trimming surrounding spaces).

The scale is declared on the command line (`--scale nominal|ordinal|interval`), never guessed, and applies to every dimension in the file. Ordinal and interval ratings must be plain decimal numbers (for example `1`, `4.5`); nominal ratings are any text.

### Methods

For each dimension, on cases with at least two ratings (single-rated cases are counted and excluded, and so are raters who appear only on them). A dimension with fewer than two such cases is listed as not analysed; the others are still analysed. Only when no dimension can be analysed is the file refused.

1. **Raw agreement**: the share of pairable ratings matched by another rating of the same case (Krippendorff's observed agreement, 1 − D_o under the nominal distance; exact match on the rating). With exactly two ratings per case this is the share of cases where the raters agree, with a Wilson interval; otherwise a case-bootstrap percentile interval.
2. **Krippendorff's α** (Krippendorff 2011, coincidence-matrix form) with the scale's distance: nominal (match or not), ordinal (rank distance from the observed marginals), interval (squared difference). It handles any number of raters and missing ratings. The interval resamples cases with replacement (2,000 seeded resamples, percentile), following Zapf et al. (2016) for nominal data; resamples where α is undefined are dropped and counted. Those resamples hold a single rating value, which only agreeing cases produce, so dropping them pulls the interval slightly low; the report says so. When more than 10% of resamples are undefined, the interval is withheld.
3. **Cohen's κ** only when the scale is nominal and exactly two raters rate the pairable cases, on the cases both rated. Interval: κ ± z·SE with the large-sample standard error of Fleiss, Cohen and Everitt (1969), clipped to [−1, 1].
4. Each rater's rating counts, so a high-agreement, low-κ result (one category dominant) is visible.
5. Disagreement by case type: cases, cases with any disagreement, and raw agreement per type. No chance-corrected value per type (too few cases).
6. The disagreeing cases are listed per dimension as an adjudication worklist. The adjudication protocol is a free-text option echoed in the report; when it is missing, the report says so.

Warnings, not refusals, mark dimensions where the intervals under-cover in simulation: fewer than 50 pairable cases (the κ interval covered about 92% at 30 cases), and on nominal scales a category with fewer than 5 ratings (about 87% at 30 cases with 10% positives). At 120 cases with 40% positives it covered about 94%.

No value is reported where it is undefined: κ when chance agreement is total, α when every rating has the same value. An interval is withheld when it cannot show uncertainty (zero κ standard error; every resample identical), with the reason.

## Reason

- A CSV opens in any spreadsheet, so people can label before the labelling tool exists, and the tool can write the same file.
- α covers more than two raters, missing ratings and ordered scales with one definition; κ is what most readers expect for two raters on pass/fail.
- Reference checks are available for every number: Krippendorff's published worked example (nominal 0.743, ordinal 0.815, interval 0.849), the standard two-rater κ example (0.40), statsmodels' `cohens_kappa` for κ and its standard error, and a coverage simulation for the κ interval.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **CSV, one row per rating** | Spreadsheet-friendly, missing ratings are just absent rows | Long files; scale given on the command line |
| Wide CSV (one column per rater) | Compact to read | Rater set fixed in the header; dimensions need more columns |
| Ratings inside Promptfoo metadata | One file for everything | Human labels are not Promptfoo results; labellers would edit JSON |
| Fleiss' κ for more than two raters | Familiar name | Needs every case rated by the same number of raters; α already covers it |
| Weighted κ for ordinal scales | Common for 1–5 rubrics | Overlaps ordinal and interval α; ticketed |
| Krippendorff's own bootstrap of pairable values | Matches his software | Treats rating pairs as independent; the case bootstrap respects cases |

## Consequences

- `eval-platform agreement --ratings FILE --scale SCALE [--adjudication TEXT] [--confidence] [--seed] [--output]`.
- US-25 and the labelling tool read and write this file; a change to it is a contract change.
- Agreement is reliability, not validity: two raters can agree and both be wrong. The report says so.

## Revisit when

- A consumer needs dimensions on different scales in one file (add a per-dimension scale).
- A consumer asks for weighted κ, Gwet's AC1 or prevalence-adjusted κ.
- κ intervals are needed on the ~30-case calibration set or with rare categories (a case bootstrap for κ, ticketed).
- Case-bootstrap α intervals under-cover in a simulation at the label budget of DR-0013.
