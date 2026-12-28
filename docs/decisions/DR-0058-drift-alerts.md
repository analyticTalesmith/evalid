# DR 0058: Drift alerts for scheduled runs

- **Status:** accepted
- **Date:** 2026-12-25
- **Applies to:** US-76. Extends [DR-0049](DR-0049-drift-across-scheduled-runs.md).

## The question

`drift` finds a shift in nightly runs but always exits 0, so a scheduled job can't raise an alarm, and its series file is built by hand. What should fail the job, and how do runs get into the series?

## Decision

```
evalid drift --data evals/nightly.csv --add-run out/nightly.json --metric pass_rate
             --baseline-runs 20 --alert-on below
```

### The alert

1. **`--alert-on below|above|either` exits 1 when the latest run is beyond a limit of the XmR or the EWMA chart on that side.** Without it, `drift` exits 0 as before. The side has no default: below is worse for a pass rate and better for a latency.
2. **Only the latest run counts.** Otherwise one old signal would fail every later job. The EWMA remembers earlier runs, so with an alert set each run is capped at the XmR limits before it enters the EWMA. Without the cap, one very bad night kept a recovered suite red for days. A lasting two-sigma drop alerts on 98% of later nights, but a one-sigma drop on only 49%, so a green night doesn't mean it recovered.
3. **The trend test never alerts.** Testing a growing series again each night would raise far more false alarms than its level says.
4. **Too few runs isn't a failure.** Until there is a run after the baseline, the command says how many runs it has and exits 0.
5. **A pass rate's σ̂ is never less than one case.** In a steady suite the baseline hardly varies, so without this one flaky case alerts.
6. **A baseline that never varied has no noise to set limits from,** and DR-0049 refuses it. With an alert set, that would fail a perfectly stable job forever. For a pass rate, item 5 settles it. For the other metrics, a latest run with the baseline's value is quiet, and one that differs on the chosen side alerts, with a message that says why.

### Adding runs

7. **`--add-run` adds one row per run to the series file.** The columns are `run_at`, `value`, `metric`, `suite`, `cases` and `unmeasured`. There are no prompts, outputs, case IDs or model names. `suite` is a hash.
8. **The value** is a mean over cases, after averaging each case's repeats: the pass rate, score or cost. Latency is a geometric mean, so one cold start doesn't decide it (DR-0057).
9. **The time** comes from the run. JSONL has none, so `--run-at` gives it.
10. **Refused, with nothing recorded:** responses from a cache (they hide drift); a run that stopped early; more than 5% of the cases or of their repeats unmeasured (the rest are a different suite); a run whose cases, checks, repeats, prompt or models differ from the last row's; and a run older than the last row, which could change the declared baseline.
11. **Adding a recorded run again changes nothing.** Rerunning the whole job runs the suite again, which is a new run and a second row.
12. **MCP callers can't add runs.** The series is the user's file, and DR-0045 keeps agents from changing those.

## Reason

US-76 asks for a job that fails by itself and stays quiet when nothing changed. Alerting on the worse side follows DR-0055: staying the same or getting better passes.

**False alarms come more often than either chart's run length suggests,** because either chart can fire and the limits are estimated. In simulation with nothing changed, at least one alert on one side came within 30 runs in 17% of series with 20 baseline runs, 14% with 30, and 27% with 8. Alerting on both sides gave 29% with 20. With 20 baseline runs, a lasting two-sigma drop alerted within 7 runs in 95% of series, and a one-sigma drop in 45%.

**Steady suites needed items 2 and 5.** With the plain charts, a suite of 60 cases with one or two flaky ones alerted within 30 nights in 46% to 85% of series. With the alert's rule none did, and a lasting drop of two cases still alerted within 7 nights in every one. The cost is that a lasting drop of one case is found slowly: within 7 nights in at most 37% of the simulated suites, against up to 100% before.

## Alternatives

- **Read a folder of exports each night.** Rejected: the job would have to keep every export, and exports hold prompts and outputs.
- **Alert on any signal since the baseline.** Rejected: see item 2.
- **Require two signals in a row.** Fewer false alarms, but a one-night failure would never alert. `--ewma-width` already trades one for the other.
- **Count errored cases as failures.** Rejected: an outage would look like drift. Few errors are left out and counted; many are refused.
- **Half a case as the smallest σ̂.** Rejected: with five cases that fail one time in ten, 45% of series still alerted within 30 nights, against 2% with one case.
- **Put the settings in a config file like the gate's.** Deferred until someone needs several series in one job.

## Limits

- **An intended change needs a new series:** a new prompt, suite or model. What the hash notices depends on the format:

  | Format | Cases and repeats | Edited checks | Model | Prompt |
  |---|---|---|---|---|
  | Promptfoo | Yes | Yes | Yes | Yes, if the export records `promptId` |
  | Inspect | Yes | No | Yes | No |
  | JSONL | Yes | With `case_version` | No | No |

  It never sees edits inside files a test names.
- **Unmeasured cases move the value.** Up to 5% may be missing, which can hide or imitate a small shift. The report shows how many.
- **A decline during the baseline becomes part of it.** Look over the baseline before relying on the alerts.
- **A score, cost or latency that hardly varies in the baseline alerts far more often,** since only a pass rate has a smallest step.
- **Inspect logs with graded scores** are refused, because the run reader needs a pass or fail.
- **After a shift you accept,** delete the rows before it. The rows after it start the new baseline.
- The simulation assumes independent runs. Correlated runs alarm more often.

## Evidence

[evidence/2026-12-25-drift-alerts](../../evidence/2026-12-25-drift-alerts/README.md), `tests/test_drift_alerts.py`.

## Revisit when

A real nightly series shows a different false-alarm rate; or a job needs several metrics.

## Amendment, 2026-12-26: the model a project's own code picks

The table above says Promptfoo runs show a changed model. That held only when the provider's id or label changed. A project whose own provider picks the model exports the same id and label for every model. The hash now includes `response.metadata.model` when the provider records it ([DR-0059](DR-0059-fit-a-real-consumer.md)); otherwise the change still can't be seen.
