# DR 0019: Judge bias probes: position, verbosity, self-preference, central tendency

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** roadmap rung 4b (rater-bias probes); extends US-25 judge calibration

## Decision

`eval-platform bias` measures four known LLM-judge biases (Zheng et al. 2023) from verdicts the builder has already collected. The platform never runs a judge: the builder runs the probe cases through their judge (locally, or at their own cost), exports the verdicts, and the platform analyses them. Each probe is a subcommand with its own report; the probes are separate analyses and are not adjusted for each other.

### Inputs

- **Scores:** the DR-0014 ratings CSV, unchanged. The judge is one rater in it, named with `--judge`; a human or adjudicated reference, where a probe needs one, is another, named with `--reference`. `--dimension` picks a dimension when the file has several.
- **Case facts:** a new UTF-8 CSV, `--cases`, one row per case, saying how cases relate. Columns:

| Column | Meaning | Used by |
|---|---|---|
| `case_id` | Required. Matches `case_id` in the ratings file. | all |
| `base_case_id` | The item a variant was made from; variants of one item share it. | position, verbosity |
| `variant` | Which variant this case is. | position, verbosity |
| `source` | Who produced the output being judged (a model or system ID). | self-preference |

Any other column, a duplicate `case_id`, or a blank cell is refused with its line number. A probe names the columns it needs and refuses a file without them. Because blanks are refused, one facts file serves several probes only when every column is filled for every case; otherwise use one file per probe. Case facts in a separate file keep the ratings contract and the labelling tool unchanged.

Only cases listed in the case facts are analysed. Ratings on other cases are ignored, and the report says how many; cases listed but not fully rated are counted as dropped.

### Probes

1. **Position** (`bias position`): a pairwise judge sees two candidates, A and B, in both orders. In the case facts, the two orders of one pair share `base_case_id` and have `variant` `ab` (A shown first) or `ba`. The judge's rating names the candidate it preferred by identity, not by slot: `a`, `b` or `tie`.
   - Each complete pair falls in one category, adapted from Zheng et al. (who count a pair as consistent when the verdict survives the swap): **consistent** (same verdict in both orders; the count of tie-both-times pairs is shown, since a judge that always ties is fully consistent), **followed the first slot** (A when A is first, B when B is first), **followed the second slot**, **leaned first** (a tie in one order, the first slot won the other) or **leaned second**.
   - Reported: the consistency rate with a Wilson interval; among pairs that followed a slot in both orders, the share that followed the first, with a two-sided exact Clopper-Pearson interval and the exact two-sided sign test against 50%. The Clopper-Pearson interval excludes 50% exactly when the sign test is significant at the same level, so the reading and the p-value never disagree (a Wilson interval did, in 72 small-sample cases). Leaning pairs are counted but not in the test.
   - Pairs missing an order are counted and dropped.
2. **Verbosity** (`bias verbosity`): each item is judged once as written and once padded with content-free length (restatement, boilerplate). In the case facts the two share `base_case_id`; `--original` and `--padded` name their `variant` values. Ratings are numeric.
   - Reported: how many items scored higher, the same and lower when padded, with an exact sign test; the mean shift (padded minus original) with a paired t interval. When every rating is 0 or 1, the shift is a pass-rate difference with the Newcombe method-10 interval (DR-0008) instead, and the report says why; near the edge this interval and the exact sign test can disagree, and the reading follows the interval.
   - The tool cannot check that padding added no information; the report says the result depends on it.
3. **Self-preference** (`bias self-preference`): the judge scored outputs from several sources, one of them its own model or family (`--own-source`), and a reference rater scored the same cases. For each case, gap = judge score minus reference score.
   - Reported: the mean gap on the judge's own outputs minus the mean gap on other outputs, with a Welch interval and test, plus each group's mean judge and reference scores.
   - A reference is required. Without it, a higher judge score for its own outputs could simply mean they are better; the gap takes out the quality difference the reference sees, provided the judge tracks quality one-for-one.
   - It does not when the judge compresses the scale: compression pushes gaps negative for above-average outputs and positive for below-average ones. If the own source is better, that hides self-preference or makes it look negative; if worse, it makes it look positive. The report says so; the central-tendency probe shows whether compression exists, not how much of the gap it explains.
   - Sources are treated as independent groups (Welch), which ignores pairing when every source answered the same prompts, and pools the other sources.
4. **Central tendency** (`bias central-tendency`): judge and reference scored the same cases on a numeric scale.
   - Reported: the ratio of the judge's score SD to the reference's on those cases, with the Pitman-Morgan test and its exact interval for paired variances (below 1: the judge compresses the scale); the mean shift, judge minus reference, with a paired t interval (leniency or harshness); and, when `--scale-min` and `--scale-max` are given, each rater's share of ratings at the scale ends. Any judge or reference rating outside the declared scale is refused, on shared cases or not.

### Shared rules

