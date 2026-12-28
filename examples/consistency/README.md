# Example: does one prompt help every model by the same amount?

`evalid consistency` asks whether an asset (a prompt, skill or workflow) helps three or more models by the same amount, or needs checking per model ([DR-0051](../../docs/decisions/DR-0051-asset-effect-consistency-across-models.md)). It answers the question a team asks before configuring one asset for several models, or before moving to a new model.

The data here is real. It is the [getting-started](../getting-started/README.md) ticket router, prompt v1 (no routing guide) and prompt v2 (with the guide), on four local models: phi4-mini, Llama 3.1 8B, and the Qwen3-VL 4B and 8B instruct models. Every model ran the same 60 cases at temperature 0 with seed 7. Promptfoo ran the whole matrix in one export ([`promptfooconfig.yaml`](promptfooconfig.yaml)); Evalid only reads it ([DR-0050](../../docs/decisions/DR-0050-run-the-matrix-elsewhere.md)):

```powershell
npx --no-install promptfoo eval --no-share --no-write --no-cache -j 1 -c examples/consistency/promptfooconfig.yaml -o examples/consistency/my-matrix.json
```

(Set Promptfoo's telemetry variables first, as in the getting-started walkthrough. The 480 calls took about 19 minutes on a laptop. The committed `matrix.json` has the local folder path removed.)

## The analysis

```
uv run evalid consistency --promptfoo examples/consistency/matrix.json --factor provider --factor prompt --reference "prompt 1" --outcome pass-fail --output reports/consistency.md
```

`--factor provider` is the model factor and `--factor prompt` the asset factor, in that order. `--reference "prompt 1"` is the level without the asset, so each effect reads as prompt 2 minus prompt 1.

**The guide helps every model, but not by the same amount.**

| Model | Effect on pass rate | 95% interval |
|---|---:|---|
| phi4-mini | +0.25 | +0.14 to +0.36 |
| llama3.1-8b | +0.10 | +0.01 to +0.19 |
| qwen3-vl-4b | +0.10 | −0.00 to +0.20 |
| qwen3-vl-8b | +0.17 | +0.07 to +0.26 |

- **The effects differ between models** (asset × model interaction, Greenhouse-Geisser p = 0.023).
- **By how much:** the between-model standard deviation of the true effect is about 0.06 (95% interval 0.006 to 0.29). With four models, that interval is wide: the spread could be negligible or large.
- **No model is hurt:** every estimated effect is above 0, and the sign-change test finds no evidence of a change of sign (p = 1).
- **So:** the guide is worth keeping on all four, but its benefit on phi4-mini (25 points) doesn't carry over to the others (10 to 17 points). A team planning by phi4-mini's gain would overestimate it elsewhere.

## What it does not show

- **Other models:** the result covers these four models, at temperature 0, on these 60 cases. It says nothing about a model not run.
- **Sameness, when there's no difference:** had the interaction not been significant, the report would say so and give the largest spread the data allow. It never reads "no difference detected" as "the same on every model".
- **Exact builds:** the report's "What ran" table records each provider's id, temperature and seed, the Promptfoo version and run time, and how many responses came from the runner's cache (none here). It doesn't record the model's exact build: a tag such as `llama3.1:8b` can point to a different build later.

## Two models, or separate cases

- **With two models,** use the interaction analysis instead: `evalid repeated-measures` with the two factors ([interaction example](../interaction/README.md)). Evalid points you there.
- **When each model ran on its own cases** (no case id shared), the models' effects are independent, and Evalid uses the standard meta-analysis heterogeneity measures: Cochran's Q, I², and Gail and Simon's sign-change test.
