# Rung 5e evidence: differential item functioning (US-14, 2026-12-14)

**Claim:** For 0/1 items, such as pass/fail rubric checks, the platform finds items that behave differently for a focal group and a reference group whose outputs have the same total score. It does this with the Mantel-Haenszel common odds ratio, the ETS delta and its interval, a χ² test with Holm adjustment, and the ETS A/B/C categories. It reports DIF as a reason to look closer, not as proof of bias.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Reference checks

- **R documentation:** R's `mantelhaen.test` prints p = 0.047 for Cochran's penicillin and rabbits data (Agresti 1990). Reproduced; the data are transcribed into the test.
- **statsmodels `StratifiedTable`:** the common odds ratio, the Robins-Breslow-Greenland standard error and the corrected χ² match to 1e-10 or better, on the rabbits data and on 8 random sets of tables.
- **The uncorrected branch** (|O − E| < 0.5, where R applies no correction) matches statsmodels' uncorrected χ².
- **Simulation:**
  - under a Rasch model with no DIF, the test rejects at about the nominal 5% (between 2% and 8% over 480 tests);
  - planted DIF is found, with the right sign.
- **ETS category boundaries:** tested one by one.

[checks.txt](checks.txt): 1,080 tests pass, 49 of them for this slice. ruff and pyright strict are clean.

## Run

On [`examples/dif/`](../../examples/dif/README.md): 300 English and 300 Spanish support answers on 12 synthetic rubric checks, with `cites-policy` planted to be harder for Spanish ([run.txt](run.txt), [dif-report.md](dif-report.md)).
- `cites-policy` is C: Δ −2.29 [−3.25, −1.34], Holm-adjusted p 2.8e-05.
- `names-next-step` is B by its own test (p 0.02), but its Holm-adjusted p is 0.23. The report's notes and the README explain why such flags call for a look, not a conclusion.

## Review

The reviewer confirmed the estimator, the standard error, the χ², the sign convention and the ETS rule. It found:
- **An item that cannot be estimated could vanish.** If one group always passed an item at matched totals, the test could be overwhelming (p 6e-23) while the CLI said nothing and the report showed only a footnote. Such items are now listed in the summary and on stdout, with their direction.
- **The sparse-matching warning never fired.** Strata that were all 1s or all 0s counted as informative, which happens at every lowest and highest total. Now a stratum counts only when it has both a 1 and a 0.
- **The uniform-DIF limit was not shown in the report.** It is now a report note.
- **Valid score spellings were refused.** Spellings such as `1.00` and `+1` were refused, although the item scores reader accepts them. Scores are now parsed exactly, as item analysis does.
- **Subjects in the groups file with no scores were not counted.** They are now reported.
- **The example README called `concise` negligible.** It is A only because p = 0.056, so the README no longer calls it that.
- **The continuity correction differed from R** when |O − E| < 0.5. It now follows R.
- Plus a test assertion that could pass vacuously, and wording.

## Limits

- Binary items and two groups at a time.
- Uniform DIF only.
- The matching total includes every analysed item, with no purification.
- Ticketed:
  - IRT and IRT-based DIF;
  - logistic-regression (non-uniform) DIF;
  - polytomous items;
  - purification;
  - measurement invariance.
