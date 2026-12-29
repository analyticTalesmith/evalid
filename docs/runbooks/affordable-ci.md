# Runbook: keep evals in CI affordable

Applies to US-78 and DR-0061. Evalid makes no model calls. Your eval harness does, and a suite large enough to decide can need thousands.

## 1. Work out the cost first

Calls = cases x repeats x versions run, plus the same again for each AI judge call per output. For 200 cases, five repeats and one judge call, at a made-up price of 0.01 per call:

```
evalid plan detectable --cases 200 --discordant-rate 0.2 --saved-baseline --repeats 5 --judge-calls 1 --price-per-call 0.01 --judge-price-per-call 0.01 --budget 5
```

```text
With 200 cases and a 20% discordant rate, improvements of about 8.8 points or more are detectable at 80% power.
Calls: 2,000 (200 cases x 5 runs x 1 version = 1,000 model calls, plus 1,000 judge calls). Retries aren't counted.
Cost: about 20.00, in the currency of your prices.
The case count is for one run per case. Repeats don't count as extra cases; for the same calls, more cases usually tell you more.
Your limit covers 50 cases. With that many, improvements of about 17.3 points or more are detectable at 80% power.
```

That is per run of the suite. Multiply it by the number of **pushes** to pull requests, not the number of pull requests: the [recipe](../../examples/ci/README.md) runs again on each push. For the price, divide the cost of a small trial run by its calls. On a local model, use `--max-calls` instead of a budget: the limit is time.

Dropping the repeats and the judge would cut the same suite to 200 calls and a cost of 2.00.

## 2. Run the least that answers the question

| When | Run | Model calls |
|---|---|---|
| Every commit | Your checks on saved outputs. This tests the checks and the code after the model, not a changed prompt | None |
| A pull request that changes the prompt, model or its settings | A small live suite, with the rules that must never break marked [critical](consumer-gate.md#2-eval-gatetoml) | Few |
| Before a release | The full suite, with `block_on = "not_shown_safe"` | Many |
| On a schedule, only for a hosted model that can change without notice | A small fixed suite with [drift alerts](../../examples/ci/README.md#watch-for-drift-every-night) | Few, but every night |

**A small suite mostly guards the critical rules.** One critical failure blocks whatever the suite's size, but a drop in the pass rate usually only warns. In simulation, the default gate blocked a 10-point decline 41% of the time with 60 cases and 91% with 200 ([DR-0055](../decisions/DR-0055-gate-policy.md)).

**Strict mode needs a large suite.** In the same simulation it blocked 38% of harmless changes with 200 cases, because it also blocks whatever it can't settle.

**Give the small and the full suite each their own config and baseline.** The gate refuses a run that is missing cases its baseline has.

**Run the live suite only when it matters,** with a path filter in the workflow:

```yaml
on:
  pull_request:
    paths:
      - promptfooconfig.yaml
      - prompts/**
      - evals/**
      - eval-gate.toml
      - package.json
      - package-lock.json
      - tools/**
      - .github/workflows/eval-gate.yml
```

List every file that can change the model's output, including application code that builds the prompt. A missing one lets a change skip the gate. GitHub compares the filter with the whole pull request, so once one of these files has changed, every later push runs the suite.

**If the check is required for merging, don't filter the workflow.** GitHub leaves a skipped required check pending, and the pull request can't merge. Decide inside the gate job instead, after a checkout with `fetch-depth: 0`:

```yaml
      - id: changed
        env:
          BASE: ${{ github.event.pull_request.base.sha }}
        run: |
          if git diff --quiet "$BASE...HEAD" -- promptfooconfig.yaml prompts evals \
              eval-gate.toml package.json package-lock.json tools .github/workflows; then
            echo "run=false" >> "$GITHUB_OUTPUT"
          else
            echo "run=true" >> "$GITHUB_OUTPUT"
          fi
```

Then put `if: steps.changed.outputs.run == 'true'` on the suite and gate steps. If the comparison itself fails, the suite runs. Keep this in the same job: a gate job that is skipped because an earlier job failed counts as passed.

## 3. Get more from each call

- **Save the baseline.** With [`evalid baseline accept`](consumer-gate.md#3-keep-a-baseline), only the new version runs, which halves the calls. A hosted model can change under a saved baseline, so accept a new one at each release.
- **Add cases before repeats.** For the same number of calls, more cases estimate the average difference better. Use repeats to measure how consistent the output is, or to catch a failure that comes and goes. A verdict on repeated runs needs at least 20 cases.
- **Use a plain check where one works.** Exact matches, schemas, required phrases and number ranges cost nothing. Keep an AI judge for what they can't measure.
- **Don't stop a run early because the result looks clear.** Checking as results arrive and stopping at a good moment raises false positives. Choose the number of cases first.

## 4. Cap the spending

Set a spending limit with the provider. A plan is an estimate: retries, long outputs and a workflow that runs more often than you expected all add to it. Evalid can't stop a run that is already spending.
