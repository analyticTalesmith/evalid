# Runbook: gate a consumer project on the evaluation contract

Applies to US-22, US-73, US-74, US-75, US-77, DR-0007, DR-0055, DR-0056, DR-0057 and DR-0059. A consumer is any project with a Promptfoo suite whose
changes should be judged by this platform. The consumer supplies **configuration and
cases only**; all statistics and reporting stay here.

## 1. What the consumer provides

| Item | Requirement |
|---|---|
| Promptfoo v3 JSON exports | One for the baseline, one for the candidate (`promptfoo eval -o file.json`). |
| `metadata.case_id` on every test | Stable across runs. Duplicates only for repeated runs (`--repeat N`), with the same prompt and provider. |
| `metadata.tags` (optional) | A list of short labels; the report's "What changed" table groups by these, and `critical_tags` selects by them. |
| `eval-gate.toml` | Committed **before** the candidate results exist. |

## 2. `eval-gate.toml`

```toml
name = "my-project"            # shown in the report

[gate]
baseline  = "evals/baseline.jsonl"    # written by `evalid baseline accept`; paths are relative to this file
candidate = "evals/candidate.json"
report    = "out/gate-report.md"
summary   = "out/gate-summary.json"
margin    = 0.05     # required: the largest pass-rate decline that would not matter
# critical_tags = ["allergy"]     # any failure, error or missing repeat blocks
# critical_checks = ["evidence-verbatim"]   # named checks that must pass on every case
# block_on = "not_shown_safe"     # strict: inconclusive blocks too (default "regression")
# repeated = true    # each case ran several times (promptfoo --repeat N)
# allow_case_changes = true   # leave removed and edited cases out, with a warning
# candidate_repeats = 3   # only if the candidate repeats cases less than the baseline
# confidence = 0.95
# bootstrap_iterations = 10000
# seed = 0

# [gate.limits]              # optional; each blocks when the runs show it exceeded
# latency_increase = 0.2     # the typical case at most 20% slower
# cost_increase = 0.1        # at most 10% more expensive on average
# score_decrease = 0.05      # the mean score at most 0.05 lower, in the score's own units
```

**Limits** compare the cases both runs measured, with an interval. If the interval is entirely beyond the
limit, the gate blocks. If the runs don't settle it, the gate warns, or blocks in strict mode. Before you rely on them:

- **Run both sides under the same conditions.** Latency changes with the machine, the provider's load and the time of day. A baseline from your laptop makes a CI runner look slower or faster than it is.
- **The latency limit covers the typical case.** A slowdown in a few cases can stay within it. The report shows both runs' means too.
- **Run without the cache** (`promptfoo eval --no-cache`). Cached Promptfoo responses aren't measured, nor is the cost of a model Promptfoo has no price for. JSONL doesn't mark cached rows, so leave out their `latency_ms` and `cost`. Inspect logs have scores only.
- **A score limit needs enough cases,** and a scale that starts at zero. For a limit of 0.05 on a 0 to 1 score, plan on about 60 cases if scores barely change between runs, and 100 or more if they vary. With fewer, the gate warns.

Choose the margin from what matters to the people affected, not from the results. Use
`evalid plan detectable --cases N --discordant-rate R` first to see whether the suite
is large enough to decide anything at that margin. Add your price per call, and it also
shows what the suite costs to run; see [keeping evals in CI affordable](affordable-ci.md).

## 3. Keep a baseline

```
evalid baseline accept --config eval-gate.toml
```

This makes the config's candidate run its new baseline. It writes the baseline as JSONL without
prompts or outputs, and `<baseline>.record.json` beside it with the date, the commit, the models and
the counts. Commit both. If the gate wouldn't pass the candidate, or cases were removed or
edited, give a `--reason`. Later gate reports show it.

**Accept at releases, not on every merge.** Each passing change may be worse by up to the margin.
If each one becomes the next baseline, small declines add up and no gate sees the total.

**One file per repeat?** Use a `*` in the candidate's file name, such as `candidate = "runs/run-*.json"`,
with `repeated = true`. Set `candidate_repeats` if the candidate has fewer files than the baseline.
Files from another model, prompt or version of a case are refused.

**If your own code picks the model,** return it as `metadata.model` with each response. The gate then
shows it, and warns when the baseline and candidate ran on different models.

**When the suite changes:**

| Change | What the gate does |
|---|---|
| Cases added | Compares the shared cases, and warns if an added case failed. |
| Cases removed or edited | Refuses. Run the baseline version on the new suite and accept that run, or set `allow_case_changes = true` to leave them out: a warning at best, and a block in strict mode. |
| A critical case removed or edited, or a case that ran a critical check removed | Blocks, even with `allow_case_changes`. |

An edit is a change to a Promptfoo test's `vars`, `assert`, `threshold`, `options` or
`providerOutput`, or to a JSONL row's `case_version` or `expected`. Not noticed: edits inside a file
that a variable or assertion points to, a changed `assertScoringFunction`, and any edit in an
Inspect log. Variables generated at run time make every case look edited, so fix their values.

## 4. Run locally

```
uv run --project <path-to-evalid> evalid gate --config eval-gate.toml
```

