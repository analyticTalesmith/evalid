# DR 0050: One suite across several models: the runner runs it, Evalid reads the matrix

- **Status:** accepted (the maintainer, 2026-12-22)
- **Date:** 2026-12-22
- **Applies to:** US-20 (swap model gateways), as the input of US-47 ([DR-0051](DR-0051-asset-effect-consistency-across-models.md)). Builds on the Promptfoo results table of [DR-0034](DR-0034-declared-design-results-table.md).

## The question

US-20 asks for "the same evaluation scenarios" to run through swappable model implementations, with the implementation and version recorded, and with local execution as the default. Evalid already has a `ModelGateway` port with a deterministic fake and a loopback-only Ollama provider (DR-0042), used by the demo. Should Evalid run suites across models itself?

## Decision

**No. The runner (Promptfoo, or Inspect) runs the models × asset matrix, and Evalid reads it.** The maintainer chose this over two alternatives (below), to keep Evalid's position: "the statistics layer for evals… it never needs to see your prompts or outputs."

- **One export is the whole matrix.** A Promptfoo config with several providers and several prompts runs every combination on the same cases. `repeated-measures` and `consistency` read it with `--factor provider --factor prompt` (DR-0034), or with one export per level via `--file-factor`.
- **The prompt factor counts each prompt once.** Promptfoo's `promptIdx` numbers prompt and provider pairs, so in a matrix it is not the prompt. Prompts are numbered by `promptId` instead (a hash of the prompt), in `promptIdx` order, with `promptIdx` as the fallback for exports without it. This corrects DR-0034's reader, which would have taken two prompts on four models for eight prompts.
- **What ran is recorded** per provider and export (`RunSource` in the results table). `consistency` shows it in its report and `--json`; the other commands that read a matrix are ticketed to show it too.
  - **Provider and id:** the provider's label, and its id, such as `ollama:chat:phi4-mini`. An id is shown only when it has the form of a provider name (`family:kind:model`); one that may be a path, URL, command, user name or credential is not echoed. A provider with no label and such an id is refused, with a request to label it, since its id would otherwise name it in every report.
  - **Settings by label:** when two providers share an id (one model at two temperatures), each row's settings are matched by its label; when that is ambiguous, none are recorded rather than a guess.
  - **Settings:** temperature and seed only. Provider settings are never copied whole, because they can hold API keys, and a test plants a canary key to prove it never reaches a report or JSON.
  - **Run:** the Promptfoo version and the run's timestamp.
  - **Rows and cached rows.** A response served from Promptfoo's cache may come from an earlier run or model version, so any cached response raises a warning that says to rerun with `--no-cache`.
- **The exact model build is not recorded:** the export names the model or tag, and a tag such as `latest` can point to another build later. The report says so. Recording an Ollama digest would need Evalid to query the model server, which this decision rules out; the run's own records (for example `ollama show`) are the place for it.
- **Local by default:** Evalid makes no model calls. Every example's Promptfoo config uses local providers only (Ollama, or local code), and a test enforces it, so running an example never reaches a hosted model or needs a credential.
- **The existing `ModelGateway`** stays as the demo's composition-root seam (`evalid-demo`), with the fake and Ollama adapters; it is not a public runner.

## Reason

Runners already do the matrix well, and they own prompts, outputs, credentials and retries. Evalid adds what they don't: the design (which factor is the model, which is the asset), the right statistics for it, and a record of what ran that is safe to share. Keeping prompts and credentials out of Evalid keeps its threat model small.

## Alternatives

- **Evalid's gateway as a Promptfoo provider.** Every call would be recorded with its Ollama digest and kept on the loopback. Rejected: prompts and outputs would pass through Evalid's process, and every hosted provider would need a gateway adapter that Promptfoo already has.
- **An `evalid run-matrix` runner.** Most self-contained. Rejected: it makes Evalid a runner, against its positioning.

## Revisit when

Runners start recording model digests in their exports (then Evalid reads them), Inspect logs are wanted as matrix input (ticketed; they record the model per log), or a user needs a run Evalid can't get from any runner.
