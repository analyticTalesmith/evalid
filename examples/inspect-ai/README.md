# Example: Inspect AI logs as input

Real [Inspect AI](https://inspect.aisi.org.uk/) logs, read without installing Inspect ([DR-0047](../../docs/decisions/DR-0047-jsonl-and-inspect-inputs.md)). They were made with Inspect 0.3.298 and its offline mock model from [`task.py`](task.py): twelve cases scored by two scorers, `match` (C or I) and `length_ratio` (a number). In `v2` one sample stops on a planned error. The local home path in that sample's traceback was redacted and the event detail evalid doesn't read was removed.

| File | What it is |
|---|---|
| `logs/v1.eval`, `logs/v2.eval` | Inspect's default archive format, Zstandard-compressed (readable on Python 3.14+) |
| `logs/v1.json`, `logs/v2.json` | The same runs as JSON logs (readable on any supported Python) |
| `logs/epochs-v1.json` | `v1` run for two epochs |

To make your own: `inspect eval task.py@v1 --model mockllm/model` (add `--log-format json` for JSON logs).

## Compare pass rates

The logs have two scorers, so name the one to read:

```
uv run evalid compare --baseline examples/inspect-ai/logs/v1.eval --candidate examples/inspect-ai/logs/v2.eval --scorer match --output reports/inspect-compare.md
```

- The baseline passes 8 of 12 and the candidate 10 of 11, with one error. Those are the accuracies Inspect itself reports in the logs (0.667 and 0.909); a test checks they agree.
- The errored sample is left out of the pairs, which leaves 11.
- Difference +18.2 points, 95% interval [−12.9, +47.2]; exact McNemar p 0.5 on 2 discordant cases. **Inconclusive:** 11 cases are too few to tell.

Without `--scorer` the command stops and lists the scorers. With `--scorer length_ratio` it stops too: a ratio such as 0.83 has no pass or fail meaning, so it points to `means`.

## Compare a graded score

```
uv run evalid means --baseline examples/inspect-ai/logs/v1.json --candidate examples/inspect-ai/logs/v2.json --metric score --scorer length_ratio --output reports/inspect-means.md
```

11 pairs; candidate − baseline = 0.105, 95% interval [−0.052, 0.261], paired t-test p 0.167. The report warns that the scores are skewed.

## Several epochs

Each epoch is one run of a case, so a multi-epoch log is a repeated-runs design:

```
uv run evalid compare --baseline examples/inspect-ai/logs/epochs-v1.json --candidate examples/inspect-ai/logs/epochs-v1.json --scorer match --repeated --output reports/inspect-epochs.md
```

It reads 24 runs of 12 cases and gives no verdict: a repeated-run verdict needs at least 20 cases.

## What is read

Only each sample's `id`, `epoch`, `scores` and `error`, and the log's status, task and model. From a `.eval` archive evalid opens `header.json` and `summaries.json` only, never the sample files with the full inputs and outputs. (The summaries hold shortened inputs and the scorers' answers too; evalid doesn't read those fields.) Logs that didn't finish (`started`, `cancelled`, `error`) are refused. A sample that hit a token or time limit keeps the score Inspect gave it, as in Inspect's own metrics; an errored sample is left out of the pairs.
