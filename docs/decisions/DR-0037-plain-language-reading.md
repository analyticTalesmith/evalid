# DR 0037: A plain-language reading of comparison results

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** US-37. First in the reports of `means` (DR-0029), `repeated-measures` (DR-0035) and its two-factor form (DR-0036). `compare` already reads its pass-rate interval against a margin (`--margin`, `margin_verdict`), in the same vocabulary.

## Context

US-37 asks that a builder without statistical training can tell whether the evidence points to improvement, degradation, or neither. They should be able to see what the result means and does not mean, and when the method applies. The full detail must stay available, and a non-significant result must never read as proof of no effect.

## Decision

Each of these reports opens with an **In plain language** section, before the technical result. It has one reading per comparison, each with:
- **a headline,** in one of these readings:
  - *Evidence of improvement*;
  - *Evidence of degradation*;
  - *Not worse by more than the margin*;
  - *Inconclusive*;
  - with no declared direction, *higher* or *lower*;
- **what it means:** the range of effects the data support;
- **what it does not mean:** for an inconclusive result, always "this is not evidence of no effect", and the result's scope (these cases);
- **about this method:** when it applies, and what it assumes.

### The rules

| Reading | When |
|---|---|
| Improvement / degradation | The test, after any multiplicity adjustment, detects a difference, and the interval is wholly on the better or the worse side |
| Not worse by more than the margin | A margin was declared and the interval rules out a loss larger than it (an interval-inclusion non-inferiority reading at the report's confidence level) |
| Borderline | The test detects a difference but the interval still includes no change (for example an exact McNemar p beside a Newcombe interval). Neither improvement nor degradation is claimed |
| Not tested | The test is undefined because every case differs by the same amount (DR-0035); no interval-based claim is made |
| Inconclusive | Anything else; the reading names the largest loss and gain the interval still allows |

- **Interaction contrast:** the 2 × 2 difference in differences (DR-0036) is read as "the effect differs: it is larger or smaller on one level than on the other", never as improvement or degradation. A smaller benefit is not a loss, and a lower-is-better metric would make "gain" name a loss. No margin applies to it: `--margin` declares the largest acceptable loss between conditions, not the largest acceptable change in an effect. When the simple-effect readings differ between levels, the section says that this is not itself a test; the interaction test is.

- **Direction:** declared with `--better higher|lower`. It defaults for the metrics whose direction is fixed: a pass rate and a score are higher-is-better; latency and cost are lower-is-better. A declaration that contradicts these is refused. A CSV value has no default: without `--better` the reading says "higher" or "lower" and does not judge.
- **Margin:** `--margin` is the largest loss that would not matter, in the outcome's units (a fraction for a pass rate). It must be declared before the run, and the reading says so.
- **Adjusted tests take precedence:** when a Holm-adjusted test does not detect a difference that the unadjusted interval excludes, the reading is inconclusive and says why.

## Alternatives rejected

- **Inferring direction from the metric's name for CSV values:** a guess about the user's metric could turn a degradation into an improvement.
- **A separate `explain` command:** the reading belongs beside the result it reads, or it will be skipped.
- **Wording from p-values alone:** a p-value says nothing about how large an effect could be. The interval does, so the reading is built from it.

## Limits

- **Margin reading:** the "not worse" reading uses the report's interval (95% by default). That is more conservative than the 90% interval of a one-sided test at 5%, and the reading does not claim a test at a stated α.
- **Several "not worse" readings are not adjusted:** improvements and degradations are gated by the Holm-adjusted test, but each "not worse" reading uses its pair's unadjusted interval. With several pairs, the chance that at least one is wrong exceeds the stated level, and the report says so. Adjusted (simultaneous) intervals are ticketed.
- **Other commands:** the reports of `categorical`, `anova` and the classification commands do not yet carry the section (ticketed).

## Amendment (2026-12-15): the other comparison reports

The section now also opens the `categorical`, `anova`, `classification report` and `classification compare` reports. This replaces the "Other commands" limit above.

| Report | Reading |
|---|---|
| `categorical`, `anova` (omnibus tests across independent groups) | "Evidence that the groups differ in …" with the effect size (Cramér's V or η²), its interval and p, and where the difference lies: the cell with the largest adjusted residual, or the highest and lowest means, stated as not tested pairwise. Otherwise "Inconclusive", with how large the effect could still be, or, when the V interval's upper end is the method's floor, that the data are too few to say. Neither reading says which groups differ or names a better group: these commands take no direction |
| `classification report` (one run, no comparison) | A description, not a verdict: accuracy with its interval, against always predicting the most common class (the exact one-sided no-information test). Binary: sensitivity and specificity for the positive class. Multiclass: the class with the lowest sensitivity, against the highest. With the reject option, coverage and selective accuracy; with the open set, the share of unknown cases flagged. It warns that accuracy can hide a failing rare class |
| `classification compare` | The DR's rules on the paired accuracy difference: the exact McNemar test decides detection and the Newcombe interval gives the size, so the borderline reading covers their disagreement. Classes whose paired sensitivity interval lies wholly on one side of zero are listed, marked unadjusted for the number of classes |

`classification compare` takes no `--margin` yet, so it has no "not worse" reading.

## Amendment (2026-12-15): a margin for `classification compare`

`classification compare --margin 0.05` declares the largest accuracy decline that would not matter, as a fraction, exactly as `compare --margin` does for a pass rate. This replaces the line above saying it takes no margin.
- **Same rule as `compare`:** the accuracy difference's Newcombe interval is read by `margin_verdict` into improved, non-inferior, regressed or inconclusive. The result carries that decision, the CLI prints it, and the report header states the margin.
- **The plain-language reading follows the same interval rule,** with no separate test deciding detection, so the reading and the verdict cannot disagree. This replaces the first amendment's "the exact McNemar test decides detection". The exact McNemar p is still reported beside the interval.
- **Rejected:** keeping McNemar as the detection test. Two rules for one decision would let the verdict say "improved" while the reading said "inconclusive".
- **Not added:** a `--gate` exit code for classification, which `compare` has. Ticketed if a CI consumer needs it.

## Amendment (2026-12-15): review of the extended readings

These corrections replace the earlier amendments where they conflict.
- **`classification compare`, test and interval disagreeing:** when the exact McNemar test and the Newcombe interval disagree, in either direction, the reading is *borderline*, matching the report's note. The printed verdict still follows the interval, as `compare`'s does. So "the reading and the verdict cannot disagree" holds except in this flagged case.
- **Cramér's V beside the categorical verdict:** the verdict comes from the test that gave the p-value (χ², exact or Monte Carlo). V's interval is a two-sided χ² approximation at the report's level, so its lower end can be 0 beside a detected difference. The reading quotes the interval only when it agrees with the verdict, labelled approximate. When its upper end is the method's floor, it says the upper end cannot be estimated.
- **Categorical "where" sentence:** it names the cell that departs most from what equal groups would give, in adjusted residuals. With two groups, the two cells in each outcome column tie, so it describes the column.
- **Single-run classifier description:**
  - ties for the lowest sensitivity name every tied class;
  - equal sensitivities are said to be equal;
  - fewer than two classes with reference cases are said to prevent a comparison;
  - an accuracy below the most-common-class rate says so;
  - "beats that baseline" carries its exact test's p.
- **Small statistics:** η², V and shares are never rounded to zero.
- **Still open:** computing V's interval at 1 − 2α, as η²'s is, so that it agrees with the χ² test by construction. This changes DR-0028's statistics, so the choice is the owner's. Also open: flagging a Monte Carlo p-value within two standard errors of α (ticketed).

## Amendment (2026-12-15): V's interval settled

The owner chose the interval at 1 − 2α for Cramér's V, recorded in the [DR-0028 amendment](DR-0028-independent-categorical-comparison.md). With the χ² test the categorical reading now always quotes the interval; the guard above remains for the exact and Monte Carlo tests.

## Amendment (2026-12-16): limits exactly on a threshold

Mutation testing (DR-0041) pinned what happens when an interval's limit lands exactly on zero or on minus the margin; this record's wording ("rules out a loss larger than it") had left it open.
- **The rule:** limits are compared strictly. A lower limit exactly at zero is not an improvement, and a lower limit exactly at minus the margin is not "not worse": a loss of exactly the margin is still possible. "The margin" therefore reads as the smallest loss that would matter, and "not worse" as "rules out a loss of the margin or more".
- **Why:** it is the usual non-inferiority test, whose null hypothesis is a decline of the margin or more, and the conservative reading for a ship decision. Exact ties are realistic: in repeated mode, bootstrap limits of per-case rates are multiples of 1/n.
- **Rejected:** treating a limit on the threshold as clearing it (`>=`). It matches the earlier wording but makes "not worse" claim more than the interval shows.
- **Code:** unchanged; `margin_verdict` and the reading already compared strictly. Their docstrings now state it.
