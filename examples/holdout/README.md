# Sealed holdout and attempt counting

When an AI agent tunes a prompt, skill or workflow against your eval suite, it can try many variants on the same cases and keep the best. The best of many tries overstates its improvement: part of it is luck that happens to fit those cases. A **holdout** fixes this. Split the cases once, let the agent tune on the development cases only, and take the verdict from cases it never tuned on ([DR-0052](../../docs/decisions/DR-0052-sealed-holdout-and-attempt-counting.md), US-71).

This example uses the getting-started router's two prompt versions on a local model (`examples/getting-started/`).

## 1. Split once (you, not the agent)

```
uv run evalid holdout split --run examples/getting-started/results-v1.json --fraction 0.5 --seed 2026 --max-verdicts 2 --confidence 0.95 --margin 0.05 --manifest evals/holdout.json
```

Half of the 60 cases are held out. The manifest, `evals/holdout.json`, lists which cases are for development and which are held out, with a SHA-256 seal of the split and its settings. It holds case ids only, never prompts or outputs. Splitting onto an existing manifest is refused, and `holdout split` is not offered to agents through the MCP server, so an agent can't redraw the split.

`--max-verdicts 2` allows two holdout verdicts. The confidence and the margin are fixed now, inside the seal, so they can't be loosened after seeing a result. Each verdict is tested at 1 − 0.05/2 = 97.5% confidence (Bonferroni), so the chance that either shows a false improvement is at most 5% (nominal), provided each candidate was chosen without seeing held-out results.

## 2. Attempts on the development cases (the agent)

```
uv run evalid holdout attempt --manifest evals/holdout.json --baseline examples/getting-started/results-v1.json --candidate examples/getting-started/results-v2.json
```

Each attempt compares the runs on the 30 development cases only and is logged in the manifest, with the candidate file's SHA-256 and how many held-out cases its runs included. Prompt v2 reads **+20.0 points, 95% interval [+4.5, +37.3]** on the development cases. The report calls this a reading, not a verdict: had the agent tried ten variants, the best one's reading would overstate it. Held-out results in the runs are ignored, with a warning, since running on the holdout shows it to whoever ran it.

## 3. The verdict on the holdout

```
uv run evalid holdout verdict --manifest evals/holdout.json --baseline examples/getting-started/results-v1.json --candidate examples/getting-started/results-v2.json
```

On the 30 held-out cases, at 97.5% confidence: **improved, +26.7 points, 97.5% interval [+5.7, +47.1]** (70.0% to 96.7%). The report says one development attempt preceded it, and that this is verdict 1 of 2. It gives counts and intervals but never which held-out cases passed, since that would teach the holdout to whoever reads it. A run missing a held-out case, or with an error on one, is refused: a result on part of the holdout is not a holdout result. A third verdict is refused: make a new holdout from new cases. Uses are locked, so two at once can't both slip past the limit.

## 4. One verdict on a shortlist

Instead of one candidate, a verdict can test a shortlist: here prompt v2 on phi4-mini, and prompt v2 on llama3.1 8B and qwen3-vl 8B. The last two come from the consistency example's runs on the same 60 cases (`examples/consistency/`), kept here as `v2-llama3.1-8b.jsonl` and `v2-qwen3-vl-8b.jsonl` with case ids and outcomes only.

In real use, fix the shortlist from the development attempts, before any verdict. This walkthrough runs it after step 3 only to show the command, so it is numbered verdict 2 of 2; a shortlist that includes a candidate because an earlier verdict favored it breaks the bound below.

```
uv run evalid holdout verdict --manifest evals/holdout.json --baseline examples/getting-started/results-v1.json --candidate examples/getting-started/results-v2.json --candidate examples/holdout/v2-llama3.1-8b.jsonl --candidate examples/holdout/v2-qwen3-vl-8b.jsonl
```

The three candidates share this verdict's 2.5% error rate ([DR-0053](../../docs/decisions/DR-0053-several-candidates-in-one-holdout-verdict.md), US-72). Because the split fixed a margin, each candidate is tested for non-inferiority first and for improvement only after that passes, and Holm's procedure runs across candidates as a graphical procedure (Bretz et al. 2009). A candidate that passes hands its share of the error rate on to the candidates still open, so they are tested at a looser level. Which candidates pass does not depend on the order they are given in:

| Candidate | Tested at | Difference (interval) | Verdict |
|---|---:|---|---|
| results-v2.json (phi4-mini) | 99.1667% | +26.7 points [+1.4, +50.6] | Improved |
| v2-llama3.1-8b.jsonl | 97.5% | +20.0 points [-1.9, +40.6] | Non-inferior |
| v2-qwen3-vl-8b.jsonl | 98.75% | +30.0 points [+6.6, +52.8] | Improved |

Two candidates are shown improved and one non-inferior. The procedure's chance of making any false claim of this kind is at most 2.5% (nominal), and 5% over both verdicts. The verdict counts once against the limit of two. Each interval is at its own level, so the three are not simultaneous intervals. It does not say which improved candidate is best: they weren't compared with each other, and their intervals overlap widely.

A shortlist needs runs with one result per case. With `--repeated` (several runs per case), a verdict takes one candidate, and its interval is a paired t interval on the per-case pass-rate differences. That interval holds its level better than a bootstrap at the levels holdout verdicts use, but not fully when a few cases break badly, which is why shortlists aren't allowed yet ([DR-0053](../../docs/decisions/DR-0053-several-candidates-in-one-holdout-verdict.md)).

## What "sealed" means

Sealing here is for **honest use**. The seal catches an accidental or casual edit to the split, but it is not a signature: anyone can recompute it. The log counts every attempt and verdict but is not sealed. Nothing stops anyone with access to the files from reading the held-out cases, running the agent on them, editing the log, or splitting again at another path. Only keeping the held-out cases and their results out of the agent's reach makes the holdout truly sealed. The Bonferroni bound also assumes each candidate was chosen without looking at earlier holdout verdicts: an agent that tunes to them turns the holdout into development data.
