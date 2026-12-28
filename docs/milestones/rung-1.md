# Rung 1 milestone cards

## Card 1 — Statistics core (Sprint 1)

**As a builder, I need** trustworthy interval and paired-comparison functions for evaluation results, **in order to** explain whether a system change likely improved, regressed, or remains uncertain.

### Acceptance

```gherkin
Scenario: Estimate a pass rate
  Given a non-empty set of binary outcomes
  When I calculate its pass-rate interval
  Then the result includes the observed rate, sample size, confidence level, and Wilson interval
  And the report states that the interval describes sampling uncertainty under its assumptions

Scenario: Compare paired binary outcomes
  Given baseline and candidate outcomes on the same cases
  When I calculate a paired comparison
  Then the result uses McNemar for binary outcomes and reports the discordant-case counts
  And it reports a seeded paired-bootstrap interval for the pass-rate difference
  And the interpretation names the null hypothesis and limitations

Scenario: Reject unpaired or misaligned outcomes
  Given baseline and candidate results have missing or mismatched case identifiers
  When I request a paired comparison
  Then the analysis fails with an actionable alignment error

Scenario: Compare paired numeric outcomes
  Given baseline and candidate scores on the same cases
  When I calculate a paired bootstrap interval
  Then the resampling unit is the case pair
  And the result reports the observed effect and interval without declaring practical value automatically

Scenario: Validate a method against a reference
  Given a published worked example or independent reference implementation
  When I run the same inputs through the statistics core
  Then the result agrees within the stated numerical tolerance
  And the source and assumptions are recorded
```

## Card 2 — Hosted reusable workflow (deferred)

**As a builder, I need** a reusable workflow that runs a consumer's deterministic eval suite and summarizes comparison evidence, **in order to** make repeatable evaluation part of a project's change process.

### Acceptance

```gherkin
Scenario: Run a public synthetic consumer suite
  Given a consumer repository with the documented input format and synthetic cases
  When the reusable workflow runs
  Then it executes the deterministic suite and statistics step without model API credentials
  And it exposes the report as a workflow artifact

Scenario: Detect a declared regression
  Given a candidate result that crosses the consumer's predeclared regression rule
  When the workflow evaluates the result
  Then the workflow reports failure with the measured evidence and rule
  And it does not silently choose or change a threshold

Scenario: Reuse the workflow in a second consumer
  Given a second project follows the documented input contract
  When its owner configures the reusable workflow
  Then it can run without copying or forking the workflow implementation
  And the report identifies the consumer's declared eval and comparison settings

Scenario: Handle missing or malformed results
  Given absent or malformed suite output
  When the workflow runs
  Then it fails with an actionable validation message
  And it does not present a partial result as a successful comparison

Scenario: Preserve the no-spend and privacy boundary
  Given synthetic/public inputs and no model secrets
  When the workflow runs on an eligible free GitHub Actions path
  Then it requires no billing account, payment method, paid upgrade, or usage charge
  And it uploads no private prompts, labels, or production data
```

### Status (2026-12-13): written and verified locally; not yet run on GitHub

Actions stay disabled until the repository is public ([DR-0004](../decisions/DR-0004-ladder-first-sequencing.md)); [DR-0007](../decisions/DR-0007-gate-command-and-reusable-workflow.md) records the design.

| Scenario | Local evidence | Still needs |
|---|---|---|
| Run a public synthetic consumer suite | `tests/test_workflows.py` runs the workflow's own gate command against a synthetic consumer; no secrets in the workflow | A GitHub run with the artifact upload |
| Detect a declared regression | `support-triage` example exits 1 as `regressed`; margin required in committed config, never chosen by the tool | — |
| Reuse the workflow in a second consumer | Two synthetic consumers with config and exports only; report lists consumer and settings | A real second repository |
| Handle missing or malformed results | Exit 2 with an actionable message and no outputs (all-or-nothing writes) | — |
| Preserve the no-spend and privacy boundary | No secrets or credentials; job summary has no case IDs; socket test shows no network use | Confirm free-tier run on GitHub |

**Not in this card:** publishing reports to Pages or posting PR comments until the workflow contract and public-data boundary are reviewed.
