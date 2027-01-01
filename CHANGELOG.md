# Changelog

All notable changes to evalid. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.0] - 2026-12-31

### Changed

- **Breaking for scripts that read the JSON:** `--json` writes `evalid.result.v2`, which has the new verdict `equivalent` and a `warnings` list. `badge` and `comment` still read v1 files.
- `compare` counts the candidate's new errors as failures in a second verdict, shown as a warning. `--gate` exits 1 unless both verdicts pass. It used to pass a candidate whose errors amounted to a regression (US-79, [DR-0062](docs/decisions/DR-0062-compare-follows-the-gate.md)).
- `compare` refuses cases edited under the same ID and runs that stopped early, as `gate` does, and warns when the candidate has fewer runs than the baseline. A blocked `compare --gate` makes a badge that says "blocked".
- A new verdict, `equivalent`: the interval lies within the margin on both sides. Results that read `non_inferior` or `not_worse` may now read `equivalent`; the gate passes both.
- `gate` blocks when a case that ran a critical check is deleted, even with `allow_case_changes`.
- `review runs` refuses to overwrite existing files.

### Added

- `evalid plan` shows the calls and cost of a study: `--repeats`, `--saved-baseline`, `--judge-calls`, `--price-per-call` and `--judge-price-per-call`. With `--budget` or `--max-calls`, it says how many cases fit and what they can detect (US-78, [DR-0061](docs/decisions/DR-0061-calls-and-cost-of-a-plan.md)).
- A guide to [keeping evals in CI affordable](docs/runbooks/affordable-ci.md).

## [0.2.0] - 2026-12-29

### Changed

- `gate` accepts candidates with added cases and compares the shared ones. It now refuses cases edited under the same ID, as it does removed ones; `allow_case_changes = true` leaves both out, with a warning, or a block in strict mode. Cached candidate responses and added cases that don't pass warn too ([DR-0056](docs/decisions/DR-0056-gate-in-a-real-pipeline.md)).
- `gate` blocks on `regressed` and passes `inconclusive` with a warning. Set `block_on = "not_shown_safe"` for the earlier rule. New candidate errors, or repeats missing from the candidate, now block too if counting them as failures shows a regression ([DR-0055](docs/decisions/DR-0055-gate-policy.md)).
- `compare --repeated` and `gate` with `repeated = true` now use a paired t interval on per-case pass-rate differences instead of a case-level percentile bootstrap. The bootstrap's lower limit missed more often than its level on few cases, which produces false improvement claims: 4.4% against 2.5% on 20 cases at 95% when most cases nearly always pass. Reported intervals for repeated runs change, and `--bootstrap-iterations` and `--seed` no longer affect their verdict ([DR-0054](docs/decisions/DR-0054-paired-t-interval-for-repeated-runs.md)).
- Renamed to **Evalid**: the package, the `evalid` command, the `evalid-demo` command and the `evalid` import replace `eval-platform` and `eval_platform` ([DR-0043](docs/decisions/DR-0043-product-name-evalid.md)). Local state moves from `.eval-platform/` to `.evalid/`.
- The core install has no dependencies. OpenTelemetry moved to the `demo` extra used by `evalid-demo`.
- Extras have upper bounds.
- The sdist carries only the source and build files.

### Added

