# DR 0049: Drift across scheduled runs

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** US-46, the second half of the 1.0 gap "does it still hold?" ([evalid.md](../product/evalid.md), section 3).

## The question

A fixed suite runs on a schedule against a hosted model that can change without notice. Has its behavior shifted or started to trend, compared with a baseline period? The report should catch a shift soon after it starts without raising false alarms on ordinary noise, and it should say how often its charts raise false alarms. It doesn't compare two declared versions, so it gives no verdict (DR-0044: `null`).

## Decision

```
evalid drift --data SERIES.csv --baseline-runs N [--metric NAME]
             [--ewma-lambda 0.2] [--ewma-width 3] [--confidence 0.95]
             [--output reports/drift.md]
```

### Input

A CSV with `run_at` and `value`, one row per scheduled run. `value` is that run's summary, such as a pass rate or a mean score, computed the same way every time.
- `run_at` is ISO 8601 and must carry a UTC offset or `Z`. A time without a zone is refused, because times compared across a daylight-saving change or across machines would be wrong.
- Rows are sorted by time. Two rows at the same time are refused.
- `--baseline-runs N` names the first *N* runs as the baseline period. It is declared, never guessed: a baseline chosen after looking at the series would make the limits fit the change.

**Refused:**
- fewer than 8 baseline runs (the moving range can't be estimated);
- no run after the baseline;
- a baseline whose values never change. With no noise to estimate, any change would be an alarm; use `evalid compare` on the two runs instead.
- values so large that the limits aren't finite, a confidence level outside 0 to 1, and a value written with digit separators (`1_0`).

### Individuals chart (XmR)

- **Center:** the baseline mean.
- **Spread:** σ̂ = MR̄ / 1.128, where MR̄ is the mean absolute difference between consecutive baseline runs and 1.128 is *d*₂ for ranges of two.
- **Limits:** center ± 3σ̂ (= ± 2.66 MR̄).

The limits come from the moving range, **not from the binomial formula** √(p(1−p)/n). Every run uses the same cases, so the run-to-run spread of a pass rate is not binomial: it comes from the model's nondeterminism on a fixed set, and is usually far smaller. Binomial limits would hide real shifts.

A run after the baseline beyond a limit is named with its date. A baseline run beyond its own limits is named in a warning, because the baseline wasn't stable and its limits may be too wide. The report never calls a single point beyond a limit a confirmed change; it calls it a signal to check.

### EWMA chart

*z*₀ = center and *z*ᵢ = λ·*x*ᵢ + (1 − λ)·*z*ᵢ₋₁ over the whole series in time order. Limits are center ± *L*·σ̂·√(λ/(2 − λ)·(1 − (1 − λ)²ⁱ)), the exact time-varying form, using the same σ̂ as the XmR chart. λ (default 0.2) and *L* (default 3) are stated in the report. Runs after the baseline whose *z* crosses a limit are named. The EWMA catches small sustained shifts that the XmR chart misses.

### False-alarm rate (average run length)

The report states each chart's in-control average run length (ARL₀): the expected number of runs before a false alarm when nothing has changed, the limits are exact, and the run summaries are normal and independent. Pass rates near 0 or 1, or from few cases, are skewed and discrete, which moves the real figure.
- **XmR:** 1 / P(|Z| > 3) = 370.4.
- **EWMA:** computed for the chosen λ and *L* by Brook and Evans's (1972) Markov-chain method (201 states), with the steady-state limits, as Lucas and Saccucci and Montgomery tabulate it. The chart itself uses the time-varying limits, which make the real figure a little shorter, more so for small λ (about 4% at λ 0.05), and the report's label says so. To keep the chain accurate, λ is limited to 0.01 to 1 and *L* to at most 6, and a run length above 1,000,000 is shown as "more than 1,000,000 runs".

The report also gives the number of baseline runs, with a note that estimated limits spread the actual run length widely and unevenly around the stated one: with few baseline runs, false alarms can be much more or much less frequent (Jensen et al. 2006). Below 20 baseline runs this is a warning.

### Trend test

Mann-Kendall's test over the whole series in time order. Its variance is corrected for ties and then, by Hamed and Rao (1998), for serial correlation:
1. Detrend the series by Sen's slope per run.
2. Rank the detrended values.
3. Keep the rank autocorrelations at lags 1 to *n* − 1 that are significant at 5% (|*r*ₖ| > 1.96/√*n*).
4. Inflate the variance by *n*/*n*\* = 1 + 2/(*n*(*n* − 1)(*n* − 2))·Σ(*n* − *k*)(*n* − *k* − 1)(*n* − *k* − 2)·*r*ₖ.

The report gives *S*, the corrected *z* and two-sided p-value, the correction factor, and **Sen's slope per day** (the median of the pairwise slopes, using the actual times). If the correction factor is not positive, no corrected p-value is given, and the report says the test could not be run (not that no trend was found). The uncorrected p is also kept.

**A step reads as serial correlation.** Detrending by a straight line leaves a level shift in the residuals, whose rank autocorrelation then inflates the variance, so the correction costs power against a step. When a chart signals and the factor exceeds 1.5, a note says the factor may reflect the shift and gives the uncorrected p, which is too small only if the runs really are autocorrelated. The example shows this: a two-σ̂ step gives factor 3.3 and p 0.089 corrected, 0.0019 uncorrected. All lags 1 to *n* − 1 are tested at 5%, as in the paper, which makes a spurious significant lag (and a non-positive factor) more likely in long series; pyMannKendall's option to limit the lags is not offered. Below 10 runs, the normal approximation is weak, and that is a warning.

### Report and output

A Markdown report:
- the plain-language reading: whether any run after the baseline is beyond a limit, and whether a trend was detected;
- a table of every run, with its value, its EWMA, and whether it is beyond the XmR or EWMA limits;
- the trend test, the run lengths, notes and warnings.

`--json` follows DR-0044 with verdict `null`.

## Reason

US-46 names these methods. The moving-range limits fit the actual design, a fixed suite rerun over time. The two charts cover large sudden shifts (XmR) and small sustained ones (EWMA). Stating the ARL₀ makes the false-alarm rate a known, chosen quantity. The Hamed-Rao correction keeps the trend test honest when consecutive runs are correlated, as they are when a model drifts slowly.

## Alternatives

- **Binomial p-chart limits.** Rejected for the reason above: the cases are fixed, so the binomial model of run-to-run variation is wrong.
- **CUSUM instead of EWMA.** Equivalent in power for small shifts; EWMA is what US-46 names, and its smoothed value is easier to read on a chart. Deferred.
- **Western Electric run rules** (for example 8 points on one side). They raise the false-alarm rate in ways the single ARL₀ no longer describes. Deferred; the ARL stated is for the 3σ point rule only.
- **The moving-range chart beside the individuals chart.** Deferred: it watches the spread rather than the level.
- **Choosing the baseline automatically** (for example, the longest stable stretch). Rejected: a baseline chosen after looking makes the limits fit the data.
- **Reading the per-run summaries from run files.** Deferred: a CSV keeps the summary explicit and works with any tool. A builder from run files (pass rate per file, with its timestamp) is ticketed.

## Evidence

Tests check:
- the XmR constants against the published values (*d*₂ = 1.128; 3/*d*₂ = 2.66);
- the EWMA ARL₀ against Lucas and Saccucci's (1990) table of settings with ARL₀ ≈ 500 (λ 0.05, 0.10, 0.20, 0.25, 0.40 with *L* 2.615, 2.814, 2.962, 2.998, 3.054), as reprinted in Montgomery's *Introduction to Statistical Quality Control*;
- the Shewhart ARL₀ of 370.4;
- Mann-Kendall's *S* against SciPy's Kendall τ, and Sen's slope against SciPy's `theilslopes`;
- the rank autocorrelations against statsmodels' `acf`.

The Hamed-Rao correction as a whole is checked against an independent transcription of its formula in the test oracles, since no published worked example was at hand. That is the weakest check here, and is named as such.

## Revisit when

Users ask for run rules or CUSUM; a run-file builder is wanted; or a published Hamed-Rao worked example (or R's `modifiedmk`) becomes available to check against.

## Amendment (2026-12-22): pinned to pyMannKendall

- **The trend test is now checked against pyMannKendall 1.4.3** (Hussain and Mahmud 2019, MIT license), added as a test-only dependency with the maintainer's approval; it needs only NumPy and SciPy, which were already test oracles. Sixty generated series (10 to 60 runs, autocorrelation from -0.6 to 0.9, with and without trend, some with tied values, some where the corrected variance is not positive) must give the same S, tie-corrected variance, Hamed-Rao corrected variance, two-sided p and Sen's slope. Evalid agrees to about 1e-15; where pyMannKendall's corrected variance is negative it returns nan and Evalid returns no p-value.
- **Breaking the continuity correction fails 56 of the 60 cases,** so the comparison detects a real error.
- The earlier oracle, a transcription of the paper written alongside Evalid's code, stays as a second check.

## Amendment (2026-12-25): alerts, and series built from runs

[DR-0058](DR-0058-drift-alerts.md) adds `--alert-on`, which exits 1 on a signal in the latest run, and `--add-run`, which records runs in the series. It replaces the run-file builder ticketed here. A baseline whose values never change is still refused, except with `--alert-on`.
