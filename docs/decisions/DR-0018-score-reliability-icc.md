# DR-0018: Score reliability across raters and judges (ICC and standard error of measurement)

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** rung 4a; US-24; `eval-platform reliability`

## Decision

`eval-platform reliability` estimates how much of the spread in numeric rubric scores comes from real differences between cases, and how much comes from raters. Raters may be people or judges.

**Input**
- The input is the DR-0014 ratings CSV. Every rating used must be a number; anything else is refused with its line, as in DR-0014.
- An ordinal rubric (for example 1 to 5) is allowed but treated as interval, and the report says so.
- `--exclude-rater` (repeatable) leaves out raters such as the `adjudicated` reference, as in `agreement`.
- `--dimension` picks one dimension. It is required when the file has more than one.

**Design**
- This is a two-way crossed design: every case is scored by the same raters. Only complete cases, scored by every rater, are analysed.
- The report counts the incomplete cases that were dropped and how many cases each rater scored. It warns when more than 10% of cases are dropped.
- A design where different raters score different cases (one-way) is ticketed.

**Declared use: the user must state both**
- **`--raters random`:** the raters stand for a wider pool that could be swapped in, for example any of several judge models or any trained rater. **`--raters fixed`:** these exact raters are always the ones used.
- **`--agreement absolute`:** a score is read against a fixed threshold or compared across raters, so rater leniency counts as error. **`--agreement consistency`:** only the ranking of cases matters, so a constant offset between raters does not count.

The two choices pick the ICC form from McGraw and Wong (1996):

| | absolute | consistency |
|---|---|---|
| `random` | ICC(A,1) and ICC(A,k), two-way random | ICC(C,1) and ICC(C,k), two-way random, consistency |
| `fixed` | ICC(A,1) and ICC(A,k), two-way mixed | ICC(C,1) and ICC(C,k), two-way mixed |

- **Same formulas for random and fixed raters:** the point estimate and interval depend only on the agreement type. The rater choice changes what the report says the figure applies to: any comparable rater, or these raters only. That follows McGraw and Wong.
- **Single and average forms:**
  - The single-rater form describes a score from one rater.
  - The k-rater form describes the mean of all k raters.
  - Both are shown, labelled by which score the builder will actually use.

**Methods**
- **Mean squares:** a two-way ANOVA without replication gives rows (cases), columns (raters) and residual. Residual and within-case sums of squares are summed directly, never found by subtraction, and sums below 1e-12 of the total are taken as 0, so a constant offset between raters gives exactly zero residual instead of float noise. Checked against statsmodels.
- **Point estimates:** ICC(1), ICC(A) and ICC(C), with the formulas of Shrout and Fleiss (1979) and McGraw and Wong (1996).
- **Intervals:** F-based. For ICC(A), the approximate degrees of freedom follow McGraw and Wong. This is transcribed from R `psych::ICC`, the implementation pingouin validated against.
- **F quantiles:** computed in the standard library: a regularized incomplete beta by continued fraction, with both tails computed without cancellation, inverted by bisection on log F, matching the upper tail for upper quantiles. Tests check it against SciPy (DR-0006), including degrees of freedom below 1 and tail areas of 0.0005.
- **Variance components:** σ²_case = (MS_case − MS_resid)/k, σ²_rater = (MS_rater − MS_resid)/n and σ²_resid = MS_resid. A negative component is set to 0 for the SEM, and the report notes it.
- **Standard error of measurement (precision, in score units):**
  - For a single rater: absolute √(σ²_rater + σ²_resid), consistency √σ²_resid.
  - For the k-rater mean: those variances divided by k.
  - The report says what this means, and the wording depends on `--raters`: for random raters, the distance from the case's long-run mean over comparable raters; for fixed raters, from the case's mean over these raters.
  - For fixed raters with absolute agreement, the k-rater SEM keeps the McGraw and Wong form, which counts each rater's offset as error even though the offsets average out over these same raters. The report says so. With fixed raters and no replication, rater-by-case differences cannot be separated from noise and count as error.
- **One-way ICC(1):** shown for comparison, so the cost of ignoring rater differences is visible.
- **Rater table:** each rater's number of scored cases (all cases), and mean and standard deviation on the complete cases, so a lenient or harsh rater, or one who sticks near the middle of the scale, is visible. This is the input that rung 4b's bias probes build on.