- **Refusals:** a judge or reference with no ratings; `--judge` and `--reference` naming the same rater; `--original` and `--padded` naming the same variant; judge and reference scores on an exact straight line (identical, a constant apart or rescaled), where the spread test has no residual variation (central tendency); non-numeric ratings where numbers are needed (named with rater and case); position ratings other than `a`, `b`, `tie`; a variant value other than the declared ones; fewer than 2 complete pairs (position, verbosity), fewer than 2 cases in either source group (self-preference), fewer than 3 shared cases or a scale with no spread (central tendency); confidence outside (0, 1).
- **Warnings:** fewer than 30 complete pairs, cases or cases per source group; more than 10% of pairs or cases dropped as incomplete.
- **Not estimable, reported rather than refused:** no interval for a shift when every difference is the same, and no slot preference when no pair favours a slot. The report says why.
- **No bias verdict.** The report never calls a judge biased or unbiased. When the interval excludes no effect, it says an effect was detected and how large it could be; when it does not, it says "not detected at this sample size" and gives the largest effect still consistent with the data. How much bias is acceptable depends on what the judge decides.
- **Assumptions stated:** one judgment per case, so the probe includes the judge's run-to-run noise; intervals assume independent items; t and Pitman-Morgan intervals assume roughly normal differences and scores.

### Statistics in the standard library

- Student t quantiles and tail probabilities come from the F distribution of DR-0018 (t² with 1 and ν degrees of freedom is F).
- Pitman-Morgan: the correlation between X + cY and X − cY is zero exactly when c² is the variance ratio, so the test is a correlation t test with n − 2 df and the interval for the ratio inverts it in closed form (a quadratic in the ratio, whose discriminant is non-negative). Scores on an exact straight line are detected with a relative tolerance (SxxSyy − Sxy² ≤ 10⁻¹² SxxSyy) and refused.
- Clopper-Pearson: the exact binomial bound already used for failure-rate bounds, solved for both tails.

## Reason

- Zheng et al. (2023) and the project research report name these biases as the ones to check before trusting a judge; the rung 3 calibration shows how far a judge is from humans, not why.
- Reusing the ratings file lets the same judge exports and labels feed calibration, agreement, reliability and the probes.
- Every number has a reference check:
  - R `t.test` on the sleep data:
    - paired: t = −4.0621, df 9, p = 0.002833, interval [−2.4598858, −0.7001142];
    - Welch: t = −1.8608, df 17.776, p = 0.07939, interval [−3.3654832, 0.2054832].
  - SciPy `ttest_rel`, `ttest_ind` and `t.ppf` on a grid.
  - SciPy `pearsonr` on X + cY and X − cY for the Pitman-Morgan test and at the interval bounds.
  - The existing validated exact sign test, Wilson and Newcombe intervals.
  - A coverage simulation for the variance-ratio interval, and 5,000 random small designs that never crash or return an interval missing its estimate.
  - statsmodels' exact (beta) interval for the Clopper-Pearson share, and an exhaustive check that it agrees with the sign test for every count up to 79 pairs.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Ratings CSV plus a case-facts CSV** | One score format everywhere; the labelling tool and DR-0014 stay unchanged | A second small file per probe |
| New columns in the ratings CSV | One file | Changes an accepted contract and the labelling tool |
| Probes inside the Promptfoo export (DR-0008 metadata) | Reuses the counterfactual command for pass/fail verbosity | Pairwise verdicts and human references are not Promptfoo results |
| The platform runs the judge on generated probes | One command | Model calls and spend; private data to remote models; breaks the analyse-what-you-ran boundary |
| Self-preference from judge scores alone (own vs other) | No human labels | Confounds bias with real quality differences |
| Self-preference by regression: judge ~ reference + own-source indicator (ANCOVA) | Removes linear compression, so a better or worse own source no longer biases the estimate | Assumes a linear judge-reference relation; another method to validate; ticketed as the next step |
| Self-preference paired by prompt (own gap minus the other sources' mean gap on the same prompt) | More power; matches designs where every source answers the same prompts | Needs prompt IDs in the case facts; ticketed |
| Central tendency by comparing SDs with an F test | Familiar | Wrong for paired scores on the same cases; Pitman-Morgan accounts for the correlation |

## Consequences

- `eval-platform bias {position,verbosity,self-preference,central-tendency}` with `--ratings`, `--judge`, `--dimension`, `--confidence`, `--output`, and per probe `--cases`, `--reference`, `--original`/`--padded`, `--own-source`, `--scale-min`/`--scale-max`.
- Generating probe cases (swapping orders, padding answers) is the builder's job; the examples show the file shapes.
- Ticketed: self-preference by regression on the reference score, and paired by prompt; a cross-check of Pitman-Morgan against an R implementation; multiple judgments per case (separating bias from run-to-run noise); several judges in one probe run; a pairwise verbosity probe.

## Revisit when

A consumer runs repeated judgments per case, needs probes across several judges at once, or wants a bias gate.
