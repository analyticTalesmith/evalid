# DR-0010: Error-cost profiles drive threshold proposals on scored classifications

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** US-39 (rung 2); the score input is reused by US-07 (ROC and precision-recall)
- **Extends:** [DR-0002](DR-0002-classification-metrics-and-label-contract.md), which deferred score-based thresholds until they were needed

## Decision

1. **Scored input.** A scored classification export carries `metadata.case_id`, `metadata.actual_label` and the classifier's score as `response.output`, either a finite JSON number or plain ASCII decimal text (`0.7`, `-2.5e-1`; not `1_000`, `0x10`, `inf` or non-ASCII digits). Only the parsed number is kept; output text never enters the domain or report. Missing or non-numeric scores are counted and excluded, never converted into labels. `--positive` names the positive class; every other reference label is negative.
2. **Declared profile.** The profile is one of `must-never-miss`, `must-never-falsely-flag`, `balanced` or `ranked-not-gated`. It is declared on the command line (`--profile`) or by the suite's existing `metadata.error_cost_profile`; a holdout's declarations count too. Mixed profiles in the suites, or a flag that conflicts with the suite, are rejected. With no declaration the command stops, because the tool never picks one. The report labels the profile a stakeholder choice, not a statistical finding.
3. **Rule.** A case is flagged positive when its score is at or above the threshold. Candidate thresholds are the observed scores.
4. **Proposals for every profile, the declared one marked,** so the effect of the choice is visible:
   - `must-never-miss`: the lowest score among positives, so every observed positive is flagged. Reports the false flags this costs.
   - `must-never-falsely-flag`: the lowest observed score above every negative, or "flag nothing". Reports the misses this costs.
   - `balanced`: maximum Youden's J (sensitivity + specificity - 1), meaning equal weight on miss and false-flag *rates*: one miss weighs as much as N/P false flags, and the report states that ratio. That weighting is itself a choice; equal cost per error (maximum accuracy) was rejected because it moves with the curated sample's prevalence. J is compared exactly in integers (TP·N + TN·P). Ties go to the higher threshold, which flags fewer cases, and the report names the tied thresholds. When no threshold beats flagging nothing (J ≤ 0), no threshold is proposed.
   - `ranked-not-gated`: no gate and no threshold; cases are ranked for review. A top-k review rule is a ticket.
   - Thresholds are printed exactly (shortest round-trip text), never rounded, so following the printed rule keeps the profile's guarantee.
5. **Uncertainty and selection.** A threshold chosen on the same cases is optimistic: "zero misses" is true by construction. So the fit table shows only counts and Wilson sensitivity and specificity, labelled optimistic, and no bounds. With `--holdout`, the thresholds are applied unchanged to a second export, and only there are one-sided Clopper-Pearson upper bounds on the miss and false-flag rates given. A holdout that shares any case ID with the tuning run is refused. Holdout exclusions are reported, since an excluded positive would go unflagged in use.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Profile changes only the gate on hard labels | No new input | No threshold or review rule to propose; the story asks for one |
| **Scores in `response.output`, proposals for all profiles** | Shows the effect of the choice; reused by US-07 | New input variant; selection optimism must be stated |
| User-supplied cost matrix (expected cost) | Exact trade-off | Costs are rarely known; a number looks more objective than it is. Revisit if a consumer has real costs |
| Recall or precision target (e.g. 99% recall) | Common in practice | A second declaration; can be added to the profiles later |

## Consequences

- The `error_cost_profile` label that eval cases already carry now has an effect when a scored analysis runs.
- US-07 adds ROC and precision-recall curves over the same scored input.

## Revisit when

A consumer supplies real error costs or a recall or precision target, or needs multi-class thresholds.
