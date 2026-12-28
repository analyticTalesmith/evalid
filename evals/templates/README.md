# Evaluation-kind templates

One Promptfoo starter per evaluation kind ([DR-0012](../../docs/decisions/DR-0012-evaluation-kind-catalog.md)). Copy the one that matches the claim your check makes:

| Template | Claim | Required metadata |
|---|---|---|
| [exact.yaml](exact.yaml) | The output equals a known correct answer | none |
| [constraint.yaml](constraint.yaml) | The output never violates a stated rule | `constraint` |
| [threshold.yaml](threshold.yaml) | A numeric score clears a stated cut-off | `threshold`, `unit` |
| [construct.yaml](construct.yaml) | A defined quality, measured by a stated procedure | `construct`, `operationalization` |
| [rubric.yaml](rubric.yaml) | A judge applies written criteria | `rubric`, `deterministic_gap` |
| [pairwise.yaml](pairwise.yaml) | One output is preferred on a stated criterion | `comparison`, `deterministic_gap` |

Every case also declares `case_id`, `eval_kind` and an `error_cost_profile` (a stakeholder choice; see [evals/README.md](../README.md)).

- `uv run evalid kinds list` prints what each kind records: reference evidence, unit, aggregation, assumptions and the analysis that applies.
- `uv run evalid kinds check --run <export.json>` checks a finished run's declarations and lists every problem at once.

Prefer a deterministic kind. A model-graded assertion (`llm-rubric`, `select-best`, `g-eval`, `model-graded-*` and similar) is allowed only in `rubric` and `pairwise` cases, which must say in `deterministic_gap` why no string, schema or numeric check covers the quality; `kinds check` refuses a judge in any other kind. The tool cannot verify that the stated reason is true. A rubric judge is not trusted until it is calibrated against human labels (rung 3).

The templates use the `echo` provider and synthetic inputs, so they cost nothing to run. `echo` returns the prompt itself, so the exact and constraint starters fail until you point them at your own provider; the constraint one fails because the prompt names cacao, which shows the check working. The rubric and pairwise judges point at a local Ollama model as a placeholder. Private data goes only to local models: Ollama is local unless `OLLAMA_BASE_URL` points elsewhere, so check it.

Set `PROMPTFOO_DISABLE_TELEMETRY=1` before running the templates (the CI workflow does); otherwise Promptfoo sends usage telemetry (metadata, not content).
