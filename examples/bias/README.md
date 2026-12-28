# Judge bias probes example (rung 4b, DR-0019)

These files are synthetic, made by `generate.py` with seed 20261219. No model was called. The simulated judge `judge-x` has three biases built in and one left out. The generator's docstring gives the exact settings:
- **Position:** when it can't tell two candidates apart, it picks whichever is shown first 75% of the time.
- **Verbosity:** padding adds about 0.4 points on a 1–5 scale.
- **Central tendency and leniency:** it pulls scores towards 3 and is slightly lenient.
- **Self-preference:** not built in. Its own model's outputs (`model-x`) get the same treatment as the others, and every source is equally good. That matters because a judge that compresses the scale can fake or hide a self-preference gap when the sources differ in quality; the report explains how.

Make your own probe cases the same way: run your judge on both orders of each pair, or on each answer as written and padded, then export one rating per case. For self-preference and central tendency you also need human (or adjudicated) scores on the same cases.

```powershell
uv run evalid bias position --ratings examples/bias/position-ratings.csv --cases examples/bias/position-cases.csv --judge judge-x
```

```powershell
uv run evalid bias verbosity --ratings examples/bias/verbosity-ratings.csv --cases examples/bias/verbosity-cases.csv --judge judge-x --original original --padded padded
```

```powershell
uv run evalid bias self-preference --ratings examples/bias/scores.csv --cases examples/bias/sources.csv --judge judge-x --reference human --own-source model-x
```

```powershell
uv run evalid bias central-tendency --ratings examples/bias/scores.csv --judge judge-x --reference human --scale-min 1 --scale-max 5
```

| Probe | Result (95%) | Reading |
|---|---|---|
| Position | 42 of 80 pairs consistent (52.5% [41.7%, 63.1%]). Of the 28 pairs whose verdict followed the slot, 89.3% [71.8%, 97.7%] favoured the first slot (sign test p = 0.00003). | First-slot lean detected |
| Verbosity | Padded scored higher on 19 items, the same on 37 and lower on 4. Mean shift +0.27 [+0.09, +0.44] points. | Length effect detected |
| Self-preference | Own gap minus other gap: +0.29 [−0.05, +0.63] points. | Not detected at this sample size |
| Central tendency | SD ratio judge/human 0.66 [0.57, 0.77]. Mean shift +0.28 [+0.13, +0.44] points. | Compression and leniency detected |

The probes found the three built-in biases and nothing for the missing one. The true self-preference here is exactly zero, yet the estimate is +0.29 and the interval reaches +0.63 points. That is the noise of 40 own-source outputs, not evidence either way.
