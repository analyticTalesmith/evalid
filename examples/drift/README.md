# Example: has a hosted model drifted?

`evalid drift` charts scheduled runs of a fixed suite against a baseline period ([DR-0049](../../docs/decisions/DR-0049-drift-across-scheduled-runs.md)). Use it when a model behind an API can change without notice and you rerun the same suite on a schedule.

[`nightly.csv`](nightly.csv) is **synthetic**: 50 nightly pass rates of one suite, generated with a fixed seed. The pass rate sits near 0.83 with run-to-run noise, and from 2026-11-08 it drops to about 0.80, as if the provider had quietly updated the model.

Each row is one run: `run_at` in ISO 8601 **with a time zone** (`Z` or an offset), and `value`, the run's summary computed the same way every night.

```
uv run evalid drift --data examples/drift/nightly.csv --baseline-runs 30 --metric "pass rate" --output reports/drift.md
```

## What it finds

- **The baseline** is the first 30 nights, declared before looking at later runs. Its center is 0.830, and the run-to-run spread from its moving range is σ̂ = 0.0146, so the individuals limits are 0.786 to 0.874.
- **Both charts signal on 2026-11-12**, four nights after the shift began. The individuals (XmR) chart flags that night alone; the EWMA chart stays beyond its limit every night from then on, because the shift is sustained. A shift of two σ̂ is caught within days, not at once: single nights still fall inside the limits by chance.
- **The trend test misses the step after its correction** (Mann-Kendall p 0.089 with Hamed and Rao's correction for serial correlation; p 0.0019 without it). Mann-Kendall looks for any monotonic change, and a step down is one. But the correction first removes a straight-line trend, which leaves the step in the series, and then reads the step as serial correlation (rank autocorrelation at lags 1 to 4), widening the test's variance 3.3-fold. Here that costs power: the nightly noise is independent, and with the step removed the factor is 1.0. The report notes this whenever a chart signal comes with a large factor, and gives the uncorrected p next to it, which is too small only if the runs really are autocorrelated. For a sudden shift, trust the charts; the trend test is for slow drift.
- **The false-alarm rates are stated as run lengths:** if the limits were exact and the run summaries normal and independent, the individuals chart would raise a false alarm about once in 370 runs, and the EWMA chart (λ 0.2, width 3) after about 560 runs on average. The EWMA's smoothed values are correlated from run to run, so its 560 is a waiting time to the first false alarm, not a per-run rate. With limits estimated from 30 baseline runs, the real waiting time is spread widely and unevenly around these figures.

A point beyond a limit is a signal to check what changed around that date (the model version, the provider, the suite), not proof of a change.

## Why not binomial limits?

A pass rate's binomial standard error, √(p(1−p)/n), describes sampling new cases. Here every run uses the same cases, so run-to-run variation comes only from the model's nondeterminism and is usually far smaller. Binomial limits would be much wider and hide shifts like this one; the limits come from the baseline's moving range instead.

## In a scheduled job

`--alert-on below` exits 1 when the latest run is beyond a limit on that side. `--add-run` records tonight's run as one row, so you don't write the CSV by hand:

```
uv run evalid drift --data evals/nightly.csv --add-run out/nightly.json --metric pass_rate --baseline-runs 20 --alert-on below
```

- `--metric` is `pass_rate`, `score`, `latency` or `cost`. Keep one file per metric.
- Only the latest run can alert, and the trend test never does.
- The run can be a Promptfoo export, an Inspect log or JSONL. JSONL doesn't say when it ran, so add `--run-at`.
- Start a new series when you change the prompt, suite or model. Evalid refuses a changed one where the run records it ([what each format records](../../docs/decisions/DR-0058-drift-alerts.md#limits)).
- With `--alert-on`, one extreme run can't keep the EWMA chart beyond its limits afterwards, and a recorded pass rate's σ̂ is at least one case.

The [nightly workflow](../ci/README.md#watch-for-drift-every-night) does this on GitHub ([DR-0058](../../docs/decisions/DR-0058-drift-alerts.md)).

## Options

- `--ewma-lambda` (default 0.2, from 0.01 to 1): smaller values remember longer and catch smaller shifts, more slowly.
- `--ewma-width` (default 3, at most 6): wider limits mean fewer false alarms and slower detection. The report states the resulting run length.
- At least 8 baseline runs are required; fewer than 20 gets a warning.
