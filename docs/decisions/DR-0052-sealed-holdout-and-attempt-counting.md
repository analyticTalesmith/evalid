# DR 0052: A sealed holdout and attempt counting for agent tuning

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** US-71, item 5 of the 1.0 cut ([evalid.md](../product/evalid.md), section 3). Reuses `compare` ([DR-0044](DR-0044-json-results.md) verdicts) on a subset of cases.

## The question

An AI agent tuning a prompt or skill can try dozens of variants against the same eval cases and keep the best. The best of many tries on one set of cases overstates the improvement: some of it is luck that fits those cases (selection bias, the "winner's curse"; Cawley and Talbot 2010 for model selection). How does Evalid give a verdict that the agent's search could not have inflated?

## Decision

**A split, made once, and sealed for honest use** (the maintainer's choice):

- `evalid holdout split` reads the case ids from a run file (Promptfoo, JSONL or Inspect), draws a holdout of the given fraction at random with the given seed, and writes a manifest: the development ids, the holdout ids, the seed, the fraction, the number of holdout verdicts allowed, the family confidence and the margin, and a SHA-256 seal over those fields. The confidence and margin are fixed here so they can't be loosened after a result is seen; verdicts take no `--confidence` or `--margin`. It refuses to overwrite an existing manifest, and it is not an MCP tool, so an agent can't redraw the split.
- **`evalid holdout attempt`** compares a baseline and a candidate on the development cases only and appends the attempt to the manifest's log: its number, time, the candidate file's name and SHA-256, the observed difference, the confidence and margin used, and how many held-out cases its runs included. Held-out results are dropped, with a warning. The report calls the result a reading, not a verdict.
- **`evalid holdout verdict`** checks the seal, refuses once the allowed verdicts are used, refuses a run that lacks a held-out case or has an error on one (a result on part of the holdout is not a holdout result), and compares on the held-out cases only. It reports counts and intervals but never which held-out cases passed or failed, so a verdict leaks as little about the holdout as possible. It names how many earlier attempts ran on held-out cases.

**Attempt counting adjusts the verdict where adjustment is valid.**

- **Verdicts:** each of the m allowed verdicts is tested at confidence 1 − α/m (Bonferroni over the planned uses). With m candidates checked against one holdout, the chance that any shows a false improvement is then at most α, under any dependence between the tests. m and α are fixed at the split, before any result is seen. The bound is nominal: it rests on intervals whose coverage is approximate on small holdouts, and "improved" needs the lower end of a two-sided interval above zero, which makes each test somewhat conservative. It assumes each candidate was chosen without seeing held-out results, in the agent's own runs or in earlier verdicts. An agent that tunes to verdicts turns the holdout into development data. Dwork et al. (2015, Science, "The reusable holdout") show how to reuse a holdout safely by limiting what each answer reveals, and their NeurIPS paper the same year bounds the leak by the description length of the answers. Evalid applies no such correction; it limits the leak instead by allowing few verdicts and withholding per-case results, and the report states the assumption. The default is m = 1: one verdict at the stated confidence.
- **Attempts:** development attempts are not adjusted. They are used to choose, and no correction for the number of attempts makes the best attempt's own estimate unbiased; the holdout verdict is what removes the bias, because the holdout played no part in the choice. The report states the attempt count beside the verdict so a reader can see how much searching preceded it.

## What "sealed" means here

Honest-use sealing: the seal catches an accidental or casual edit to the split or its settings. It is an unkeyed hash, not a signature, so anyone can recompute it, and the log is not covered by it. Uses are serialized by a lock file, so two uses at once can't both pass the verdict limit. Nothing stops someone with file access from reading the held-out cases, running the agent on them, editing the log, or splitting again at another path. The documentation says so. Only keeping the holdout's cases and results out of the agent's reach makes it truly sealed.

## Reason

It needs no keys, works offline, keeps Evalid a statistics layer that never needs prompts or outputs, and catches the common failures: redrawing a split, reusing the holdout without limit, and quietly scoring a favorable part of it.

## Alternatives

- **An encrypted holdout,** readable only with a key the maintainer holds (rejected by the maintainer for 1.0: key handling and complexity; it can be added on top of this manifest later).
- **Adjusting each attempt by Bonferroni over the attempts so far** (rejected: attempts are adaptive and the count isn't fixed in advance, so the adjustment has no guarantee, and it would wrongly suggest an attempt can be a verdict).
- **Thresholdout** (Dwork et al. 2015, Science), which adds noise to every holdout answer so it can be reused many times (rejected for now: noisy answers are hard to explain in a report, and a small fixed number of verdicts covers the agent workflow).
- **A stratified split** (deferred: it needs a declared stratum per case; random splitting is unbiased, only less balanced on small suites).

## Consequences

- Agents tuning through the MCP server can use `holdout attempt` and `holdout verdict`; each call updates the manifest. `holdout split` is not an MCP tool, so an agent can't redraw a split. The manifest is rewritten only after it has been read and its seal checked, under a lock held from read to write, so a `--manifest` path can't be used to overwrite another file. A use is logged only after its report is written; a report that can't be written spends nothing. Through MCP, the server places the report after the command returns, so a placement that fails after a verdict leaves the verdict spent and unseen (ticketed).
- **The 1.0 promise changed:** the product doc said the verdict would be "adjusted for the variants tried". Attempts are counted and shown, but the adjustment is over the verdicts allowed, for the reason above. The maintainer confirmed this on 2026-12-22, adding one verdict on several candidates adjusted across them ([DR-0053](DR-0053-several-candidates-in-one-holdout-verdict.md)).
- A holdout smaller than about 30 cases gives wide intervals; the split report states the holdout size and warns below 30.
- The manifest holds case ids only, never inputs or outputs.

## Revisit when

- An agent workflow needs many holdout checks (Thresholdout or a fresh holdout per stage).
- A user asks for a holdout an agent cannot read (encryption, or a holdout kept on another machine).

## Amendment (2026-12-22): a verdict is never lost to its report

This supersedes "a placement that fails after a verdict leaves the verdict spent and unseen (ticketed)" under Consequences. If the MCP server can't place the report, the reply still carries the verdict, with `report_not_written` saying why ([DR-0045](DR-0045-local-mcp-server.md), amendment of the same date). From the command line nothing changes: the report is written before the use is logged, so a report that fails leaves the verdict unspent.
