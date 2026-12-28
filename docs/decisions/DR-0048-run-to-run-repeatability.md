# DR 0048: Run-to-run repeatability of one configuration

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** US-45, the first half of the 1.0 gap "does it still hold?" ([evalid.md](../product/evalid.md), section 3). It adds the one-way design that DR-0018 left ticketed.

## The question

One fixed configuration (same prompt, model, settings and cases) is run several times. Model calls are not deterministic, so the outcomes vary. The report says how much they vary, which cases are unstable, and how much of an observed change between two versions could be run-to-run noise. It compares nothing, so it gives no verdict (DR-0044: `null`).

## Decision

```
evalid repeatability --run FILE [--metric outcome|score|latency|cost] [--scorer NAME]
evalid repeatability --data FILE.csv --scale nominal|numeric [--metric NAME]
                     [--target-se SIZE] [--confidence 0.95]
                     [--bootstrap-iterations 10000] [--seed 0] [--output reports/repeatability.md]
```

### Input

- **`--run`:** one run file with repeated runs of its cases, in any format DR-0047 reads: a Promptfoo export made with `--repeat`, a JSONL file whose `case_id`s repeat, or an Inspect log with several epochs. `--metric outcome` (the default) reads pass, fail or error per run; `score`, `latency` and `cost` read that number (Inspect logs give only `score`, as in DR-0047).
- **`--data`:** a CSV with `case_id` and `value`, one row per run. `--scale nominal` treats the value as a label (a class, a verdict word); `--scale numeric` as a number. The scale is declared, never guessed.
- Runs are treated as **exchangeable within a case**: run 2 of one case has nothing to do with run 2 of another. So there is no run or rater column, and the one-way model is the right one (Shrout and Fleiss 1979, case 1), not the two-way models of DR-0018.

**Refused, each with what to do instead:** every case has one run ("repeatability needs repeated runs of the same cases: run the suite with `--repeat`, epochs or a repeated `case_id`"); fewer than 2 cases with 2 or more runs; for a nominal outcome, cases with different numbers of runs (the counts are listed), because Fleiss' κ needs the same number of runs per case.

### Nominal outcomes (pass, fail, error, or labels)

An **error is an outcome** here, not a missing value. A case that passes twice and errors once is unstable, and dropping the error would hide that. The report counts the errors.

1. **Share of cases whose runs all agree**, with a Wilson interval (the pass-rate interval of DR-0001), stated together with the number of runs per case *r*. The share can only fall as *r* grows, so it is never quoted without *r*.
2. **Fleiss' κ across runs** (Fleiss 1971), with the runs of a case as its ratings. Interval: case bootstrap, percentile, seeded (10,000 resamples, seed 0), as for Krippendorff's α in DR-0014. Fleiss' large-sample standard error holds only under κ = 0, so it doesn't give an interval around the estimate. Resamples where κ is undefined (every run in one category) are counted and reported.
   - When one category holds more than 90% of all runs, a note says κ falls at extreme base rates even when agreement is high (Feinstein and Cicchetti 1990), and that the agreement share is the measure to read.
   - When every run of every case gives one outcome, κ is undefined and is reported as such, with the share at 100%.
3. **Unstable cases:** each case whose runs disagree, by ID, with its count per outcome (for example `pass 3, fail 2`). Never prompt or output text.

### Numeric outcomes (a score, latency, cost or a CSV value)

A run that errored has no value and is left out, and the count is reported, so cases can have different numbers of runs. Cases with one value still count toward the spread between cases. The analysis is a one-way random-effects ANOVA. With *a* cases, *N* values and *n*ᵢ runs of case *i*:

