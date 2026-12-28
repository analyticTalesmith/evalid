# Evidence: Cramér's V's interval at 1 − 2α, labelled as one-sided bounds (2026-12-15)

**Claim:** Cramér's V's interval is now two-sided at 1 − 2α (90% at the default level), so each end is a one-sided 95% bound and the lower end is above 0 exactly when the one-tailed χ² test detects a difference ([DR-0028 amendment](../../docs/decisions/DR-0028-independent-categorical-comparison.md)). The `categorical` and `anova` reports explain the level in one shared sentence for V and η².

**State:** verified locally on Windows.

## Why

The owner asked whether 95% is the norm. The standard consulted (Steiger 2004; the R package effectsize's one-sided default for `cramers_v` and `eta_squared`; the 90% interval for RMSEA; equivalence testing) matches the interval's tails to the test's: an effect size with a floor of 0 is tested one-tailed, so a two-sided 95% interval contradicts the test when p is between 0.025 and 0.05.

## Checks

[checks.txt](checks.txt): the full suite, ruff and pyright strict.
- `scipy.stats.ncx2` inverted at 0.90 matches the interval to 1e-6 (`test_chi_square_matches_scipy_and_statsmodels`).
- A sweep of 40 tables, including several with p between 0.025 and 0.05, confirms the lower end is above 0 exactly when the χ² test rejects (`test_v_interval_agrees_with_the_chi_square_test`).
- The χ² p of 0.040 that previously sat beside an interval starting at 0 now gets its interval quoted, 90% from above 0.
- The exact test can still disagree (table [[0, 2], [5, 1]]: exact p 0.107, V's lower end 0.38); the reading then leaves the interval out.
- A confidence level of 0.4 is refused (exit 2).

## Run

[run.txt](run.txt). Reports:
- **[categorical.md](categorical.md):** V 0.116, 90% interval [0.080, 0.163]; previously [0.075, 0.172] at 95%.
- **[categorical-pilot.md](categorical-pilot.md):** V 0, interval [0, 0.354]; the upper end is the method's floor, and the CLI and report say so rather than calling it a bound.
- **[anova.md](anova.md):** η² 0.19, 90% interval [0.08, 0.29], now with the same explanation of the level.