| Exit code | Meaning |
|---:|---|
| 0 | Passed (`improved`, `equivalent`: within the margin both ways, or `non_inferior`: not worse by more than the margin), or passed with a warning: `inconclusive` (not shown safe, and not shown worse), a limit the runs can't settle, or something the comparison doesn't cover, such as removed, edited or failing added cases, or cached responses. |
| 1 | Blocked: `regressed`, a critical case failed, errored, is missing a repeat, or was removed, edited or not checkable for edits, new candidate errors or missing repeats that amount to a regression when counted as failures, repeated runs that support no verdict but fell by at least the margin, a latency, cost or score limit shown to be exceeded, or, with `block_on = "not_shown_safe"`, `inconclusive` (a limit included) or baseline cases that were left out or couldn't be checked for edits. |
| 2 | Invalid input: config or export problem. Nothing is written; the message says what to fix. |

**Which mode to use.** The default suits pull requests: it stops shown regressions and critical
failures without blocking harmless changes. It also lets real declines through on a small
suite, with a warning. In simulation, a 10-point decline on 60 cases was blocked 41% of the
time, and 91% on 200 cases ([DR-0055](../decisions/DR-0055-gate-policy.md)). Before a release,
use `block_on = "not_shown_safe"` on a larger suite.

**Critical checks** block on any failure of a named check, even in a case that passed, and when the
check gave no result or was removed, including by deleting the case. The names are your Promptfoo assertions' `metric`, or JSONL's
`checks`. Use them only for rules that hold every time: a check that fails once in 200 cases would
block about 63% of runs of a 200-case suite ([DR-0059](../decisions/DR-0059-fit-a-real-consumer.md)).

**Critical cases** block on any failure, error or missing repeat, even if the baseline failed
too. A case is critical if either run tags it. Tags come from Promptfoo's `metadata.tags` or
JSONL's `tags`; Inspect AI logs carry none.

Outputs: a Markdown report (settings, decision, drill-down, limits) and a JSON summary with
aggregate numbers only. Neither contains prompts or model outputs. The report's drill-down
lists **case IDs and tags**, so choose IDs and tags that are safe for whoever can read the
report. The JSON summary has no case IDs.

The two files are written together or not at all. A run first removes the outputs of any
earlier run, so a failed run never leaves an old report looking current. Output paths that
would overwrite an input, the config, or each other are rejected.

The local command contacts no network service, repository or hosted provider.

## 5. Run in GitHub Actions

**From another repository, use the [wheel recipe](../../examples/ci/README.md).** It pins the
exact Evalid build in the consumer's own repository.

### The reusable workflow

It has been tested locally but hasn't run on GitHub yet. A consumer calls it:

```yaml
jobs:
  eval-gate:
    uses: analyticTalesmith/evalid/.github/workflows/eval-gate.yml@<commit-sha>
    with:
      config: eval-gate.toml
      platform-ref: <commit-sha>   # required: pins the gate code, not just this file
      # suite-command: npx promptfoo eval --no-cache -c evals/promptfooconfig.yaml -o evals/candidate.json
```

The workflow needs no secrets and requests `contents: read` only. It exposes `verdict`,
`status` (`passed`, `warning` or `blocked`) and `passed` outputs, writes the settings and decision (no case IDs) to the job summary,
adds a warning annotation to the run when the gate passes with a warning, and
uploads the full report and summary as an artifact even when the gate blocks.

`suite-command` can only run offline or deterministic suites: the reusable workflow receives
no secrets, so a hosted model cannot authenticate inside it. To gate a hosted-model suite,
run it in an earlier job of the consumer's own workflow (with that project's approved
credentials and budget), upload the candidate export as an artifact, and download it before
calling the gate. The suite command runs the pull request's code in the same workspace as
the gate, so the gate's integrity depends on reviewing changes to the baseline, the config
and the suite like any other code.

## 6. Troubleshooting

| Message | Fix |
|---|---|
| `There is no baseline at` | Run the suite, then `evalid baseline accept`. |
| `The suite changed since the baseline` | See section 3. |
| `no longer matches its record`, `record is missing` | The baseline or its record changed after it was accepted. Restore them or accept again. |
| `run stopped early at HTTP` | The provider refused the calls. Fix the key or model name, and run the suite again. |
| ``must declare `margin` `` | Add `margin` to `[gate]`; the gate never picks one. |
| `Unknown keys in [gate]` | A typo; the message lists the allowed keys. |
| `has no metadata.case_id` | Give every Promptfoo test a stable `metadata.case_id`. |
| `--repeated was given, but no case ran more than once` | Remove `repeated = true`, or run the suite with `--repeat N`. |
| `repeated-run verdict needs at least 20 cases` (verdict inconclusive) | Add cases; repeats of a few cases cannot support a verdict. It blocks if the observed decline is at least the margin, and otherwise warns. |
| `Candidate runs missing` in the job summary | The candidate has fewer runs of some cases than the baseline. Rerun it, or, if it repeats less by design, set `candidate_repeats`. |
| `can't be checked` with a limit's name | A run has no usable latency, cost or score. Rerun without the cache, accept a baseline again if it is older than this feature (with a `--reason`, since the gate refuses the old one), or remove the limit. |
| `No case runs the critical check` | Fix the spelling in `critical_checks`. The name must be an assertion's `metric`, not a group's, and its weight not 0. |
| `aren't repeats of one run`, `isn't a repeat` | The `*` matched files from different models, prompts or versions of the suite. Move the others elsewhere. |
| `No case carries the critical tag` | Fix the spelling in `critical_tags`, or add the tag to the cases. |

Worked examples: [`examples/consumers/`](../../examples/consumers/README.md).
