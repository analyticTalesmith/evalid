# Evalid: product overview

What Evalid promises, what is built, what 1.0 needs and what is ticketed. Nothing here is built unless marked built. Name decision: [DR-0043](../decisions/DR-0043-product-name-evalid.md).

## 1. What the name promises

**Evalid** = eval + valid. It makes two promises, and the product already keeps both:

1. **Your change is real.** A ship verdict with an interval, or an honest "not enough evidence yet".
2. **Your eval is valid.** The judge agrees with people, the rubric is reliable, and the checks measure what they claim to.

Most eval tools run evals and show scores. Evalid is the layer that says whether those scores mean anything.

### Positioning

> For teams shipping LLM prompts, agents and judges, Evalid is the statistics layer for evals: it tells you whether a change is real and whether the eval measuring it can be trusted. Unlike eval runners and dashboards, it refuses to name a winner without enough evidence, and it never needs to see your prompts or outputs.

### Voice

The voice is the one the reports already use, written down so it stays consistent:

- **Precise:** every number has its n and an interval; terms match R and SPSS ([terminology](../terminology.md)).
- **Plain:** every report opens with what it means for a non-statistician ([DR-0037](../decisions/DR-0037-plain-language-reading.md)).
- **Honest about uncertainty:** "no difference was detected", never "they're the same"; "not worse by more than the margin" when only a decline is ruled out, and "equivalent" only when a gain of that size is ruled out too.
- **Refuses with a way forward:** a refusal always says what to do instead.
- **No hype:** no "AI-powered", no "accuracy guaranteed".

### The verdict

Evalid's recognizable output is its verdict. Use the same five words everywhere: CLI, reports, MCP tools, PR comments and badges.

| Verdict | Meaning | Color role |
|---|---|---|
| **improved** | The interval is entirely above zero | positive |
| **equivalent** | The interval is inside the declared margin on both sides | neutral-positive |
| **not worse** | The interval is above minus the declared margin | neutral-positive |
| **inconclusive** | Not enough evidence either way | neutral |
| **worse** | Evidence the candidate is worse | negative |

The exact rules differ by command and are set in each command's decision record; this table is the shared vocabulary, not a new rule. Today the code uses `improved`, `equivalent`, `non_inferior`, `regressed`, `inconclusive`, and `borderline` (when the exact test and the interval disagree). The rename should show users these five words, keep `borderline` as a qualifier, and keep the precise terms in the methods docs.

**The verdict badge** is the main brand asset: a one-line, shareable result for PRs and READMEs:

```text
evalid  improved  +23.3 pts [+12.1, +35.5]  n=60 paired
```

## 2. Feature completeness

"Complete" means Evalid answers the questions its users bring, through the surfaces they use, from the data they already have.

### The questions

| Question | Commands | State |
|---|---|---|
| **Is my change real?** | `compare`, `gate`, `means`, `repeated-measures`, `interaction`, `categorical`, `anova` | Built |
| **How many cases do I need?** | `plan` | Built for two conditions; multi-condition and interaction designs planned (US-54) |
| **Can I trust my judge?** | `agreement`, `judge`, `corrected-rate`, `bias`, `reliability`, `label` | Built (pass/fail judges); class-label judges planned (US-55) |
| **Is my eval suite any good?** | `item-analysis`, `irt`, `generalizability`, `validity`, `dif`, `invariance` | Built; check-level IRT diagnosis and judge severity planned (US-69, US-70) |
| **Is it fair?** | `fairness`, `disparity` | Built for pass/fail; scores, labels and intersections planned (US-52, US-53) |
| **Does it still hold?** (new model, over time, run to run) | `repeatability`, `drift`, `consistency` | Run-to-run repeatability (US-45, [DR-0048](../decisions/DR-0048-run-to-run-repeatability.md)), drift across scheduled runs (US-46, [DR-0049](../decisions/DR-0049-drift-across-scheduled-runs.md)), and asset × model consistency on a matrix the runner produces (US-47 and US-20, [DR-0051](../decisions/DR-0051-asset-effect-consistency-across-models.md), [DR-0050](../decisions/DR-0050-run-the-matrix-elsewhere.md)) built |
| **Did the agent's tuning really help?** | `holdout` | Built: sealed holdout (honest use), attempt counting and one verdict on several candidates (US-71, US-72, [DR-0052](../decisions/DR-0052-sealed-holdout-and-attempt-counting.md), [DR-0053](../decisions/DR-0053-several-candidates-in-one-holdout-verdict.md)) |
| **Which method do I use?** | `advise` | Built |
| **Can I build a benchmark?** | — | Planned (US-60 to US-68) |

**Biggest gap, "does it still hold?":** run-to-run repeatability, drift over time, and whether a skill still helps on a new model. That's the Opus 5.5 → 5.6 question, the one AI teams ask most. Repeatability (US-45), drift (US-46) and asset × model consistency (US-47, with US-20's matrix) are now built.

### The surfaces

