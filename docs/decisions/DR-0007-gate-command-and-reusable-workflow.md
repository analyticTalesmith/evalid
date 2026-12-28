# DR-0007: One gate command; the reusable workflow is a thin wrapper

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** rung-1 card 2 (reusable workflow), US-22 consumer contract

## Decision

1. Gating lives in one CLI command, `eval-platform gate --config eval-gate.toml`. It reads a consumer's committed config, compares the baseline and candidate exports, writes a Markdown report and a JSON summary, and exits 0 (shown safe), 1 (blocked) or 2 (invalid input). Run locally, it is the local gate.
2. The **margin is required** and lives in the committed config. That is how "declared before results" is made checkable: it is in version control before the run, and the tool never picks a threshold itself. Unknown config keys are rejected so a typo cannot silently drop a setting.
3. The reusable GitHub workflow (`.github/workflows/eval-gate.yml`, `on: workflow_call`) only checks out code, optionally runs the consumer's suite command, calls the gate command, and uploads the report. When `GITHUB_OUTPUT` and `GITHUB_STEP_SUMMARY` are set, the gate command writes the verdict output and the step summary itself, so the workflow contains no analysis logic in shell.
4. Workflow hygiene: `permissions: contents: read`, no secrets, every action pinned to a full commit SHA, caller inputs passed to shell only through `env:`, credentials not persisted. Tests parse the YAML and enforce these rules.
5. PyYAML is a development-only dependency, used only to parse the workflow in those tests.
6. Outputs are all-or-nothing: the gate removes the previous run's outputs, analyses, then writes the report and summary together; output paths that overlap an input, the config or each other are rejected. The CI job summary shows settings and the decision only; case IDs and tags stay in the uploaded report.
7. `platform-ref` is a required workflow input, so a consumer pins the gate code as well as the workflow file.

The gate's integrity depends on code review: a pull request can change its own baseline, config or suite command. The gate makes a change's evidence visible and consistent; it does not defend against a contributor who edits the evidence.

Actions stay disabled on the private repository (DR-0004), so the workflow is verified by local tests, not by a GitHub run.

## Reason

One implementation means the local result and the CI result cannot drift. A config file in the consumer's repo makes the margin and settings reviewable in the same pull request as the change being judged.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Analysis logic in workflow shell steps | No new command | Untestable locally; drifts from the CLI; shell portability issues |
| **Gate command plus thin workflow** | Same behavior locally and in CI; testable on Windows and Linux | One more CLI command and config contract to maintain |
| Margin as a workflow input | Simple to set | Lives in the caller's workflow, easy to change after seeing results; not part of the eval's own config |

## Consequences

- Consumers commit `eval-gate.toml` and call the reusable workflow, or run the command locally.
- PR comments and Pages publishing remain out of scope until the repository goes public and the public-data boundary is reviewed.

## Revisit when

The repository goes public and the workflow can be verified on GitHub, or a consumer needs several gates (multiple suites) in one config.

## Amendment, 2026-12-25

[DR-0055](DR-0055-gate-policy.md) changes the gate's pass rule. By default `inconclusive` exits 0 with a warning. Regressions and critical failures exit 1, and so do two cases DR-0055 describes: new candidate errors or missing repeats that amount to a regression, and repeated runs that support no verdict but fell by at least the margin. `block_on = "not_shown_safe"` keeps the rule in Decision 1.

## Amendment, 2026-12-25: a real pipeline

[DR-0056](DR-0056-gate-in-a-real-pipeline.md) lets the candidate have cases the baseline lacks, refuses removed and edited cases unless the config allows them, adds accepted baselines, and stops Promptfoo's failing-test exit code from ending the workflow before the gate. Its wheel recipe is the way to gate another repository while this one is private.
