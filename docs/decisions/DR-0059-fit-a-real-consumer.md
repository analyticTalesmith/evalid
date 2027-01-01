# DR 0059: Critical checks, recorded models and repeats in several files

- **Status:** accepted
- **Date:** 2026-12-26
- **Applies to:** US-77. Extends [DR-0055](DR-0055-gate-policy.md), [DR-0056](DR-0056-gate-in-a-real-pipeline.md) and [DR-0058](DR-0058-drift-alerts.md).

## The question

A trial on a private note-taking project, the first real consumer ([evidence](../../evidence/2026-12-26-first-consumer-trial/README.md)), found that the gate didn't fit how it is set up. Its must-never-fail rules are named checks that run on every case, not a few critical cases. Its own code chooses the model, so the export's provider is always `local`. It saves each repeat as its own file.

## Decision

### Critical checks

1. **`critical_checks` in the gate config lists named checks, and one failure blocks,** even if the baseline failed it too. For Promptfoo the name is the assertion's `metric`. JSONL rows can give `checks`, an object of names with `true`, `false` or `null` (not run). Inspect logs give none.
2. **The check's own result counts, not the case's.** A Promptfoo test with a `threshold` can pass while a check in it fails.
3. **A check that gave no result blocks too:** a case with an error, a missing repeat, or a runner that stopped at the first failure. So does a check removed from a case, even with `allow_case_changes`, because deleting the check would otherwise clear it.
4. **A case that is removed doesn't block by itself,** unlike a critical case: it is refused, or left out with a warning under `allow_case_changes`. A critical check often runs on every case, so blocking on any removal would make that setting useless. But if no case runs the check any more, the gate blocks. An edited case that fails the check still blocks.
5. **A name that no case runs is refused.** So are a group's own name, whose result Promptfoo doesn't name, and a check of weight 0, which Promptfoo exports as passed whatever it found.
6. **Names come from the test's definition, never from the results,** and a name with a `{{template}}` is left out, so case text can't reach a report or a baseline.

### Recorded models

7. **When a Promptfoo response records `metadata.model`, Evalid uses it** in place of the provider's label or id: in reports, in the baseline's record and in the hash `drift` compares. A name that may be a path, URL, account or credential is hashed but not shown, and the baseline's record keeps the hash, so a change is still noticed.
8. **The gate warns when the baseline's and candidate's models differ, and doesn't block.** A model upgrade is often the change under test.
9. **An error row records no model,** so it is ignored unless every row of that provider lacks one.

### Repeats in several files

10. **A `*` in a run's file name reads every file it matches as repeats of one suite,** such as `runs/run-*.json`. It works for `gate`'s candidate, `baseline accept`, `compare`, `means`, `repeatability`, `holdout` and `drift --add-run`. The gate and `compare` reports say how many files matched.
11. **Files that aren't repeats are refused:** the same run twice, a different model, provider or prompt, or a case with different inputs or checks, or files in different formats. JSONL records none of these except a case's `case_version` and `expected`, so for JSONL keeping the files apart is up to you. `**` is refused, because it means different things in different Python versions.
12. **In a gate config only `candidate` can have a `*`,** and every file it matches must be inside the repository. The pattern may not match the baseline, the config or an output, nor a link to one.

## Why a pattern

Listing files needs an edit for each run, and a folder would have to skip files such as that project's `summary.json` by guessing. A pattern works the same on every command, and in PowerShell, which doesn't expand `*` for a program. **Quote it in other shells.** Otherwise the shell passes separate files, and `drift --add-run` would add a row for each.

## Alternatives

- **Turn checks into tags.** Rejected: every case runs the check, so every case would be critical for every reason.
- **A statistical test per check.** Rejected for critical checks: on a small suite, a rare failure would pass. A named check that may sometimes fail belongs in the pass rate.
- **Name the field that holds the model in the config.** Rejected for now: `metadata.model` is what the first project uses. Reconsider when one uses something else.
- **Block on a changed model.** Rejected: see item 8.

## Limits

- **Only for checks that hold every time.** With a check that fails once in 200 cases, a 16-case suite would block about 8% of runs, and a 200-case suite about 63%.
- A Promptfoo drift series whose responses record a model has to start again once, because its hash now includes the model. Other series are unaffected.
- Matched files that cover different cases are merged without a warning. The gate then finds missing runs, but only against a fuller baseline.
- A model is known only if the provider records it. Evalid can't tell whether the name is true.
- A baseline accepted before this change has no checks and may name the provider instead of the model. Until it is accepted again, the gate may warn that the model changed, and can't notice a removed check unless the case's definition shows it.
- A provider that picks among several models can record a different set each night, and then `drift` refuses the run.

## Amendment, 2026-12-31: a removed case blocks

[DR-0062](DR-0062-compare-follows-the-gate.md) reverses item 4. Deleting a case that ran a critical check now blocks, even with `allow_case_changes`. Otherwise a change could break a case and delete it, with only a warning. The cost item 4 named is accepted: where a critical check runs on every case, removing any case needs a new accepted baseline.
