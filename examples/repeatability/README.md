# Example: how much does one configuration vary between runs?

`evalid repeatability` measures the run-to-run noise of one fixed configuration ([DR-0048](../../docs/decisions/DR-0048-run-to-run-repeatability.md)). The data here is real: the [getting-started](../getting-started/README.md) ticket router, prompt v1, on the local model phi4-mini at **temperature 0.8 with no fixed seed**, as a production model is usually called. Each of the 60 cases ran 5 times ([`promptfooconfig.yaml`](promptfooconfig.yaml)):

```powershell
npx --no-install promptfoo eval --no-share --no-write --no-cache --repeat 5 -c examples/repeatability/promptfooconfig.yaml -o examples/repeatability/my-runs.json
```

(Set Promptfoo's telemetry variables first, as in the getting-started walkthrough. The committed `runs.json` has the local folder path removed.)

## Pass or fail

```
uv run evalid repeatability --run examples/repeatability/runs.json --output reports/repeatability.md
```

- **Only 28 of 60 cases (47%, 95% interval 35% to 59%) gave the same outcome in all 5 runs.** The other 32 passed in some runs and failed in others. ticket-03, for example, passed 3 times and failed twice.
- Fleiss' κ across runs is 0.42 (95% interval 0.26 to 0.57): agreement well above chance, far from repeatable.
- So at this temperature, a single run of this prompt passes or fails many cases by chance. A case that flips between two versions run once each says nothing about the change. Compare pass rates over repeated runs with `evalid compare --repeated`, or lower the temperature.

## Latency, and a warm-up effect

```
uv run evalid repeatability --run examples/repeatability/runs.json --metric latency --target-se 50 --output reports/repeatability-latency.md
```

The headline numbers look precise: a run-to-run SD of 547 ms (95% interval 502 to 601), and 120 runs per case to pin a case's mean latency to a standard error of 50 ms. **They are wrong, and Evalid warns why:** one case, ticket-01, holds over 99% of the run-to-run variation.

- Its first four runs took about 9.5 seconds each, while the local model was loading; its fifth took 57 ms. Every other case took tens of milliseconds every time.
- The SD, the repeatability coefficient and the runs-needed figure all assume the same spread in every case, which one warm-up case breaks. Without ticket-01, the run-to-run SD is about 3 ms and the coefficient about 8 ms.
- So warm a local model up before timing it, or drop the first run. The pass-or-fail outcomes above are unaffected: warm-up changes how long a run takes, not what the model says.

The report also counts the pairs of runs that actually differ by less than the coefficient (596 of 600 here). That count doesn't depend on any distribution, so it's a check on the coefficient itself.

## A pass/fail score is not a number

`--metric score` on this file gets a warning: Promptfoo's scores here are only 0 or 1, so run-to-run differences are far from normal and the coefficient misstates them (only 75% of pairs fall inside its "95%"). Use the outcome view above for pass or fail.

## Other inputs

- A JSONL file that repeats each `case_id` once per run, or an Inspect log with several epochs (`--scorer` if it has several scorers), works the same way.
- A CSV with `case_id` and `value` takes `--scale nominal` for labels or `--scale numeric` for numbers.
