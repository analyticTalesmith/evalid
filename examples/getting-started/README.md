# Getting started: is the new prompt better?

A support assistant routes each ticket to one of four teams: `billing`, `technical`, `account` or `shipping`. Prompt version 1 names the teams. Version 2 also says what each team handles. This walkthrough evaluates both versions on the same 60 tickets with a local model, then asks evalid whether version 2 is really better.

The tickets are synthetic: 15 per team, of which 5 sit near a boundary between two teams ("I can't log in to download my invoices" is an account problem, not billing). The exports in this folder are real runs of `phi4-mini` through a local Ollama server, so you can follow every step after step 2 without Ollama. [tests/test_getting_started_example.py](../../tests/test_getting_started_example.py) checks the numbers quoted here.

| File | What it holds |
|---|---|
| [cases.yaml](cases.yaml) | The 60 test cases: the ticket, the expected team, and metadata |
| [prompt-v1.txt](prompt-v1.txt), [prompt-v2.txt](prompt-v2.txt) | The two prompt versions |
| [promptfooconfig-v1.yaml](promptfooconfig-v1.yaml), [promptfooconfig-v2.yaml](promptfooconfig-v2.yaml) | One Promptfoo config per version; only the prompt differs |
| `results-v1.json`, `results-v2.json` | The Promptfoo exports from the run |
| [eval-gate.toml](eval-gate.toml) | The ship-or-block gate, with its margin |

## 1. Write the cases

Each case is a Promptfoo test. Three metadata fields matter to evalid:

```yaml
- vars:
    ticket: "I can't log in to download my invoices."
  assert:
    - type: equals
      value: account
  metadata:
    case_id: ticket-51          # stable across runs, so the two versions can be paired
    actual_label: account       # the reference label, for the classification report
    eval_kind: exact            # what the check claims (see `evalid kinds list`)
    error_cost_profile: balanced
```

`case_id` is what lets evalid pair each ticket's result under version 1 with its result under version 2. Keep it stable when you edit the suite.

## 2. Run both versions