- `evalid review prepare` and `review runs`: mix two versions' outputs for blind labeling, then turn the labels into the runs `compare` reads ([DR-0060](docs/decisions/DR-0060-hand-labels-to-compare.md)).
- `critical_checks` in the gate config: named checks that must pass on every case that runs them. JSONL rows can give `checks` (US-77, [DR-0059](docs/decisions/DR-0059-fit-a-real-consumer.md)).
- The model a Promptfoo response records (`metadata.model`) is shown in place of the provider's label. The gate warns when it changed, and `drift` refuses the run. A Promptfoo drift series whose responses record a model has to start again once (US-77).
- A `*` in a run's file name reads every matching file as a repeat, such as `runs/run-*.json` (US-77).
- `drift --alert-on below|above|either`: exits 1 when the latest run is beyond a limit on that side. `drift --add-run` records a run as one row of the series, without prompts or outputs. `examples/ci/drift-nightly.yml` does both every night (US-76, [DR-0058](docs/decisions/DR-0058-drift-alerts.md)).
- `[gate.limits]` in the gate config: `latency_increase`, `cost_increase` and `score_decrease`. The gate blocks when the runs show a limit exceeded, and warns when they can't settle it. Accepted baselines keep latency and cost (US-75, [DR-0057](docs/decisions/DR-0057-gate-limits.md)).
- `evalid baseline accept`: makes the gate's candidate its new baseline, as JSONL without prompts or outputs, with a record of when, which commit and which models (US-74, DR-0056).
- `examples/ci/`: a GitHub Actions workflow that gates another repository with a committed Evalid wheel.
- `case_version` in JSONL rows, so the gate can notice an edited case.
- `critical_tags` in the gate config: any candidate failure, error or missing repeat on a case with one of these tags blocks. `candidate_repeats` declares a candidate that repeats cases less than its baseline. The gate's outputs, badge and comment now show `passed`, `warning` or `blocked` with the reasons, and in GitHub Actions a warning adds an annotation (US-73).
- `holdout verdict` on several candidates: `--candidate` can be repeated, and the candidates share the verdict's error rate by Holm's procedure, or with a margin a graphical procedure that tests non-inferiority before improvement (US-72, DR-0053). The verdict counts once. A shortlist needs pass/fail runs for now; `--repeated` takes one candidate.
- `evalid holdout`: a sealed holdout and attempt counting for agent tuning. `holdout split` draws development and held-out cases once and seals the split; `holdout attempt` compares on development cases and logs each attempt; `holdout verdict` compares on held-out cases at a Bonferroni-adjusted confidence over the verdicts allowed, and refuses once they are used ([DR-0052](docs/decisions/DR-0052-sealed-holdout-and-attempt-counting.md)).
- `evalid consistency`: whether one asset (prompt, skill, workflow) helps three or more models by the same amount. Per-model effects, the asset × model interaction, the between-model standard deviation of the effect with a Q-profile interval, and a sign-change test; on separate cases, Cochran's Q, I² and Gail and Simon's test ([DR-0051](docs/decisions/DR-0051-asset-effect-consistency-across-models.md)).
- Reading a models × prompts matrix from one Promptfoo export now records what ran: each provider's id, temperature and seed, the Promptfoo version and run time, and cached responses, with a warning when any are cached ([DR-0050](docs/decisions/DR-0050-run-the-matrix-elsewhere.md)).
- `evalid drift`: whether scheduled runs of a fixed suite have shifted or trended. Individuals (XmR) and EWMA charts with limits from the baseline's moving range and stated in-control run lengths, and Mann-Kendall's trend test with the Hamed-Rao correction for serial correlation and Sen's slope per day ([DR-0049](docs/decisions/DR-0049-drift-across-scheduled-runs.md)).
- `evalid repeatability`: run-to-run repeatability of one configuration. Pass, fail and label outcomes get the share of cases whose runs all agree and Fleiss' kappa; numbers get the within-case SD, ICC(1) and the repeatability coefficient, with the runs per case needed for a target precision ([DR-0048](docs/decisions/DR-0048-run-to-run-repeatability.md)).
- JSONL and Inspect AI logs (`.eval` and `.json`) as inputs to `compare`, `gate`, `means` and `classification`, with `--scorer` for Inspect logs with several scorers ([DR-0047](docs/decisions/DR-0047-jsonl-and-inspect-inputs.md)).
- `evalid badge` and `evalid comment`: a verdict badge (SVG or text) and a pull-request comment from a saved `--json` result ([DR-0046](docs/decisions/DR-0046-verdict-badge-and-comment.md)).
- `evalid mcp`: a local MCP server over stdio, one tool per analysis command, each returning the `evalid.result.v1` JSON ([DR-0045](docs/decisions/DR-0045-local-mcp-server.md)).
- `--json PATH` (or `--json -` for standard output) on every analysis command: a versioned JSON envelope (`evalid.result.v1`) with a four-word verdict, the report's plain-language readings and the full result ([DR-0044](docs/decisions/DR-0044-json-results.md)).
- The MIT license.
- A rewritten README that walks through installing, setting up evals and choosing an analysis, and a getting-started example run on a local model (`examples/getting-started/`).
- `evalid --version`.
- Exit code 3 for an internal error and 130 for an interrupt, so CI can tell a crash from a blocked gate (DR-0039).
- The labeling page now ships inside the wheel; `label` refuses to start without it.
- `scripts/smoke_wheel.py`, which builds, installs and runs the package in a fresh environment.
- Mutation testing with mutmut on Linux and WSL (DR-0041), and about 2,500 lines of edge-case tests from its survivors.
- `SECURITY.md`: how to report a vulnerability privately.
- Static security analysis (DR-0042): ruff's security rules on every lint, and `scripts/security_scan.py` for Semgrep, zizmor, pip-audit and npm audit.

