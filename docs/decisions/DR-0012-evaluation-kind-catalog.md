# DR-0012: Evaluation-kind catalog and declaration checks

- **Status:** accepted (the maintainer chose this scope on 2026-12-13)
- **Date:** 2026-12-13
- **Applies to:** US-19 (rung 2); feeds US-22 ("declared eval kinds") and rung 3

## Decision

1. **Six kinds.** `exact`, `constraint`, `threshold`, `construct`, `rubric` and `pairwise`, matching US-19's list. They form a built-in catalog in `domain/eval_kinds.py`. For each kind the catalog records:
   - the claim the kind makes;
   - its reference evidence;
   - its unit;
   - its aggregation;
   - the assumptions that apply;
   - which platform analysis applies today.

   `eval-platform kinds list` prints the catalog.
2. **Per-case declaration.** Each case declares `metadata.eval_kind` and the details its kind needs:

   | Kind | Required metadata |
   |---|---|
   | `exact` | none (the reference is the assertion's expected value) |
   | `constraint` | `constraint`: the rule's name |
   | `threshold` | `threshold`: a finite number, and `unit` |
   | `construct` | `construct` and `operationalization` |
   | `rubric` | `rubric` (a versioned rubric id) and `deterministic_gap`: why no deterministic check covers the quality |
   | `pairwise` | `comparison` (the criterion) and `deterministic_gap` |
3. **Check.** `eval-platform kinds check --run <export>` reads a Promptfoo export, the same format every other command reads.
   - It lists every problem at once and exits 2 if there are any. Problems include:
     - a missing or invalid kind;
     - a missing or invalid field;
     - a model-graded assertion (`llm-rubric`, `select-best`, `g-eval`, `model-graded-*` and similar, read from each row's assertion types) in any kind other than `rubric` or `pairwise`;
     - rows that share a case ID but declare different things. Identical repeats count once.
   - Only the declared kind's own fields and the assertion *types* are read; no other metadata or assertion values.
   - Otherwise it prints the count of cases per kind and the analysis that applies to each kind.
   - When kinds are mixed, it says to analyze each kind separately.
4. **Templates.** `evals/templates/` holds a Promptfoo starter for each kind. A test checks each one against the catalog.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Templates and docs only | Nothing to maintain | Nothing checks declarations; "each form records…" would be a convention only |
| **Catalog, check, templates** | Declarations are checked; the catalog documents each form | A metadata schema that consumers write to |
| Also route kinds to per-kind analysis and support kinds in the gate | Complete | Large; overlaps rung 3 (judge calibration). Ticketed as high value |
| Check the Promptfoo config (YAML) before running | Earlier feedback | A runtime YAML dependency (DR-0006 keeps runtime on the standard library) |

## Consequences

- The tool does not stop a report from pooling different kinds into one pass rate. `compare` and `gate` still accept mixed kinds; only `kinds check` warns.
- Enforcing separation per kind is part of the ticketed per-kind analysis work.
- The tool can enforce that a judge appears only in `rubric` or `pairwise` cases with a stated `deterministic_gap`. It cannot verify that the stated reason is true.
- The list of model-graded assertion types must follow Promptfoo; a new judge type it does not know is not caught.

## Revisit when

The per-kind analysis or gate-kind ticket starts. A consumer needs a kind outside these six.