- **Within-case standard deviation** *s*w = √MSW, with *N* − *a* degrees of freedom. This is the absolute size of the run-to-run noise, in the metric's units. Its interval comes from the χ² distribution: √(df·MSW / χ²₁₋α/₂) to √(df·MSW / χ²α/₂).
- **ICC(1)** = (MSB − MSW) / (MSB + (*n*₀ − 1)·MSW). Here *n*₀ = (*N* − Σ*n*ᵢ²/*N*) / (*a* − 1) is Searle's average group size, which is *r* when every case has *r* runs. Interval: Shrout and Fleiss's F interval with *n*₀ in place of *k*. With unequal runs that substitution is an approximation whose coverage worsens as the imbalance grows (Donner 1986), and the report says so; Thomas and Hultquist's (1978) interval for unbalanced data is ticketed. With equal runs this is exactly DR-0018's ICC(1,1), and a test holds the two equal.
  - A note says ICC(1) depends on how much the cases in this suite differ from each other, so it can't be compared across suites. *s*w can.
- **Repeatability coefficient** = 1.96·√2·*s*w ≈ 2.77·*s*w (Bland and Altman 1996): 95% of differences between two runs of the same case are expected within this size. Its interval scales from *s*w's. That 95% assumes run-to-run differences are roughly normal with the same spread in every case, so the report also counts the pairs of runs that actually differ by less than the coefficient, a check that assumes nothing.
- **Runs per case needed** (with `--target-se SIZE`): the standard error of one case's mean over *r* runs is *s*w/√*r*, so *r* = ⌈(*s*w/SIZE)²⌉. It is also given at the upper bound of *s*w's interval, because planning on the point estimate under-plans half the time.

When MSW is 0 (every case's runs identical), *s*w is 0 and the report says the metric did not vary between runs. ICC(1) is 1 if the cases differ, and undefined if they don't. Zero is decided exactly (every case constant, or every case mean equal), not by a tolerance, so float rounding is never reported as variance and real variance is never discarded.

Two warnings guard the equal-spread assumption:
- **A two-valued metric** (a 0/1 score) gets a warning pointing to the outcome scale, because its differences are far from normal.
- **One case holding more than half the within-case sum of squares**, with at least 5 repeated cases, gets a warning naming it: a warm-up, caching or timeout effect on one case breaks the shared *s*w. The example's latency data shows this: the local model loading made one case 9.5 s on four runs.

Values beyond ±10¹⁵⁰ are refused (their squares overflow).

### Report and output

A Markdown report in the shape of the other reports: what was measured, the numbers with intervals, notes, unstable cases, and what the result does not mean ("this is the noise of this configuration on these cases; a different model or prompt can be more or less stable"). `--json` follows DR-0044, with verdict `null`.

## Reason

US-45 names these measures. A builder needs the absolute size of the noise (*s*w and the repeatability coefficient) to tell whether a change between two versions is bigger than one configuration's run-to-run spread. A relative index alone (κ or ICC) can't answer that. Counting errors as outcomes keeps flaky infrastructure from looking stable.

## Alternatives

- **Treat runs as raters and reuse the two-way ICC of DR-0018.** Rejected: run 2 of one case has nothing in common with run 2 of another, so a "run" effect is meaningless and the two-way forms would split noise into a fake column effect.
- **Drop errored runs for nominal outcomes.** Rejected: an error is the least repeatable outcome there is.
- **Fleiss, Nee and Landis (1979) standard error for κ's interval.** Rejected: it is derived under κ = 0, so it fits a test of no agreement, not an interval around a nonzero κ.
- **Gwet's AC1 instead of κ, because it doesn't fall at extreme base rates.** Deferred: κ is what US-45 asks for and what readers know. The agreement share carries the extreme-rate case, and the note points to it.
- **Allow unequal runs per case for κ (Fleiss and Cuzick 1979 for binary outcomes).** Deferred: it covers two categories only. Equal runs is the common case for `--repeat` and epochs.

## Evidence

Tests check the statistics against references:
- **Fleiss' κ** against the standard worked example of Fleiss's formula (10 subjects, 14 raters, 5 categories, κ = 0.210) and against `statsmodels.stats.inter_rater.fleiss_kappa` on generated tables.
- **ICC(1) with equal runs** against DR-0018's psych-checked ICC(1,1).
- **The one-way mean squares** against an independent NumPy computation with unequal runs.
- **The χ² interval for *s*w** against SciPy.
- **The Wilson interval:** equal to the existing implementation.
- **The κ bootstrap** against an independent resample loop that draws the same cases and computes each resample's κ with statsmodels.

## Revisit when

Users repeat runs unevenly for nominal outcomes, or ask for an agreement coefficient that doesn't fall at extreme rates (AC1). Or when a sequence effect appears (run order matters, for example caching or rate limits), which would break exchangeability.

## Amendment (2026-12-22): options that don't apply

- **`--bootstrap-iterations` and `--seed` are refused for numeric values,** as `--target-se` is refused for pass/fail and nominal outcomes. They set the bootstrap for the kappa interval, and numeric values use closed-form intervals, so they were silently ignored. Their defaults (10,000 and 0) are unchanged for outcomes.
