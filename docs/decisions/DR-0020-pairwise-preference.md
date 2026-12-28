# DR 0020: Pairwise preference with the Bradley-Terry model

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** roadmap rung 5a (pairwise preference)

## Decision

`eval-platform preference` ranks systems from head-to-head judgments ("which answer is better, A or B?"). The judgments come from people or a judge the builder has already run; the platform makes no model calls.

### Input: comparisons CSV

UTF-8, one row per judgment. A byte-order mark and CRLF line endings are accepted.

| Column | Required | Meaning |
|---|---|---|
| `case_id` | yes | The prompt or task both systems answered. |
| `system_a`, `system_b` | yes | The two systems compared; they must differ. |
| `winner` | yes | `system_a`'s value, `system_b`'s value, or `tie`. |
| `rater` | no | Who judged; counted in the report, not modelled. |

Any other column, a blank cell (except `rater`, where blank means unknown), a system named `tie` in any capitalisation (reserved), or a winner that names neither system is refused with its line number. System names and `tie` are matched exactly, so `X` and `x` are different systems. Order within a row carries no meaning here; the DR-0019 position probe measures order effects.

### Model

- **Bradley-Terry:** P(i beats j) = 1 / (1 + exp(−(θᵢ − θⱼ))). The strengths θ are fitted by maximum likelihood (Newton-Raphson, which for this model is Fisher scoring), with the reference system fixed at 0.
- **Reference:** `--reference` is required. It is named before the results are read, usually the current production system. Strengths and their intervals are relative to it.
- **Ties** count as half a win for each system, as in the Chatbot Arena leaderboard. The report states how many ties there were. Half-wins pull strengths towards zero when ties are common, make the binomial standard errors somewhat conservative, and make the fit test conservative; the report says so. Davidson's tie model is ticketed.
- **Standard errors** come from the inverse Fisher information. Intervals are Wald intervals; p-values use the lower normal tail so they stay above zero far out. Each strength gives an expected share against the reference, P(win) + P(tie)/2, labelled as such; it is not the chance of being preferred. Newton's method that has not converged in 200 iterations is an error, not a result.
- **Every pair of systems:** the difference in strength with a Wald interval and test, and Holm-adjusted p-values across all pairs (DR-0008, US-43). The raw win–loss–tie record is shown beside each pair.
- **Best system:** named only when its difference from every other system is significant after Holm adjustment. Some of those differences may rest on pairs never compared directly; the report says so. Otherwise the report says "no single best system can be named at this sample size", and lists the systems that no other system significantly beats.
- **Fit:** the deviance against the saturated model (one win probability per pair), with a χ² test on (pairs compared − systems + 1) degrees of freedom. A poor fit means the preferences may not follow one ranking (for example A > B > C > A). The report and the terminal say so; it does not refuse. The test is reported only when every compared pair has an expected count of at least 5 for both outcomes. In review simulations, the χ² approximation rejected a true single ranking 16% of the time at 3 judgments per pair. Otherwise, and when no degrees of freedom are left, the report gives the reason it is not testable.

### Refusals

- Fewer than 2 systems, or a reference with no comparisons.
- A comparison graph that is not connected: some systems are never compared, directly or indirectly, with the rest.
- No finite maximum: a system or group of systems that never loses (or never wins) against the others. Ties count both ways. The condition is that the directed graph of wins is strongly connected (Ford 1957). The refusal names both the never-losing and the never-winning systems or groups.
- Confidence outside (0, 1).

### Warnings

- Fewer than 30 comparisons for any pair of systems that was compared. This and the next list show at most 10 pairs, with a count of the rest.
- Pairs never compared directly: their difference rests only on indirect comparisons.
- Cases that hold more than one comparison involving the same system, whether of the same pair or of different pairs. Judgments that share a case and a system's output are correlated, and the intervals assume independent comparisons. A case-bootstrap interval is ticketed.

### No verdict beyond the evidence

The report never says one system is better unless the Holm-adjusted test supports it. A non-significant difference reads as "not detected at this sample size", with the interval.

## Reason

- Pairwise judgments are often more stable than absolute scales; the research report recommends them for open-ended outputs.
- Bradley-Terry is logistic regression on pairwise differences. That gives exact reference checks:
  - **BradleyTerry2 vignette (version 1.1.4):** the printed baseball model reproduces Agresti (2002, p. 438). Its six team abilities and standard errors (Baltimore the reference) must match to four decimals, for example Milwaukee 1.5814 (0.3433) and Cleveland 0.6839 (0.3319). The vignette prints only the first rows of the data; the per-pair totals were transcribed from Agresti's 1987 win table, and fitting them reproduces all 12 printed numbers. The aggregated deviance, 15.7365 on 15 df, matches statsmodels.
  - **statsmodels:** a binomial GLM with no intercept gives strengths, standard errors and deviance on random designs, with ties as fractional counts.
  - **SciPy:** `chi2.sf` checks the χ² tail on a grid.
- A declared reference and Holm-adjusted pairwise tests follow the project rule: report the sample size and an interval, and refuse to name a winner when under-powered.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Bradley-Terry by maximum likelihood** | Standard, checkable, model-based intervals | Assumes one ranking (checked by the fit test) and independent comparisons |
| Raw win rates | Simple | Depends on who each system happened to face |
| Online Elo | Familiar from leaderboards | Order-dependent; no intervals; an approximation to Bradley-Terry |
| Bootstrap intervals over cases | Respects clustering within cases | No exact reference; ticketed as an option |
| Davidson ties model | Models ties explicitly | Extra parameter; half-wins are the common convention |

## Consequences

- `eval-platform preference --comparisons FILE --reference SYSTEM [--confidence] [--output reports/preference.md]`.
- Generating pairwise judgments (and swapping orders) is the builder's job.
- Ticketed: Davidson ties, case-bootstrap intervals, a home-advantage (position) term, per-rater models.

## Revisit when

A consumer has many judgments per case, wants order effects modelled in the ranking, or needs per-rater preferences.
