# Gate pull requests in your own repository

[eval-gate.yml](eval-gate.yml) runs your Promptfoo suite on each pull request and gates it with Evalid. It installs Evalid from a wheel you commit, so it needs no access to the Evalid repository, no package index for Evalid and no token.

## Set it up

1. **Download the wheel** from Evalid's [latest release](https://github.com/analyticTalesmith/evalid/releases/latest) and commit it to your repository as `tools/evalid-<version>-py3-none-any.whl`. Keep one version there.

2. **Pin Promptfoo** in your repository's `package.json` and commit the lock file.
3. **Write `eval-gate.toml`** at the repository root. The [runbook](../../docs/runbooks/consumer-gate.md) explains every setting.

   ```toml
   name = "my-project"

   [gate]
   baseline  = "evals/baseline.jsonl"
   candidate = "out/candidate.json"
   report    = "out/gate-report.md"
   summary   = "out/gate-summary.json"
   margin    = 0.05
   ```

4. **Run the suite on your main version and accept it as the baseline**, then commit `evals/baseline.jsonl` and `evals/baseline.jsonl.record.json`. Neither holds prompts or outputs. The record shows your providers' labels.

   ```
   npx promptfoo eval --no-cache -c promptfooconfig.yaml -o out/candidate.json
   evalid baseline accept
   ```

5. **Copy `eval-gate.yml`** to `.github/workflows/`. Add `out/` to `.gitignore`.

## What happens

| The suite step | The gate step | The check |
|---|---|---|
| Some tests fail | Runs and decides | Green or red by the gate's rule |
| Promptfoo crashes | Doesn't run | Red |
| Promptfoo stops early, such as on a bad API key | Refuses the partial run | Red |

**A hosted model needs its key** in the suite step's `env`, from your repository's secrets. Pull requests from forks don't receive secrets. Every pull request then spends on model calls: [work out the cost first](../../docs/runbooks/affordable-ci.md), and set a limit with the provider.

**The comment** is written to `out/comment.md` and uploaded with the report. To post it, add a step with `gh pr comment --body-file out/comment.md`, which needs `pull-requests: write`.

## Watch for drift every night

[drift-nightly.yml](drift-nightly.yml) runs the suite on a schedule and fails when the latest run has drifted to the worse side ([DR-0058](../../docs/decisions/DR-0058-drift-alerts.md)). Use it for a hosted model that can change without notice.

1. Do steps 1 and 2 above, then copy `drift-nightly.yml` to `.github/workflows/`.
2. Set `METRIC`, `ALERT_ON` (the side that is worse) and `BASELINE_RUNS` in it. Add your provider's key to the suite step's `env`.

Each night adds one row to `evals/nightly.csv`, and a second job commits it. That job is the only one that can write to the repository, and it runs only git. If your default branch is protected, let the workflow push to it or point both jobs at another branch.

| The night | The check |
|---|---|
| The first 20 runs | Green, while the baseline is collected |
| No signal, or one on the better side | Green |
| Beyond a limit on the worse side | Red, with the reason as an annotation and the chart in the job summary |
| The run stopped early, or over 5% of cases or repeats errored | Red, and nothing is recorded |

**Expect some false alarms.** In simulation with 20 baseline runs and no change, up to one series in six alerted at least once in 30 nights. Steady suites did so far less often.

**Look over the first 20 runs** before you rely on the alerts: a decline among them becomes part of the baseline.

**Rerunning a red night** runs the suite again and adds a second row. A lasting drop alerts most nights, but a small one only some, so one green night doesn't mean it's over.

**With fewer than 20 cases,** a single case with only errors is over the 5%, so that night isn't recorded.

**Start a new series** (delete the file) when you change the prompt, suite or model on purpose. For a Promptfoo suite, Evalid refuses the run if you forget. If you accept a shift, delete the rows before it instead; the rows after it become the new baseline.

## Checked how

[tests/test_ci_recipe.py](../../tests/test_ci_recipe.py) runs both workflows' own steps on Linux with an installed wheel and real Promptfoo (its `echo` provider, so no model). They haven't run on GitHub itself yet.
