# US-18 evidence: choosing an analysis from the question and design (2026-12-15)

**Claim:** `eval-platform advise` takes a description of the question and design as flags and gives one of four answers:
- **Recommended:** the platform analysis that fits, the command to run, why it fits in plain language, its assumptions, and which answers would change it;
- **Not supported yet:** why the design needs a method the platform lacks, and what can be done today;
- **Not possible with this design:** the design rules the analysis out (labels cannot be ranked; scores that are not probabilities cannot be calibrated), and what to do instead;
- **More information needed:** when pairing, grouping, repeats or the unit of analysis are unclear, no default is assumed, and it asks only for the details the remaining analyses depend on.

It distinguishes score ranking and thresholds (US-07) from probability calibration (US-41). It recommends the paired binary (US-15), independent categorical (US-34), two-group mean (US-35) and multi-group mean (US-36) analyses for their designs. Following the maintainer's request, it also covers which errors a classifier makes: hits, misses, false alarms and correct rejections (US-06).

**State:** verified locally on Windows. Rule logic, not a statistic: no published reference applies. Checked by structural tests and the design-by-design tests below, and by a reviewer reading each route against its decision record and CLI help.

## How it is built (DR-0031)

A catalogue of entries, each declaring the designs its analysis fits, and one generic matcher, so adding an analysis is adding an entry. The tests check that:
- every one of the 5,184 fully answered designs settles exactly one entry, and every entry is reached;
- every command and flag an entry names exists in the CLI;
- every CLI command is either in the catalogue or explicitly listed as not yet in it.

[checks.txt](checks.txt): 1,319 tests pass, 42 of them for this story. ruff and pyright strict are clean.

## Run

[run.txt](run.txt), and six annotated outputs in [`examples/advise/`](../../examples/advise/README.md), which a test keeps exact:
- **Paired pass/fail:** recommends `compare`. It lists the answers that would change that: categories, a number, subgroups, counterfactual variants, three or more versions, separate cases, repeated runs, clusters.
- **Pairing not stated:** asks `--same-cases` and `--repeats`, with what each answer means, and recommends nothing.
- **Two label classifiers:** recommends `compare-classification`, naming the confusion matrix and signal-detection rates.
- **Calibration of scores:** "not possible with this design", and points to probability calibration if the classifier outputs probabilities.
- **Counterfactual variants in clusters:** summarise each cluster, then a paired comparison for shared clusters, never `anova`.
- `--groups 1` is refused (exit 2).

## Review

The reviewer checked every recommended command and flag against the CLI help and decision records, and confirmed the matcher's overlap and gap detection. It found:
- **Workarounds that could mislead.** Designs with repeated runs or clusters on shared cases were pointed to `anova`, which assumes separate cases. Scores asked for calibration with two versions were told to calibrate each version. The Holm advice mixed "against a baseline" with "each pair" and gave no steps. All fixed, with tests for each.
- **Alternatives needing one more answer were dropped,** including "if it outputs a probability: probability calibration". They are now listed with the details they still depend on.
- **Smaller fixes:**
  - "not possible" replaces "not supported yet" where the design rules an analysis out;
  - the CSV caveat for paired means with repeated runs;
  - disparity's Holm claim corrected;
  - the command-coverage test derives the CLI's commands instead of keeping a list;
  - a story reference corrected.

## Limits

- Comparisons and classifier evaluation only; the measurement analyses (agreement, reliability, IRT and others) are not in the catalogue yet.
- The Holm adjustment is explained, not computed.
- Flags that do not apply to the question are ignored silently.
- Ticketed:
  - a single-run classification report (confusion matrix with intervals);
  - a Holm helper;
  - paired AUC and calibration comparisons;
  - Cochran's Q, Stuart-Maxwell and repeated-measures ANOVA;
  - cluster-aware methods;
  - catalogue entries for the measurement analyses;
  - an interactive front end.
