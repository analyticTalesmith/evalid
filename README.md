# Evalid

**Statistically sound verdicts on LLM eval results, or a clear refusal when the data can't support one.**

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
![Core dependencies: none](https://img.shields.io/badge/core%20dependencies-none-brightgreen.svg)
![Status: pre-1.0](https://img.shields.io/badge/status-pre--1.0-orange.svg)

## What it is

You changed a prompt, a skill, a model or an agent workflow, and your pass rate went from 75% to 82%. Is that a real improvement or noise from 60 cases? Does it still hold on the new model? Did one kind of case get worse while the average went up? Can the judge that scored it be trusted?

Evalid is a command-line tool that answers those questions from results you already have: Promptfoo exports, Inspect AI logs, JSONL or CSV. It runs the analysis that fits your design and writes a report with the estimate, its confidence interval, the method, and what the result does not mean. When the data are too few to decide, it says so instead of naming a winner.

**By hand, before you have a gate.** Run two versions of a prompt or model on the same cases. `evalid review prepare` mixes their outputs so you can label them without knowing which version wrote which, `evalid label` serves a local page for labeling, `evalid review runs` turns the labels into two runs, and `evalid compare` says whether the candidate improved, regressed, or can't be told apart yet.

**As a CI gate.** Once you have a suite you trust, `evalid gate` blocks a change when the results show a regression or a case you marked critical fails. By default, an inconclusive result passes with a warning, and a strict mode blocks it too.

**What it is not:** Evalid does not run your models and does not store traces. Promptfoo, Inspect AI or your own harness runs the evals; Evalid reads their results. The core package is standard-library Python with no runtime dependencies.

## Install

Evalid is not published on PyPI. You need Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

**From source:**

```powershell
git clone https://github.com/analyticTalesmith/evalid.git
cd evalid
uv sync --locked
uv run evalid --help
```

The repository's own Promptfoo suite (`evalid run`) also needs Node.js 24.15 or later and `npm ci`; it uses a deterministic fake model, so it needs no network or API key. Every analysis command works without Node.

**From a wheel:** download it from the [latest release](https://github.com/analyticTalesmith/evalid/releases/latest) and install the file with a tool such as `pipx install <path-to-wheel>`. This page describes the current source, which is ahead of the 0.2.0 wheel. The [changelog](CHANGELOG.md) lists what isn't released yet, including stricter `compare --gate` rules. To build one yourself from a checkout, build the labeling page first, with Node.js, so the wheel can carry it; the wheel lands in `dist/`:

```powershell
npm ci --prefix labelling-ui
npm run build --prefix labelling-ui
uv build
```

Add the `[labelling]` extra for the labeling tool and `[demo]` for the Ollama tracing demo. `evalid run` needs a checkout; an installed copy analyzes results made elsewhere.

Tests run on Windows and Linux. macOS should work but isn't tested.

## Quick start

[examples/getting-started](examples/getting-started/README.md) compares two prompt versions of a support-ticket router on the same 60 cases. The Promptfoo exports are included, so you can go straight to the analysis:

```powershell
uv run evalid compare --baseline examples/getting-started/results-v1.json --candidate examples/getting-started/results-v2.json --margin 0.05 --output reports/compare.md
```

```text
Verdict: improved. The 95% interval lies entirely above no change: the data indicate the candidate is better.
```

The report shows why: version 1 passed 45 of 60 cases (75.0%), version 2 passed 59 (98.3%), 14 cases went from fail to pass and none the other way, and the paired difference is +23.3 points with a 95% interval of +12.1 to +35.5 points.

Then ask whether the suite was big enough to detect a smaller change:

```powershell
uv run evalid plan detectable --cases 60 --discordant-rate 0.2
```

```text
With 60 cases and a 20% discordant rate, improvements of about 15.9 points or more are detectable at 80% power.
```

Add your repeats and price per call, and `plan` also shows the calls, the cost and what a smaller budget could detect. These cost options are newer than the 0.2.0 wheel, so they need an install from source for now. See [keeping evals in CI affordable](docs/runbooks/affordable-ci.md).

The walkthrough also covers writing the cases, running both versions with Promptfoo, finding where version 1 went wrong with `classification report`, and gating the change.

## Commands by question

Run `evalid <command> --help` for every option. Each linked example has its data, the exact commands and how to read the output.

**Two versions on the same cases**
- `compare`: is B better than A, about the same, or not worse within a margin declared in advance? ([getting started](examples/getting-started/README.md))
- `plan`: how many cases a study needs, or the smallest change a suite can detect. ([getting started, step 6](examples/getting-started/README.md#6-was-the-suite-big-enough))

**Scores, latency and cost**
- `means`: a continuous outcome in two groups, paired or independent. ([means](examples/means/README.md))
- `anova`: three or more independent groups. ([anova](examples/anova/README.md))
- `repeated-measures`: several models, versions or prompts on the same cases, with Holm-adjusted pairs. ([four models](examples/repeated-measures/README.md), [two factors](examples/interaction/README.md))
- `categorical`: an outcome mix (resolved, escalated, refused) across independent groups. ([categorical](examples/categorical/README.md))

**Classifiers and routers**
- `classification report` and `classification compare`: confusion matrix, per-class measures and paired accuracy. ([classification](examples/classification/README.md))
- `roc`, `threshold`, `calibration`: scored classifiers, threshold choice and probability calibration. ([thresholds](examples/thresholds/README.md), [calibration](examples/calibration/README.md))

**Stability over time and across models**
- `repeatability`: how much one configuration varies across repeated runs, and which cases are unstable. ([repeatability](examples/repeatability/README.md))
- `drift`: whether scheduled runs of a fixed suite have shifted or trended, with an exit code for a [nightly job](examples/ci/README.md#watch-for-drift-every-night). ([drift](examples/drift/README.md))
- `consistency`: whether one prompt or skill helps every model by the same amount. ([consistency](examples/consistency/README.md))

**Agent tuning**
- `holdout split`, `holdout attempt`, `holdout verdict`: a sealed holdout that counts attempts, so tuning on eval cases can't pass for a real gain. ([holdout](examples/holdout/README.md))

**Judges, raters and labeling**
- `judge`, `corrected-rate`, `bias`: check an LLM judge against human labels, correct a pass rate for its errors, and probe known biases. ([judge](examples/judge/README.md), [bias](examples/bias/README.md))
- `agreement`, `reliability`, `generalizability`: agreement between raters and reliability of their scores. ([agreement](examples/agreement/README.md), [reliability](examples/reliability/README.md), [generalizability](examples/generalizability/README.md))
- `label`: a local page for labeling and double review. ([labeling](examples/labelling/README.md))
- `review prepare` and `review runs`: label two versions' outputs without seeing which is which, then `compare` them. ([hand review](examples/review/README.md))
- `preference`: rank systems from pairwise judgments. ([preference](examples/preference/README.md))

**Fairness**
- `fairness`, `disparity`: counterfactual variants of the same cases, and pass rates across subgroups. ([fairness](examples/fairness/README.md))

**Measurement quality of the suite itself**
- `item-analysis`, `irt`, `dif`, `invariance`, `validity`: whether checks measure one thing, which items are uninformative or behave differently by group, and what validity evidence exists. ([item analysis](examples/item-analysis/README.md), [IRT](examples/irt/README.md), [DIF](examples/dif/README.md), [invariance](examples/invariance/README.md), [validity](examples/validity/README.md))
- `kinds`: list the six evaluation kinds, or check that a run's cases declare them. ([templates](evals/templates/README.md))

**Not sure which analysis fits?**
- `advise`: describe your question and design, and it recommends an analysis and prints the command. ([advise](examples/advise/README.md))

`compare`, `gate`, `means` and `classification` also read JSONL ([example](examples/jsonl/README.md)) and Inspect AI logs ([example](examples/inspect-ai/README.md)). How to set up cases (`metadata.case_id`, eval kinds, error-cost profiles) is in [evals/README.md](evals/README.md).

## Reading a verdict

Every report states its method, its sample size and its limits. Main estimates carry an interval with the method named; where one has none, the report says so. Reports contain case IDs, tags and numbers, never prompts or outputs.

- **Comparison verdicts** are `improved`, `regressed`, `equivalent` (within the declared margin both ways), `non_inferior` (not worse by more than the margin) or `inconclusive`. `fairness` reads `within_margin`, `beyond_margin` or `inconclusive`. Descriptive reports such as `validity` give no verdict.
- **"No difference was detected" never means "the versions are the same".** Showing that a change is not worse needs a margin declared before the results are seen.
- **Intervals and p-values are nominal:** they hold under each method's stated assumptions, such as cases being independent. Repeated runs of one case are never counted as extra cases (`--repeated`).

**When Evalid refuses.** It stops with exit code 2 rather than guess: when an input can't be read, when a required declaration is missing (classification needs `--classes`; classes are never inferred from the data), or when the data can't support the method, such as no case that pairs across the two runs, too few pairs for a test, or a case whose inputs or checks changed between them. The message says why. Some reports also mark a result as under-powered instead of naming a winner. `inconclusive` is not a refusal: the analysis ran, but the interval doesn't settle the question.

**Machine-readable results.** The analysis commands take `--json PATH`, or `--json -` for standard output, using the versioned `evalid.result.v2` schema ([DR-0044](docs/decisions/DR-0044-json-results.md)).

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Success, including a gate that passes or passes with a warning |
| 1 | A gate, or `compare --gate`, blocked the change: the result failed, not the tool |
| 2 | The command line or an input file was refused; the message says why |
| 3 | Internal error: a bug in Evalid; please report it with the command you ran |
| 130 | Interrupted (Ctrl+C) |

## Using it in CI and from agents

**Gate.** A project commits an `eval-gate.toml` naming its baseline, candidate, report paths and margin, before the candidate runs, then calls:

```powershell
uv run evalid gate --config eval-gate.toml
```

| Result | Default | With `block_on = "not_shown_safe"` |
|---|---|---|
| A case with one of your `critical_tags` fails, errors or is missing a repeat | Blocked | Blocked |
| `regressed` | Blocked | Blocked |
| Latency, cost or score shown to be worse than a limit you set | Blocked | Blocked |
| `inconclusive`, or a limit the runs can't settle | Passes with a warning | Blocked |
| `non_inferior`, `equivalent` or `improved` | Passes | Passes |
| A critical case, or one that ran a `critical_checks` check, is deleted with `allow_case_changes` on (otherwise the run is refused) | Blocked | Blocked |

`evalid baseline accept` makes a run the baseline, without storing prompts or outputs, and the [CI recipe](examples/ci/README.md) gates another repository's pull requests. The [runbook](docs/runbooks/consumer-gate.md) covers what happens as a suite changes.

The gate exits 0 when it passes and 1 when it blocks. A warning says how large a decline can't be ruled out; it doesn't mean the change is safe. Two results block even then: new errors or missing repeats that amount to a regression when counted as failures, and repeated runs that can't support a verdict but fell by at least the margin. On a small suite the default lets many real declines through with only a warning, so check what yours can detect with `evalid plan detectable`, and use the strict mode before a release ([DR-0055](docs/decisions/DR-0055-gate-policy.md)). A reusable GitHub Actions workflow is in [`.github/workflows/eval-gate.yml`](.github/workflows/eval-gate.yml). It is tested locally but hasn't run on GitHub from another repository yet; see the [consumer gate runbook](docs/runbooks/consumer-gate.md) and the [meal planner example](examples/consumers/meal-planner/README.md), where a change that improves plans but drops an allergy rule is caught.

**`compare --gate`** needs no config file. It exits 1 unless the change is shown to be no worse than the margin, also with new errors counted as failures, and it refuses edited cases. It doesn't check critical cases, critical checks or limits, and it only warns about missing repeats ([DR-0062](docs/decisions/DR-0062-compare-follows-the-gate.md)).

**Badge and comment.** `badge` and `comment` turn a result saved with `--json` into an SVG or text badge and a pull-request comment ([DR-0046](docs/decisions/DR-0046-verdict-badge-and-comment.md)). The comment's first line is `<!-- evalid:comment -->`, so a workflow can find and update it.

```powershell
uv run evalid compare --baseline examples/getting-started/results-v1.json --candidate examples/getting-started/results-v2.json --output reports/compare.md --json reports/result.json
uv run evalid badge --result reports/result.json --output reports/badge.svg
uv run evalid comment --result reports/result.json --output reports/comment.md
```

![evalid improved badge](docs/product/badges/improved.svg)

**MCP.** `evalid mcp` serves the analysis commands as MCP tools over standard input and output, and each tool returns the same JSON as `--json`, so an agent can read the verdict before claiming a change helped ([DR-0045](docs/decisions/DR-0045-local-mcp-server.md)). Start it in the folder that holds your eval files. Reports an agent asks for are written only inside that folder, never into the server's own `.evalid/` records, and never over a file the server didn't write. If a report can't be written, the reply still carries the result, with `report_not_written` saying why. For Claude Code:

```powershell
claude mcp add evalid -- uv run --project <path-to-evalid-checkout> evalid mcp
```

## Privacy and security

- **The analysis commands don't need prompt or output text.** They work on case IDs, outcomes, scores and labels. Reports carry case IDs, tags and numbers; text from input files is escaped before it reaches a report.
- **Hand review does read outputs.** `review prepare` and `label` show a person the outputs to judge, and the items file that `review prepare` writes (`--cases`) holds them in full. Keep that file as private as the outputs themselves.
- **Local only.** No Evalid command sends data off your machine. The bundled `run` uses a fake model and turns off Promptfoo's telemetry, sharing and update checks; when you run Promptfoo yourself, set the same options, as the [getting-started example](examples/getting-started/README.md#2-run-both-versions) shows.
- **Labeling tool.** `evalid label` serves a page on 127.0.0.1 for one local user, with no login.
- **Checks.** ruff's security rules run with the lint; `scripts/security_scan.py` runs Semgrep, zizmor, pip-audit and npm audit. See the [threat model](docs/security/stride.md).

**Limits.** Evalid can't tell whether a case ID or tag reveals something confidential, and the input files you point it at may contain prompts and outputs even though the reports don't. Choose IDs and tags that are safe for whoever reads the reports, and keep real customer data out of them.

## How the statistics are checked

Each statistic is tested against a published worked example (for example NIST's certified datasets, and printed results from R and textbooks) or a reference implementation: SciPy, statsmodels and pyMannKendall, which are test-only dependencies and never shipped. Simulations check that the main tests reject at about their nominal rate when there is no real difference. Mutation testing of the code behind ship decisions and of the security hardening caught 89.4% of planted faults, with the survivors triaged ([DR-0041](docs/decisions/DR-0041-mutation-testing.md)). [Statistical methods and their limits](docs/statistical-methods.md) summarizes the methods, and [terminology](docs/terminology.md) maps report terms to their names in R, scikit-learn and SPSS.

## Project status

Evalid is pre-1.0 (version 0.2.0). Commands, options and the report layout may still change; the JSON schema is versioned so that changes to it are visible.

**Project documents**
- [Decision records](docs/decisions/README.md): each method's choices and rejected alternatives
- [Product overview](docs/product/evalid.md)
- [Changelog](CHANGELOG.md)
- [Documentation index](docs/README.md)
- [AI review log](evidence/ai-review-log.md): where AI-assisted work was wrong and how review caught it

## Contributing

Report a security problem privately, as [SECURITY.md](SECURITY.md) describes.

```powershell
uv sync --locked --all-groups
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run pyright
```

Record a design choice as a decision record in [docs/decisions/](docs/decisions/README.md).

## License

[MIT](LICENSE)