| Surface | State | Gap |
|---|---|---|
| CLI and Markdown reports | Built | — |
| Machine-readable results | Built (`--json`, [DR-0044](../decisions/DR-0044-json-results.md)) | — |
| MCP server for agents | Built (`evalid mcp`, [DR-0045](../decisions/DR-0045-local-mcp-server.md)) | No `outputSchema` yet |
| CI gate | Built; the test suite passes on Linux | The workflows haven't run on GitHub yet |
| PR comment and badge | Built (`evalid badge`, `evalid comment`, [DR-0046](../decisions/DR-0046-verdict-badge-and-comment.md)) | Posting the comment is left to the workflow |
| Labeling tool | Built | Local only |
| Docs | README and per-example walkthroughs, read on GitHub | No docs site or `llms.txt`, by choice |

### The inputs

| Source | State |
|---|---|
| Promptfoo JSON | Built |
| CSV contracts (scores, ratings, outcomes, items) | Built |
| Inspect AI logs | Built for `compare`, `gate` and `means` ([DR-0047](../decisions/DR-0047-jsonl-and-inspect-inputs.md)); classification not yet |
| Generic JSONL (one record per case) | Built ([DR-0047](../decisions/DR-0047-jsonl-and-inspect-inputs.md)) |
| OpenAI Evals, DeepEval, Langfuse or Braintrust exports | Missing |
| Several Promptfoo exports as repeats of one suite | Built and tried on a real project ([DR-0059](../decisions/DR-0059-fit-a-real-consumer.md)) |

### Features for AI agents as users

These make Evalid the referee an agent uses before it claims a change helped. Items 1 (JSON verdicts, without typed refusal codes yet), 2, 3 and 4 are built; 3 and 4 as `evalid holdout` (US-71, [DR-0052](../decisions/DR-0052-sealed-holdout-and-attempt-counting.md)).

1. **JSON verdicts and typed refusals:** a fixed verdict word, the interval, n, and for a refusal a reason code and the fix.
2. **MCP server:** `advise`, `plan`, `compare`, `gate` and judge checks as tools.
3. **Sealed holdout:** the agent tunes on development cases; the verdict comes only from cases it never saw.
4. **Attempt counting:** variants tried against the same cases are recorded and shown beside each verdict. Holdout verdicts are tested at a Bonferroni-adjusted confidence over the verdicts allowed, and one verdict can test a shortlist of candidates, adjusted across them by Holm's procedure (US-72, [DR-0053](../decisions/DR-0053-several-candidates-in-one-holdout-verdict.md)). Attempts are not adjusted: the holdout removes their selection bias.
5. **Claim check:** a PR that says "improves X" must link a verdict that supports it.
6. **Budget-aware planning:** cases and runs needed, with an estimated model cost, before spending.

## 3. A proposed 1.0 cut

**Evalid 1.0 is complete when:**

1. **Renamed:** package, command and import are `evalid`; reports and docs use the name.
2. **Machine-readable:** every command can emit JSON with a stable, versioned schema and the five verdict words.
3. **Agent-ready:** a local MCP server exposes the main commands.
4. **Does it still hold:** US-20 (a model gateway, so one suite runs across models), US-45 (run-to-run repeatability), US-46 (drift over time) and US-47 (asset × model consistency), so "does my skill still help on the new model?" has one command.
5. **Agent integrity:** sealed holdout and attempt counting. Built (US-71, US-72, `evalid holdout`).
6. **Shareable:** the verdict badge and PR comment format.
7. **More inputs:** generic JSONL and Inspect AI logs.
8. **Proved on real data:** one real judge calibrated against the maintainer's own labels, and one real consumer (tried on a private project, [evidence](../../evidence/2026-12-26-first-consumer-trial/README.md)).
9. **Release basics:** a GitHub release with the wheel attached; merged to `main`, CI green on Windows and Linux, a secrets scan, and a README thorough enough to stand alone. No docs site or `llms.txt`: GitHub renders the Markdown docs, and the MCP server already describes each tool to agents.

**After 1.0:** check-level IRT, fairness for scores and labels, benchmark construction and cross-modal pipelines.

**Out of scope on purpose:** running models and storing traces (Promptfoo, Inspect, Phoenix and Langfuse do this), and dashboards for their own sake.

## 4. Ticketed follow-ups