**Refusals**
- Fewer than 2 raters, or fewer than 3 complete cases.
- Ratings that are not numbers, or are not finite.
- No variance at all: every complete score is the same.

**Not estimable, reported rather than refused**
- Raters who agree exactly (or differ only by a constant offset, under consistency) give ICC = 1 and SEM 0, with no interval and a note: there is no error variance to estimate one from.
- A single-rater estimate outside [−1/(k−1), 1], a k-rater estimate above 1, a reversed interval, or a bound with no finite F quantile is shown as "not estimable" or "no interval", with a note. This happens when raters differ more than cases do, usually with few cases; psych::ICC prints such values unchanged. The single-rater ICC(A) bounds are clamped to [−1/(k−1), 1] before the k-rater transform.
- A confidence level outside (0, 1).

**Warnings**
- Fewer than 30 complete cases: the intervals are wide.
- More than 10% of cases dropped as incomplete.
- A negative ICC estimate: reported as computed, with a note that it means less agreement than chance and usually a small sample or very little real difference between cases.

**No cutoffs.** The report never calls a reliability "good" or "poor". The required reliability depends on how the scores are used and on what an error costs (US-24). It shows the estimate, the interval and the SEM in score units, so the reader can judge against their own threshold.

## Reason

- A rubric scored by several judges is only as useful as its reliability for the way the score will be used.
- Naming the ICC form from two plain questions avoids the common mistake of reporting the most flattering of six ICCs.
- The SEM turns the coefficient into score units, which are easier to act on than a correlation.

## Reference checks

- **NAG Library g04gaf (Mark 26.1) example:** ICC(1,1) on the Shrout and Fleiss (1979) six-case, four-judge data is 0.17, 95% CI −0.13 to 0.72, F 1.79 on 5 and 18 degrees of freedom.
- **pingouin 0.7.0 `intraclass_corr` documentation example:** 8 wines and 4 judges. All six forms, with F, degrees of freedom and 95% intervals to two decimals, for example ICC(A,1) 0.728 [0.43, 0.93] and ICC(C,k) 0.915 [0.75, 0.98].
- **The F quantile against SciPy `f.ppf`**, over a grid that includes non-integer degrees of freedom.
- **Coverage simulation:** under the normal two-way model, intervals cover the true ICC at about the nominal rate for 30 cases and 3 raters.
- **Identity:** each ICC equals its variance-component ratio, which ties the SEM's components to the checked ICC.
- **statsmodels two-way ANOVA:** the mean squares, and the ICC(C) intervals rebuilt from them with SciPy F quantiles at 90% and 99% confidence and with 2 and 4 raters.
- **Edge cases:** 3,000 random small designs never report a single-rater ICC outside [−1/(k−1), 1], a value above 1, or a reversed interval.
- The published references give intervals to two decimals only; tighter checks rest on the SciPy and statsmodels oracles.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Report all six ICCs and let the reader choose (rejected) | Nothing hidden | Invites picking the highest; the story asks the method to name its facets |
| Generalizability theory with more facets (deferred to rung 5, US-14) | Separates occasions, items and raters | Needs designs and data the project does not collect yet |
| Mixed-model (REML) estimation that allows missing cells (rejected for now) | Uses incomplete cases | Iterative estimation with no standard-library reference; DR-0006 |
| Bootstrap intervals (rejected) | Fewer distributional assumptions | Little support at small n; F-based intervals are the published reference |
| **Two-way ICC from two declared questions, plus SEM** | Matches the use; checked against published output | Complete cases only; normal-model intervals |

## Consequences

- New: the `reliability` command, the domain types, a statistics module, the report and a port. A standard-library F distribution joins `statistics/`.
- There are no new dependencies.

- Ticketed: show the approximate degrees of freedom used by the ICC(A) interval; a wider coverage grid (n of 10 and 100, rater-dominated designs).

## Revisit when

- Raters score different subsets of cases: one-way or REML designs (ticketed).
- Scores have more facets, such as repeated runs of the same judge or several rubric items: generalizability theory (rung 5).
- Ratings are clearly ordinal with few levels and floor or ceiling effects: consider weighted κ or α instead (journal ticket).
