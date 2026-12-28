# Rung 5f evidence: item response theory (US-14, 2026-12-14)

**Claim:** For 0/1 items, such as pass/fail rubric checks, the platform fits a Rasch model and a two-parameter logistic (2PL) model by marginal maximum likelihood. It reports:
- each item's difficulty and discrimination, with standard errors;
- the likelihood-ratio test between the two models, with AIC and BIC;
- test information across the ability range;
- the reliability of the ability scores.

It flags weak, negative and out-of-range items, and it says which assumptions it does not test.

**State:** verified locally on Windows. Synthetic and published data only; Linux not exercised.

## Reference checks

**Rizopoulos (2006), *JSS* 17(5), LSAT data** (Bock and Lieberman 1970; 1,000 subjects, 5 items). The 32-pattern counts are transcribed from the paper's printed factor-score table.
- **Rasch fit:** all five difficulties, the common discrimination and every SE match the printed values to 1e-4. The log-likelihood −2466.938, AIC 4945.875 and BIC 4975.322 match.
- **2PL against Rasch:** the printed log-likelihood −2466.65, AIC 4953.31, BIC 5002.38, and the likelihood-ratio test of 0.57 on 4 df (p 0.967) match.
- **Scores:** all 30 printed empirical Bayes scores, their SEs and the expected counts match to 1e-3. Reliability matches a recomputation from that table.

**Independent oracles:**
- **2PL parameters:** match SciPy `optimize.minimize` on a NumPy marginal likelihood, to 1e-4 on the same 21-point rule. They are within 1e-2 of a 101-point rule, which bounds the quadrature error.
- **Gauss-Hermite rule:** matches `numpy.polynomial.hermite.hermgauss`.
- **Test information:** matches a NumPy computation to 1e-12.

**Simulation:**
- 2PL parameters are recovered from 3,000 subjects;
- data that fit the Rasch model are not over-rejected;
- a 30-item case is checked so that the fit cannot come out mirrored;
- ability scoring converges on steep items, checked against a grid search.

[checks.txt](checks.txt): 1,114 tests pass, 34 of them for this slice. ruff and pyright strict are clean.

Windows Application Control intermittently blocked the `pytest` and `pyright` launchers, so they were run as `uv run python -m pytest` and `uv run python -m pyright`.

## Run

On [`examples/irt/`](../../examples/irt/README.md): 500 synthetic answers on 10 rubric checks with known parameters ([run.txt](run.txt), [irt-report.md](irt-report.md)).
- **The 2PL fits better:** χ² 77.8 on 9 df, p 4e-13.
- **`polite-tone` is flagged** for low discrimination: 0.36, true value 0.2.
- **Recovery:** the other checks' discriminations and difficulties are close to their true values.

## Review

The reviewer confirmed:
- the LSAT match (within 5e-5);
- the analytic gradient (to about 1e-7 against finite differences);
- the BFGS update;
- the delta-method SE.

It found:
- **A mirrored fit.** The likelihood is the same for (a, c) and (−a, c). A large first BFGS step could land the Rasch fit on the mirror image, with a negative common discrimination and every difficulty's sign flipped, without warning. It happened in 2 of about 36 simulated datasets. Fixed: the first step is now bounded, and the fit is oriented so that slopes are positive. A regression test covers it.
- **Ability scoring diverged on steep items.** At a = 20 it returned θ = 60, which corrupted the reliability figure. Fixed with safeguarded Newton steps, and tested against a grid search.
- **Untested statistics.** Information, reliability and several warning paths had no tests. They are now checked.
- **A Rasch slope near zero gave difficulties in the millions.** The difficulties are now hidden, with a warning.
- **A failed 2PL fit was hidden by clamping the likelihood-ratio statistic at 0.** The test is now withheld when a fit failed, did not converge or is unstable.
- **The likelihood-ratio wording claimed more than the test shows.** It now says a single common discrimination fits worse.
- **DR-0025 overstated how exact the oracle is, and the test tolerances were looser than the DR claimed.** Both are corrected.
- **Smaller fixes:**
  - blank and excluded scores are now counted;
  - the "±" in a flag printed as an escape in the CLI;
  - one README ratio was wrong;
  - a lenient `zip`.

## Limits

- Binary items only.
- Unidimensionality and local independence are assumed, not tested.
- There is no item-fit statistic.
- The scale is fixed by the sample.
- Ticketed: S-X² item fit, dimensionality checks, score export, polytomous models, 3PL and linking.