### Security

- Trust boundaries for a local release (DR-0038): gate paths confined to their repository, report escaping, no report over an input, an allowlisted environment for Promptfoo.
- The local Ollama client ignores proxy settings and refuses redirects, which could otherwise send a prompt to, or take an answer from, another host. It and the trace exporter connect only to the loopback address they checked (DR-0042).

### Fixed

- Very small p-values are no longer reported as exactly 0: Spiegelhalter's calibration test on every Python version, and `preference` pairs and the `drift` trend test before Python 3.14.
- The gate workflow no longer stops at Promptfoo's failing-test exit code before the gate can run (DR-0056).
- Holdout readings with `--repeated` use a paired t interval on per-case pass-rate differences instead of a percentile bootstrap, which claimed false improvements at up to three times its level on few cases at the confidence levels verdicts use. The t interval narrows that gap but doesn't close it when a few cases break badly ([DR-0053](docs/decisions/DR-0053-several-candidates-in-one-holdout-verdict.md)).
- Through MCP, a report the server can't place no longer throws away the result: the reply keeps the command's result and exit code, with `report_not_written` saying why. A holdout verdict is no longer spent without the agent seeing it ([DR-0045](docs/decisions/DR-0045-local-mcp-server.md)).
- Reports no longer round a confidence level to a whole percent: `--confidence 0.975` printed "98% interval"; it now prints "97.5% interval".
- With `--file-factor`, a prompt now keeps its number across files: two exports that list their prompts in a different order no longer pair the wrong prompts. Exports without `promptId` are refused when prompts must be matched across files (DR-0034 amendment).
- Case ids, tags and labels with invisible or direction-changing characters (zero-width spaces, bidirectional overrides, line separators, DEL and C1 controls) are refused by every reader, and any that reach a report are shown as `\uXXXX` (DR-0047 amendment).
- In MCP mode a report is placed with an exclusive create, so a file or link that appears at the target while the command runs is never replaced or followed; the record holds the hash of the bytes written (DR-0045 amendment).
- `repeatability` refuses `--bootstrap-iterations` and `--seed` for numeric values, which ignored them (DR-0048 amendment).
- Reading a Promptfoo export with several providers no longer splits each prompt into one level per provider: prompts are numbered by `promptId` (DR-0034 amendment). A provider with no label and an id that may be a path, URL, command or credential is now refused, with a request to label it.
- Two providers or prompts that share a name in one Promptfoo export are refused rather than averaged as repeat runs, and so is a multi-provider export without `promptId`.
- `repeated-measures` no longer fails with a meaningless distribution error when very few cases are complete: the Huynh-Feldt ε never falls below Greenhouse-Geisser's.

## [0.1.0]

The first local version: comparisons, gates, judge calibration, agreement and reliability, measurement models, categorical and continuous comparisons, classification reports and analysis guidance. See `docs/architecture-journal.md` for the decisions behind each.
