# Rung 2a evidence: counterfactual pairs, US-42 (2026-12-13)

**Claim:** A builder can run the same cases with only one attribute changed and see, per variant, whether outcomes differ from a declared reference, with intervals and multiplicity control, and without the tool ever claiming the system is fair.
**State:** verified locally on Windows (Python 3.14.7). Synthetic data only. Linux not exercised.

## Checks

[checks.txt](checks.txt): 254 tests pass; ruff and pyright strict clean.

| US-42 scenario | Evidence |
|---|---|
| Compare variants of the same case | Per variant: flip counts each way, flip rate with Wilson interval, Newcombe difference interval, exact McNemar, Holm-adjusted p; attribute and "only this perturbation" stated (`test_counterfactual.py`, `test_fairness_cli.py`) |
| Avoid overclaiming from a null result | "Not detected ... not evidence", largest consistent flip rate and differences shown; banned-phrase test (fair, unbiased, no bias, treated equally) |

Reference checks: Holm against statsmodels `multipletests` (1e-12); Wilson, McNemar and Newcombe against their existing oracles inside the counterfactual analysis. Tolerances are listed in [statistical-methods.md](../../docs/statistical-methods.md#reference-checks-dr-0006).

## Demonstration

[fairness-run.txt](fairness-run.txt) and [name-swap-report.md](name-swap-report.md): 80 synthetic base cases, attribute `customer_name`, reference `name-a`, margin 5 points.

- `name-c` (deliberately broken): 17 one-way flips, Holm-adjusted p = 3e-5, interval -30.4 to -11.8 points: **beyond margin**.
- `name-b` (3 flips each way, noise): **not detected**, but differences from -6.9 to +6.9 points remain consistent, so 80 pairs cannot confirm the 5-point margin: **inconclusive**. The report says this instead of calling `name-b` fine.

## Review

A fresh-eyes reviewer found 10 issues; the main one was a variant whose result contradicted itself ("not detected" beside an interval excluding zero and "beyond margin"). Fixed by stating the disagreement; whether to adjust intervals across variants is an open question for US-43. See the [AI review log](../ai-review-log.md).

## Limits

- Single run per variant: flip rates include run-to-run noise and bound attribute-caused flips from above.
- The tool trusts the export's labels that variants differ only in the attribute.
- No fairness gate yet; results are reported, not gated.
