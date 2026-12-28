# DR 0024: Differential item functioning (Mantel-Haenszel)

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** roadmap rung 5e; the DIF part of US-14

## Decision

`eval-platform dif` asks, for each 0/1 item, whether subjects in a focal group score differently on it from subjects in a reference group who have the same total score.

A typical case: outputs are scored on pass/fail rubric checks, and each output belongs to a group, such as question language or customer segment. A check that fails more often for Spanish answers than for English answers of equal overall quality may be measuring something other than quality for that group. That could be the check's wording, or the judge applying it.

### Inputs

- **Item scores:** the DR-0022 item scores CSV (`subject_id`, `item_id`, `score`). Every item analysed must be scored 0 or 1; other scores are refused.
- **Groups:** a CSV with columns `subject_id` and `group`, one row per subject. A blank group, a repeated subject or any other column is refused, naming the line.
- **Options:**
  - `--reference GROUP` and `--focal GROUP`, both required;
  - `--exclude-item` (repeatable);
  - `--confidence`;
  - `--output`.
- **Counted, not silently lost:**
  - subjects in other groups;
  - subjects with no group;
  - subjects without a score on every item;
  - reference or focal subjects in the groups file with no scores at all.

### Statistics

The matching variable is the total score over all analysed items, including the studied item (Holland and Thayer 1988). Each total-score value is a stratum. A stratum carries information only when it has subjects from both groups and both a 1 and a 0 on the item. The lowest and highest totals never do, because the total includes the studied item.

For each item, with A and B the reference group's 1s and 0s, and C and D the focal group's, in each stratum of size T:

- **Common odds ratio:** α_MH = Σ(AD/T) / Σ(BC/T) (Mantel and Haenszel 1959). α > 1 means the item favours the reference group: at the same total, reference subjects score 1 more often.
- **ETS delta:** Δ_MH = −2.35 ln α_MH (Holland and Thayer 1985). Negative values mean the item is harder for the focal group.
- **Standard error:** the Robins, Breslow and Greenland (1986) standard error of ln α_MH; SE(Δ) = 2.35 · SE(ln α). The interval is on the Δ scale at `--confidence`.
- **Test:** the MH χ² on 1 df, with the 0.5 continuity correction applied only when |O − E| ≥ 0.5, as in R's `mantelhaen.test`. p-values are also Holm-adjusted across the items.
- **ETS category** (Zieky 1993). The |Δ| thresholds are the ones R difR prints, but difR codes A/B/C on |Δ| alone, so a difR user may see B where this report shows A:
  - **A** (negligible): |Δ| < 1, or the MH test is not significant at 0.05;
  - **C** (large): |Δ| ≥ 1.5 and |Δ| is significantly greater than 1, meaning (|Δ| − 1) / SE(Δ) > 1.645 (one-sided, 0.05);
  - **B** (moderate): everything else.

  The category uses ETS's fixed 0.05 levels whatever `--confidence` is set to.
- **Not estimable:** when either sum in α_MH is 0 (for example, no focal subject in an informative stratum ever scores 0), Δ, its interval and the category are reported as not estimable. The χ² is still given when its variance is positive. If that test is significant, the item is not hidden: the summary and the CLI list it with its direction, because one group never or always passing at matched totals is the most extreme DIF.

**Refused**, with what would make the data analysable:
- fewer than 2 items;
- a non-binary score;
- an unknown group name;
- reference and focal groups that are the same;
- fewer than 5 complete subjects in either group;
- a confidence level outside (0, 1).

**Warnings and notes:**
- **Warning:** fewer than 100 complete subjects in either group, where DIF studies usually want a few hundred.
- **Warning:** an item with fewer than 5 informative strata.
- **Note:** fewer than 10 items, so the total score matches ability only roughly, and an item with real DIF can push others into apparent DIF.
- **Note:** Mantel-Haenszel detects only uniform DIF; DIF that reverses with ability can cancel out and look negligible.
- **Note:** ETS categories use each item's own test; check the Holm-adjusted p before acting on a B flag.
- **Note:** what DIF does and does not mean. It is a difference in how an item behaves at equal total, not proof of bias; the cause must be judged on content.

## Reason

- US-14 asks for DIF once the item and group design supports it. Item scores (DR-0022) and a subject grouping now make that design available. For LLM evaluation, DIF is a direct check on whether a rubric check, or the judge applying it, treats one group's outputs differently at equal overall quality. A difference in average score alone cannot show that, because the groups may differ in real quality.
- **Reference checks:**
  - **R `mantelhaen.test` documentation**, Cochran's penicillin and rabbits data (Agresti 1990): the classical MH test, with continuity correction, has p = 0.047 as printed. The data are transcribed into the test.
  - **statsmodels `StratifiedTable`**: α_MH (`oddsratio_pooled`), the RBG standard error (`logodds_pooled_se`) and the continuity-corrected test (`test_null_odds(correction=True)`), on the rabbits data and on random stratified tables.
  - **Simulation:** under a Rasch model with no DIF, the MH test rejects at about its nominal rate. With planted DIF, the planted item is detected and its Δ has the planted sign.
  - **Category boundaries:** tested at the thresholds.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Mantel-Haenszel with ETS categories** | Standard, nonparametric, works at modest sample sizes, checkable against R and statsmodels | Binary items only; uniform DIF only |
| Logistic-regression DIF | Detects non-uniform DIF | Needs larger samples; no standard-library fit yet |
| IRT-based DIF (Lord's χ², likelihood ratio) | Model-based | Needs IRT; too few subjects in most LLM evaluations; ticketed with IRT |
| Matching purification (two-stage) | Reduces contamination from other DIF items | Extra iteration; ticketed |
| Standardisation (STD P-DIF) | Easy to read | No test; MH is the ETS primary statistic |

## Consequences

- Command: `eval-platform dif --scores FILE --groups FILE --reference G --focal G [--exclude-item ...] [--confidence] [--output reports/dif.md]`.
- Ticketed:
  - IRT, and IRT-based DIF;
  - logistic-regression and non-uniform DIF;
  - polytomous items (Mantel's test, the standardised mean difference);
  - two-stage purification;
  - more than two groups at once.

## Revisit when

Items are polytomous, DIF is expected to vary with ability, or there are enough subjects for IRT.
