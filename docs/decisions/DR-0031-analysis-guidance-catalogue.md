# DR 0031: Analysis guidance from a catalogue of declared designs

- **Status:** accepted; the classification routes were updated by [DR-0032](DR-0032-classification-task-taxonomy.md), which replaced `compare-classification` with `classification report` and `classification compare`
- **Date:** 2026-12-15
- **Applies to:** US-18 (roadmap cycle 1). The maintainer chose on 2026-12-15:
  - **Flags:** the design is described with command-line flags (option A), to be extended over time.
  - **Classification:** the guidance must cover classification beyond scores versus calibration, including which errors a classifier makes (true and false positives and negatives).
  - **Extensibility:** adding an analysis should not mean hand-editing a decision tree.

## Decision

### Command

```
eval-platform advise [--question compare|classifier]
    [--outcome pass-fail|categories|number] [--groups N] [--same-cases yes|no]
    [--grouping versions|subgroups|counterfactual]
    [--prediction labels|scores|probabilities] [--focus errors|ranking|threshold|calibration]
    [--versions 1|2] [--repeats none|runs|clusters]
```

Every flag is optional; a missing flag means "unknown". The answer is one of three:
- **Recommended:** the analysis, the command to run, why it fits (in plain language), its assumptions, and which answers would change it.
- **Not supported yet:** why the design needs a method the platform lacks, and what can be done today (aggregating to the cluster, comparisons with a baseline adjusted by Holm's method, explained step by step, and so on).
- **Not possible with this design:** the design itself rules the analysis out (a label cannot be ranked; a score that is not a probability cannot be calibrated), with what to do instead. The entry's `impossible` flag marks these, so the output never says "yet" for them.
- **More information needed:** no default is chosen. It asks only for the unknown details that the remaining candidate analyses depend on.

### A catalogue, not a decision tree

The guidance is data plus one generic matcher (`domain/analysis_catalog.py`, `domain/guidance.py`), following the evaluation-kind catalogue of DR-0012.
- **Dimensions** (question, outcome, groups, same cases, grouping, prediction, focus, versions, repeats) each declare their flag, question, values and a plain description of each value.
- **Entries** each declare the values they require on the dimensions they depend on, and carry their title, command, story, decision record, explanation, assumptions and (for an unsupported design) the workaround. An entry ignores dimensions it does not name.
- **Matching:**
  - a design matches an entry when every dimension the entry names is answered with an accepted value;
  - a *fallback* entry applies only when no other entry is possible (for example "several runs per case" for designs whose analysis cannot use them);
  - unknown answers leave several candidates. The matcher asks for the unknown dimensions every candidate needs or, if there are none, the first unknown dimension any candidate needs, in the dimensions' order. Questions come from the specific candidates; fallbacks only cover what they leave.
  - **alternatives:** for each answer an entry depends on, every other value is tried. One that settles a different entry is listed; one that leaves several candidates is listed with its first supported candidate and the details it still depends on.
- **Structural checks** (tests):
  - every fully answered design matches exactly one entry, so entries never overlap and no design falls through, and every entry is reached;
  - every command an entry names exists in the CLI, and every flag its command or workaround text names exists in that command's (or `advise`'s) help;
  - every CLI command is either named by a supported entry or listed in the test as not yet in the catalogue (the measurement analyses, `run`, `gate`, `plan` and others), so a new command must be classified.

**Adding an analysis** is therefore: build it, then add one entry (and a dimension value if it needs a new design distinction). The tests fail if the entry overlaps another or leaves a gap. A new kind of question is a new value of `question` plus its entries. The `advise` flags are generated from the dimensions.

**Limits of the pattern** (found in review):
- An entry accepts a set of values per dimension and cannot say "all except": a rule like "scores or probabilities, except scores asked for calibration" takes two entries with similar text.
- `--groups` is a count recoded into `two` or `three-or-more`; that recoding is special-cased by name in the CLI and the renderer. Another numeric dimension would need the same code.
- The partition test enumerates every combination of answers (5,184 today), so each new dimension multiplies it.

### The rules today

Comparisons (`--question compare`):

