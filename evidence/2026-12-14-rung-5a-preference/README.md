# Rung 5a evidence: pairwise preference (2026-12-14)

**Claim:** A builder with head-to-head judgments ("A, B or tie?") can rank systems by Bradley-Terry strength against a reference declared in advance. Each strength comes with a sample size and an interval. Every pair gets a Holm-adjusted test. A best system is named only when the evidence supports it, and a check shows whether one ranking fits the preferences. The platform makes no model calls.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 854 tests pass, 62 of them for this slice; ruff and pyright strict are clean.

| Check | Reference | Tolerance |
|---|---|---|
| Strengths and standard errors | BradleyTerry2 1.1.4 vignette, `summary(baseballModel1)` (Agresti 2002, p. 438): all six printed abilities and standard errors, e.g. Milwaukee 1.5814 (0.3433) | 4 printed decimals |
| Strengths, standard errors and deviance with half-win ties | statsmodels binomial GLM without intercept (tolerance 1e-14), three random designs of 3 to 8 systems | 1e-8 |
| χ² tail for the fit test | SciPy `chi2.sf`, 30 cases | 1e-9 relative |
| Refusals and warnings | disconnected systems, never-losing and never-winning groups, tree designs (no fit test), sparse pairs, shared cases | exact messages |

The vignette prints only the first rows of its data. The per-pair totals were transcribed from Agresti's 1987 win table, and they reproduce all 12 printed numbers.

## Run

On [`examples/preference/`](../../examples/preference/README.md): four prompt versions, 60 requests, every pair judged once per request ([run.txt](run.txt), [preference-report.md](preference-report.md)).

| System | Strength vs prompt-v1 (95%) |
|---|---|
| prompt-v3 | +0.419 [+0.053, +0.785] |
| prompt-v2 | +0.359 [−0.006, +0.723] |
| prompt-v4 | −0.304 [−0.671, +0.063] |

- **No winner named.** v3 beats v1 on that pair alone (p = 0.025), but after Holm adjustment across six pairs p = 0.099.
- **One ranking fits:** p = 0.60.
- **Shared requests:** each version's answer appears in three judgments per request, so the report warns that the intervals may be too narrow.

## Review

The reviewer confirmed the fitting is correct:
- about 1,300 random and extreme designs agree with statsmodels to 2e-14;
- Newton's method converges even at 1-in-100,000 separation;
- the strong-connectivity check is right.

It found problems in what the report claimed, all fixed:
- **The fit test was miscalibrated.** It rejected a true single ranking 16% of the time with 3 judgments per pair, and was conservative with ties. It now runs only when every compared pair expects at least 5 of each outcome, and says when ties make it conservative.
- **"P(preferred to reference)" counted ties as half-wins.** It showed 60% for v3, which was preferred outright in 48% of judgments. The column is now "expected share (ties count half)".
- **A system named `tie` was silently miscounted.** The name is now reserved.
- **The shared-case warning missed the shipped example's design.** It now fires whenever a case holds several comparisons involving the same system.
- **The example README compared the estimate with a no-tie true value.** It now gives the tie-shrunk target, about +0.5.
- **Smaller fixes:**
  - far-tail p-values no longer print as 0;
  - non-convergence is an error;
  - the refusal names both the never-winning and never-losing groups;
  - warnings list at most 10 pairs;
  - a blank rater means unknown;
  - a poor fit is printed on the terminal;
  - the deviance is asserted.

Ticketed:
- Davidson ties;
- case-bootstrap intervals;
- an order (home-advantage) term;
- per-rater models.

## Limits

- Wald intervals assume independent judgments.
- Ties are counted as half-wins.
- The ranking shows what raters preferred, not what is correct.