Install [Ollama](https://ollama.com) and pull the model:

```powershell
ollama pull phi4-mini
```

Turn off Promptfoo's telemetry, sharing and update checks for the session, then run each version from the repository root. `--no-install` uses the Promptfoo version pinned by `npm ci` rather than downloading one, `--no-write` keeps prompts and outputs out of Promptfoo's local database, and `--no-cache` keeps model responses out of its cache. The commands write to new file names, so the committed exports stay as they are; to reproduce the numbers below, skip this step and use them.

```powershell
$env:PROMPTFOO_DISABLE_TELEMETRY = "1"; $env:PROMPTFOO_DISABLE_SHARING = "1"; $env:PROMPTFOO_DISABLE_UPDATE = "1"
```

```powershell
npx --no-install promptfoo eval --no-share --no-write --no-cache -c examples/getting-started/promptfooconfig-v1.yaml -o examples/getting-started/my-results-v1.json
```

```powershell
npx --no-install promptfoo eval --no-share --no-write --no-cache -c examples/getting-started/promptfooconfig-v2.yaml -o examples/getting-started/my-results-v2.json
```

On Linux or macOS, set the same variables with `export PROMPTFOO_DISABLE_TELEMETRY=1` and so on. Both configs use temperature 0 and a fixed seed, so a rerun on the same model version should give the same answers. Promptfoo writes your local folder path into each export; the committed exports have it removed. If Ollama listens somewhere other than `localhost:11434`, set `OLLAMA_BASE_URL`, and keep it a local address.

For the committed exports, Promptfoo reported 45 of 60 passed for version 1 and 59 of 60 for version 2. Another model version or another machine may give somewhat different answers.

## 3. Is the difference real?

```powershell
uv run evalid compare --baseline examples/getting-started/results-v1.json --candidate examples/getting-started/results-v2.json --margin 0.05 --output examples/getting-started/reports/compare.md
```

The report pairs each ticket across the two versions:

| | Passed | Pass rate [95% Wilson interval] |
|---|---:|---|
| Version 1 | 45 of 60 | 75.0% [62.8%, 84.2%] |
| Version 2 | 59 of 60 | 98.3% [91.1%, 99.7%] |

- **The paired cases:** 14 tickets failed under version 1 and passed under version 2, and none went the other way. Only those disagreeing tickets carry evidence about a difference.
- **The difference:** +23.3 points, 95% interval [+12.1, +35.5], exact McNemar p = 0.00012.
- **Verdict: improved.** The whole interval lies above zero.

The margin, 0.05, is the largest drop that wouldn't matter. Declare it before you look at results: it decides when a change counts as "not worse", and choosing it afterwards would let the data pick its own standard.

## 4. Where did version 1 go wrong?

Routing is a multiclass classification task, so the classification report shows which teams get confused:

```powershell
uv run evalid classification report --run examples/getting-started/results-v1.json --task multiclass --classes billing,technical,account,shipping --output examples/getting-started/reports/classification-v1.md
```

| Reference \ Predicted | billing | technical | account | shipping |
|---|---:|---:|---:|---:|
| billing | 14 | 0 | 0 | 1 |
| technical | 6 | 9 | 0 | 0 |
| account | 7 | 1 | 7 | 0 |
| shipping | 0 | 0 | 0 | 15 |

Version 1 sends 13 technical and account tickets to billing. Billing's precision (PPV) is 51.9% [31.9%, 71.3%], so about half the tickets billing receives belong to another team, and only 7 of 15 account tickets reach the account team. The report also gives accuracy against always guessing one team (75.0% against 25.0%), Cohen's kappa, MCC, and per-team sensitivity, specificity, PPV and NPV with exact intervals.

To compare the two versions as classifiers:

```powershell
uv run evalid classification compare --baseline examples/getting-started/results-v1.json --candidate examples/getting-started/results-v2.json --task multiclass --classes billing,technical,account,shipping --output examples/getting-started/reports/classification-compare.md
```

```text
Accuracy: baseline 75.0%, candidate 98.3% on 60 cases; difference +23.3% [+12.1%, +35.5%]; exact McNemar p = 0.0001221.
Verdict: improved. The 95% interval lies entirely above no change: the data indicate the candidate is better.
```

## 5. Gate the change

A gate turns the comparison into a ship-or-block decision with an exit code that CI can read. The config is committed, with its margin, before the candidate runs:

```toml
name = "ticket-router"

[gate]
baseline = "results-v1.json"
candidate = "results-v2.json"
report = "reports/gate-report.md"
summary = "reports/gate-summary.json"
margin = 0.05
```

```powershell
uv run evalid gate --config examples/getting-started/eval-gate.toml
```

```text
Gate ticket-router: verdict improved. The 95% interval lies entirely above no change: the data indicate the candidate is better.
```

The exit code is 0, so the change can ship. A `regressed` verdict exits 1 and blocks it. An `inconclusive` one passes with a warning that says how large a decline can't be ruled out; set `block_on = "not_shown_safe"` to block it instead. The [runbook](../../docs/runbooks/consumer-gate.md) lists everything that blocks.

## 6. Was the suite big enough?

Check before collecting results whether the suite can detect the change you care about:

```powershell
uv run evalid plan detectable --cases 60 --discordant-rate 0.2
```

```text
With 60 cases and a 20% discordant rate, improvements of about 15.9 points or more are detectable at 80% power.
```

The discordant rate is the share of cases where you expect the two versions to disagree, a planning guess made before the run. If you expect about 20% of cases to disagree, 60 cases detect improvements of about 16 points or more with 80% probability; detecting a 5-point improvement needs many more cases (`evalid plan paired` sizes a suite for a target difference). Power is a planning tool: once a result is in, its interval says what the data show.

## What this example does not show

- **Run-to-run variation.** Each version ran once at temperature 0. With sampling, run each case several times (`promptfoo eval --repeat 5`) and set `repeated = true` in the gate.
- **Whether the tickets represent real traffic.** The verdict is about these 60 tickets. Five boundary tickets per team is a choice, not a sample of what customers send.
- **Other models.** To compare models or prompts across several models, see [repeated measures](../repeated-measures/README.md) and [the interaction example](../interaction/README.md).