| Design | Analysis |
|---|---|
| Pass/fail, two versions, same cases | `compare`, exact McNemar and a paired pass-rate interval (US-15); `--repeated` when each case ran several times (US-13) |
| Pass/fail or categories, independent groups | `categorical` (US-34) |
| Pass/fail across subgroups of one run | `disparity`, four-fifths screen (US-43) |
| Pass/fail across counterfactual variants of the same cases | `fairness` (US-42) |
| A number, two groups | `means --design paired` or `independent` (US-35); several runs per case are averaged when paired |
| A number, three or more independent groups | `anova` (US-36) |
| Same cases in three or more conditions (with or without repeated runs); categories on the same cases | Not supported yet: compare each version with a baseline chosen beforehand, adjusted by Holm's method (explained step by step); never `anova`, which assumes separate cases |
| Repeated runs or clustered units where no entry handles them | Not supported yet: summarise each case or cluster into one number, then a paired comparison if the groups share cases or clusters, an independent one if not |

Classifiers (`--question classifier`), after the signal-detection and selection-study tradition of industrial-organisational psychology (hits, misses, false alarms and correct rejections; sensitivity, specificity and their trade-off at a cut score; base rates; the cost of each error) and the prompt-evaluation norm (accuracy, precision, recall and F1 per class):

| Prediction and focus | Analysis |
|---|---|
| Labels, which errors (two versions) | Now `classification compare` (DR-0032). As built: `compare-classification`: confusion matrix and, for each class, sensitivity, false-alarm rate, specificity, precision, F1, d′ and criterion c (US-06) |
| Labels, which errors (one run) | Now supported by `classification report` (DR-0032). As built: not supported yet: a single-run confusion-matrix report is ticketed. Today: `compare-classification` against an earlier run, or `judge` for a binary judge with a human reference |
| Scores or probabilities, ranking | `roc`: ROC AUC with a DeLong interval, average precision (US-07) |
| Scores or probabilities, threshold or errors | `threshold`: a cut score per error-cost profile, with the misses and false flags each costs (US-07, US-39) |
| Probabilities, calibration | `calibration`: Brier score, log loss, calibration curve and slope (US-41) |
| Scores (not probabilities), calibration, however many versions | Not possible: calibration needs probabilities. This is the US-07 and US-41 distinction |
| Labels, ranking or threshold or calibration | Not possible: labels have no scores to rank or cut |
| Two versions of a scored or probabilistic classifier | Not supported yet: paired AUC and calibration comparisons are ticketed |

### Output

Plain text on stdout, through the CLI's ASCII-safe printer. Exit 0 for any of the three answers; 2 for an invalid flag.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Declarative catalogue with a generic matcher and partition tests** | Adding an analysis is one entry; overlaps and gaps are caught by tests | Rules must fit "required values per dimension" (fallbacks cover the rest) |
| Hand-written decision tree | Most flexible | Every new analysis edits the tree; gaps and overlaps go unnoticed |
| Entries as files (TOML or YAML) loaded at run time | "Features as files"; editable without Python | A runtime parser (DR-0006) and a schema to version, for no current consumer |
| Plugin entry points for third-party analyses | Others can extend the platform | A public plugin interface to support; no one needs it yet |
| Interactive questions (option B) or a design file (option C) | Friendlier, or reusable | Harder to script and test, or a new schema; can sit on top of the same matcher later |

## Consequences

- The entries are plain frozen dataclasses, so moving them to files or to entry-point plugins later is mechanical. That is the revisit trigger, not a plan.
- The guidance names only analyses the platform has; measurement analyses (agreement, reliability, IRT and others) are not yet in the catalogue.
- **Review fixes** (2026-12-15):
  - the repeated-run and cluster workarounds sent designs with shared cases to `anova`; they now depend on the design;
  - scores asked for calibration with two versions were told to calibrate each version;
  - the Holm advice mixed "each against a baseline" with "each pair" and gave no steps;
  - alternatives needing one more answer were dropped;
  - the paired-means route did not warn that a CSV must average runs first;
  - "not supported yet" was printed for analyses that are impossible by design;
  - disparity's Holm adjustment was overstated (intervals and the four-fifths screen are not adjusted);
  - the command-coverage test used a hand-kept list;
  - repeated runs were attributed to US-01 instead of US-13.
- Ticketed:
  - a single-run classification report (confusion matrix with intervals);
  - a Holm helper (or a family-size option on `compare` and `means`), so the adjustment is not done by hand;
  - a note when a flag does not apply to the question asked (today it is ignored silently);
  - `--repeats` cannot say "runs and clusters" together, and the alternatives list shows one of two answers that lead to the same entry;
  - paired AUC and calibration comparisons;
  - Cochran's Q, Stuart-Maxwell and repeated-measures ANOVA;
  - cluster-aware methods;
  - catalogue entries for the measurement analyses;
  - an interactive front end.

## Revisit when

A third party needs to add an analysis without editing this repository, or entries need editing by people who do not write Python.
