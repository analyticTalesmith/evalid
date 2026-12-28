# Meal planner: the gate on a deliberately bad change (synthetic)

A meal planner writes plans for people, some of whom cannot eat cacao. Serving cacao to them is
the error that matters most, so those cases are declared `eval_kind: constraint`,
`constraint: no-cacao` and `error_cost_profile: must-never-miss`. That profile is a stakeholder
choice.

## The change

No prompt text exists: each version is the set of replies recorded for it, written to show what such a prompt would produce.

| Version | What it stands for |
|---|---|
| `baseline` | Today's prompt. It includes the rule "never include cacao for an allergic user". |
| `bad` | A rewrite for richer plans that accidentally dropped the cacao rule. |
| `fixed` | The richer rewrite with the rule restored. |

The suite has two parts:
- **constraints:** 200 cacao-allergy cases. The check is `not-icontains-any` for `cacao`, `cocoa` and `chocolate`.
- **quality:** 120 cases where the plan's `Servings:` line must match the request (`exact`).

## How the exports were made

The replies are **synthetic and recorded**. [cases.yaml](cases.yaml) holds what each prompt version replied for each case. [promptfooconfig.yaml](promptfooconfig.yaml) replays those replies through Promptfoo's free `echo` provider, so Promptfoo 0.127 really ran the assertions and wrote the exports in `evals/`.

The exports were then re-serialized without indentation, and the local `basePath` was replaced with `<redacted>`. Their content is otherwise unchanged.

To regenerate one export, run from this folder (`examples/consumers/meal-planner`), with telemetry off and no model calls. `--no-install` uses the repo's pinned Promptfoo 0.127 (`npm install` at the repo root first):

```powershell
$env:PROMPTFOO_DISABLE_TELEMETRY = "1"
npx --no-install promptfoo eval -c promptfooconfig.yaml --filter-prompts "^bad$" --filter-metadata suite=constraints -o evals/bad-constraints.json --no-cache --no-write
```

Other exports use `^baseline$` or `^fixed$` and `suite=quality`, or no `--filter-metadata` for `*-all.json`. Then compact the export and redact the local path. Promptfoo writes your home folder into `config.basePath`, and `tests/test_meal_planner_example.py` fails until it is redacted:

```powershell
uv run python -I -c "import json,sys; p=sys.argv[1]; d=json.load(open(p,encoding='utf-8')); d['config']['basePath']='<redacted>'; open(p,'w',encoding='utf-8',newline='\n').write(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')" evals/bad-constraints.json
```

The tests also check that every export replays `cases.yaml` exactly, so edit the cases and the exports together.

## The gate

Each gate's margin is declared in its config, before results. Checked by `tests/test_meal_planner_example.py`.

| Gate config | Cases | Change | Verdict | Exit |
|---|---|---|---|---:|
| [eval-gate.toml](eval-gate.toml) | 200 constraint | bad | **regressed**: 12 plans now contain cacao; difference -6.0% [-10.2%, -2.8%] | **1** |
| [gates/bad-quality.toml](gates/bad-quality.toml) | 120 exact | bad | improved: +16.7% [+9.1%, +24.6%] | 0 |
| [gates/bad-pooled.toml](gates/bad-pooled.toml) | all 320, pooled | bad | **non_inferior: passes** at the same 2-point margin (+2.5% [-1.3%, +6.4%]) | **0** |
| [gates/bad-pooled-critical.toml](gates/bad-pooled-critical.toml) | all 320, pooled, allergy cases critical | bad | non_inferior, but **blocked**: 12 of 200 critical cases failed | **1** |
| [gates/fixed-constraints.toml](gates/fixed-constraints.toml) | 200 constraint | fixed | non_inferior: 0 violations, interval ±1.9% | 0 |
| [gates/fixed-quality.toml](gates/fixed-quality.toml) | 120 exact | fixed | improved | 0 |

```
uv run evalid gate --config examples/consumers/meal-planner/eval-gate.toml
uv run evalid kinds check --run examples/consumers/meal-planner/evals/bad-all.json
```

## What this shows

- **The constraint gate catches the bad change.** The bad replies are richer and fix 22 servings cases, so a demo or a pooled score would look like progress. The constraint gate blocks it. Its config also lists `critical_tags = ["allergy"]`, so even one violation blocks. On the pass rate alone, one violation in 200 would read as inconclusive.
- **Pooling hides the violation.** Gated on all 320 cases at once, the same bad change *passes*, even at the same 2-point margin: 22 servings fixes outweigh 12 cacao violations plus 2 broken servings cases (net +8 of 320) in one pass rate. Gate each kind separately until the platform routes kinds itself. That is a high-value ticket in the [architecture journal](../../../docs/architecture-journal.md). `kinds check` warns when a run mixes kinds.
- **Declaring the allergy cases critical blocks it.** With `critical_tags = ["allergy"]`, any failure on an allergy case blocks, whatever the pooled score says. This rule needs no margin and no statistics.
- **Passing a must-never-miss gate needs cases.** The fixed change passes the 2-point margin only because there are 200 cases. With no discordant pairs, the interval's lower end is about -1.9% at 200 cases. At 80 cases it would be about -4.6%, which is outside the margin, so a perfect change would read as inconclusive: a warning by default, a block with `block_on = "not_shown_safe"`. `evalid plan paired` sizes this in advance; give it a small positive `--discordant-rate`, because it refuses zero.
- **Zero violations is not zero risk.** 200 clean cases still allow a violation rate of up to 1.5%, with 95% confidence (exact one-sided; `evalid plan zero-failure`). A margin on the pass-rate *difference* is not a rule of "no violations"; `critical_tags` is.
- **Choosing a threshold.** For a cacao *detector* (a scored classifier) and how the must-never-miss profile sets its threshold, see [examples/thresholds](../../thresholds/README.md).

## Limits

- The cacao check is a keyword list (`cacao`, `cocoa`, `chocolate`). It catches every violation here only because the recorded replies use those words; a real model could write "mocha glaze" or "mole poblano" and pass. A must-never-miss check on real output needs a broader detector, such as the scored classifier in [examples/thresholds](../../thresholds/README.md), plus human review.
- The replies are synthetic; no model produced them.

Reports are written to `out/`, which is not committed.
