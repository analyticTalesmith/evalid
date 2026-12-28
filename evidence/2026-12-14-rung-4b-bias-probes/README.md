# Rung 4b evidence: judge bias probes (2026-12-14)

**Claim:** A builder who has run their judge on probe cases can measure four known judge biases from the exported verdicts: position, verbosity, self-preference and central tendency (with leniency). Each probe reports an effect size, an interval and an exact or t test. It states whether an effect was detected at this sample size, and never calls the judge biased or unbiased. The platform makes no model calls.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 792 tests pass, 96 of them for this slice; ruff and pyright strict are clean.

| Check | Reference | Tolerance |
|---|---|---|
| Paired t: statistic, df, p, interval | R `t.test` on `datasets::sleep`, printed output: t = −4.0621, df 9, p = 0.002833, [−2.4598858, −0.7001142] | printed digits |
| Welch t | same data: t = −1.8608, df 17.776, p = 0.07939, [−3.3654832, 0.2054832] | printed digits |
| t tests at 80%, 90%, 99% | SciPy `ttest_rel`, `ttest_ind` | 1e-7 |
| t quantile and p-value | SciPy `t.ppf`, `t.cdf`, 36 + 4 cases including df 1 and tails of 0.0005 | 1e-7 relative |
| Pitman-Morgan test | SciPy `pearsonr` on X + Y and X − Y (the test's definition) | 1e-7 |
| Pitman-Morgan interval | p-value exactly 1 − confidence at both bounds; coverage 93–97% in 800 simulated samples of 20 | 1e-6; Monte Carlo |
| Clopper-Pearson slot share | statsmodels exact (beta) interval; agrees with the exact sign test for every count up to 79 pairs | 1e-9; exhaustive |
| Robustness | 5,000 random small designs: no crash, every interval contains its estimate | property |

## Run

On [`examples/bias/`](../../examples/bias/README.md), where a simulated judge has position, verbosity and central-tendency biases built in and no self-preference ([run.txt](run.txt)):

| Probe | Result (95%) | Report |
|---|---|---|
| Position | 42 of 80 pairs consistent. 25 of the 28 pairs whose verdict followed the slot favoured the first slot: 89.3% [71.8%, 97.7%], p = 0.00003. | [position.md](position.md) |
| Verbosity | Padding raised 19 items and lowered 4. Mean shift +0.27 [+0.09, +0.44] points. | [verbosity.md](verbosity.md) |
| Self-preference | +0.29 [−0.05, +0.63] points: not detected. The true value is 0. | [self-preference.md](self-preference.md) |
| Central tendency | SD ratio 0.66 [0.57, 0.77]; mean shift +0.28 [+0.13, +0.44] points. | [central-tendency.md](central-tendency.md) |

## Review

The fresh-eyes reviewer re-derived the Pitman-Morgan interval and confirmed it correct. It found these problems, all fixed:
- **False compression result:** when judge and reference scores lay on an exact straight line (including `--judge X --reference X`), the report said "compression detected" with p = 0. Nearby inputs crashed with a ZeroDivisionError (49 of 20,000 random draws). Such data are now refused with the reason.
- **Self-contradicting position report:** the slot reading used a Wilson interval, which could say "lean detected" next to a sign test p of 0.125. It now uses the exact Clopper-Pearson interval, which always agrees with the test.
- **Pairs with a tie in one order were discarded.** They are now counted as leaning first or second, tie-both-times pairs are shown, and the categories are described as adapted from Zheng et al.
- **Self-preference wording overclaimed** that comparing gaps removes quality differences. The compression confound was also stated in the wrong direction. Both are corrected.
- **The shipped example had a true self-preference gap of −0.12,** because its sources differed in quality, while the README said none was built in. The sources are now equally good.
- **Inconsistent case counting:** ratings missing from the case facts were ignored silently in some probes and counted as dropped in others. They are now reported the same way everywhere.
- **Scale check:** the declared-scale check now covers every rating, not only shared cases.
- **CLI:** options are now trimmed, and judge = reference is refused.
- **Report wording:** a clearer note explains when verbosity uses pass rates, and intervals now carry a sign.
- **Tests:** added tests for every point above.

Ticketed:
- self-preference by regression on the reference score (ANCOVA), and paired by prompt;
- a Pitman-Morgan cross-check against R;
- repeated judgments per case.

## Limits

- One judgment per case: run-to-run noise is part of each probe.
- Making probe cases (order swaps, content-free padding) is the builder's job; the tool cannot check that padding adds no information.
- The probes are separate analyses, not adjusted for each other.
