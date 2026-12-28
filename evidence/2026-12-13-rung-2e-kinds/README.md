# Rung 2e evidence: evaluation kinds, US-19 (2026-12-13)

**Claim:** A builder can declare which kind of claim each check makes. There are six kinds, and each records:
- the claim;
- its reference evidence;
- its unit;
- its aggregation;
- its assumptions;
- the analysis that applies.

A finished run's declarations can be checked. A model judge is accepted only in `rubric` and `pairwise` cases that state why no deterministic check covers the quality.

**State:** verified locally on Windows. Synthetic templates only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 435 tests pass; ruff and pyright strict are clean.

| US-19 scenario step | Evidence |
|---|---|
| Exact answers, hard constraints, thresholds, operationalized constructs, rubric judgments and pairwise preferences as distinct forms | Six-kind catalog; `kinds list`; one template per kind (`test_eval_kinds.py`) |
| Each form records reference evidence, unit, aggregation and assumptions | Every catalog field is non-empty and tested; required metadata per kind is checked by `kinds check` |
| A rubric or judge only where deterministic checks fall short | A model-graded assertion type in any other kind is refused; rubric and pairwise need `deterministic_gap` (`test_a_judge_outside_rubric_or_pairwise_is_refused`). The tool cannot check that the stated reason is true |

Invalid and boundary cases covered by tests:
- a missing, unknown, numeric or blank kind;
- missing or wrongly typed fields;
- `threshold` values that are NaN, infinite or too large to represent;
- conflicting repeated rows;
- fields kept only for the declared kind.

## Real Promptfoo runs

[template-runs.txt](template-runs.txt): Promptfoo 0.127.0 with the `echo` provider and telemetry off.

- **Exact and constraint:** these templates exit 100, as expected. `echo` returns the prompt, and the constraint prompt names cacao.
- **Threshold and construct:** these templates pass.
- **Kind check:** all four exports pass `kinds check`.
- **Threshold score:** the threshold template reads its cut-off from `context.test.metadata.threshold` and scores 12 words.
- **Not run:** the rubric and pairwise templates pass `promptfoo validate` but need a local Ollama judge, so their judge behaviour and export shape are unverified.

## Review

A fresh-eyes reviewer found 13 issues, including three where acceptance was met only on paper:
- The judge rule could be bypassed by declaring a different kind.
- The catalog pointed threshold cases at commands that fail on them.
- The construct template's stated procedure did not match its code.

All are fixed. See the [AI review log](../ai-review-log.md).

## Limits and tickets

- Every analysis still pools kinds: `compare` and `gate` accept mixed runs, and only `kinds check` warns.
- Per-kind analysis and gate support are a high-value ticket in the [journal](../../docs/architecture-journal.md).
- The model-graded assertion list must track Promptfoo's own list.