- **Graded Inspect scores in `drift --add-run`:** the run reader needs a pass or fail, so `--metric score` refuses them ([DR-0058](../decisions/DR-0058-drift-alerts.md)).
- **npm advisories, 2026-12-31:** `npm audit` reports 6 (one high, in `ws`) in packages Promptfoo brings in for development, such as `minimatch`, `mongoose` and `ws`. None is in the wheel. `npm audit fix` updates the lock file; rerun the bundled suite afterward.
- **A smallest step for scores and costs in drift alerts:** a baseline that hardly varies alerts on tiny changes. Consider a declared minimum change.
- **Edited cases outside the gate and `compare`:** `holdout` and the other paired commands don't notice a case whose definition changed under the same ID ([DR-0062](../decisions/DR-0062-compare-follows-the-gate.md)).
- **Judge calibration and the gate:** decide whether an uncalibrated or poor judge, or the corrected pass rate, should warn or block, once a judge has been calibrated on real labels ([DR-0062](../decisions/DR-0062-compare-follows-the-gate.md)).
- **Refusals in the job summary:** when the gate refuses a run (exit 2), the reason is only in the step log.
- **Repeats and suite changes:** the gate refuses `repeated = true` when only added cases repeat, reports a lost repeat of a case with several definitions as an edit, and doesn't check added cases for missing repeats.
- **Unmeasurable limits hide other blocks:** a limit that can't be checked refuses the run (exit 2), so critical failures in the same run aren't reported. Decide whether to report both ([DR-0057](../decisions/DR-0057-gate-limits.md)).
- **Partly measured repeats:** a case with latency or cost on only some of its repeats counts as measured.
- **Unpriced models in `means`:** `means --metric cost` still reads the zero that Promptfoo exports for a model without a price as free.
- **Repeats in several files:** warn when the matched files cover different cases, and refuse a copy of a Promptfoo export that has no `evalId` (US-77 review).
- **Story map:** US-72 to US-78 aren't on it yet.
- **Stop a run early when the answer is clear:** could save many calls, but needs a sequential design that keeps false positives at their stated rate (DR-0061).
- **Tail latency in the gate:** the latency limit covers the typical case, so a slowdown in a few cases can read as within it ([DR-0057](../decisions/DR-0057-gate-limits.md)).
- **MCP writes through a swapped parent folder:** place reports with directory handles where the system offers them, closing the last check-then-write gap ([DR-0045](../decisions/DR-0045-local-mcp-server.md)).
- **Declared classes under the label rule:** check `--classes` and the reject and unknown labels with the shared label rule, so a class no input could match is refused up front ([DR-0047](../decisions/DR-0047-jsonl-and-inspect-inputs.md)).
- **A literal `\u` in a CSV label** shows the same as an escaped character; mark escapes distinctly or escape every backslash ([DR-0047](../decisions/DR-0047-jsonl-and-inspect-inputs.md)).
- **Name the candidate in holdout badges and PR comments:** with several candidates the envelope's verdict is the best candidate's word; say which, and mark a worse reading as descriptive ([DR-0053](../decisions/DR-0053-several-candidates-in-one-holdout-verdict.md)).
- **Several candidates with repeated runs:** find a skew-robust interval (Johnson's or Hall's transformed t, or a bootstrap-t with a variance floor). Simulate it in both skew directions and at the non-inferiority boundary, then allow `--repeated` with several candidates ([DR-0053](../decisions/DR-0053-several-candidates-in-one-holdout-verdict.md), amendment of 2026-12-22).
- **Score bootstrap resolution at holdout levels:** the score interval in holdout reports is still a percentile bootstrap. At 99.6% and a low `--bootstrap-iterations`, its limits rest on very few resamples. It is descriptive, not the verdict, but needs a guard or a larger default.
- **Typed refusal reason codes** in the JSON error envelope, each with its fix ([DR-0044](../decisions/DR-0044-json-results.md)).
- **Inspect AI logs for `classification compare`**, reading the scorer's `answer` as the prediction ([DR-0047](../decisions/DR-0047-jsonl-and-inspect-inputs.md)).
- **Thomas and Hultquist's ICC(1) interval** for cases with unequal runs in `repeatability`, in place of the approximate F interval with Searle's n₀ ([DR-0048](../decisions/DR-0048-run-to-run-repeatability.md)).
- **Record what ran in every report read from a runner export** (`compare`, `means`, `repeated-measures`), not only `consistency` ([DR-0050](../decisions/DR-0050-run-the-matrix-elsewhere.md)).
- **Inspect AI logs as a model matrix**, one log per model with `--file-factor` ([DR-0050](../decisions/DR-0050-run-the-matrix-elsewhere.md)).
- **A `--design same|different` flag for `consistency`**, to override the detected design when case ids coincide by accident; a warning covers it for now ([DR-0051](../decisions/DR-0051-asset-effect-consistency-across-models.md)).
- **Provider ids with `@` or several `/`** (`vertex:claude-3-5-sonnet-v2@20241022`, `fireworks:accounts/fireworks/models/…`, `cloudflare-ai:chat:@cf/…`, `ollama:chat:hf.co/…`) are refused unless labeled; allow them without letting `user:pass@host` through ([DR-0050](../decisions/DR-0050-run-the-matrix-elsewhere.md)).
- **REML τ² and the Knapp-Hartung adjustment** for consistency studies with very few models ([DR-0051](../decisions/DR-0051-asset-effect-consistency-across-models.md)).
- **MCP `outputSchema`:** declare the `evalid.result.v2` schema on every tool, so 2025-06-18 clients can validate `structuredContent`.
