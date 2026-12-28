# DR 0034: A long-format results table with declared within-case factors

- **Status:** accepted
- **Date:** 2026-12-15
- **Applies to:** the foundation named in [the evaluation-facets map](../research/evaluation-facets.md), section 4, and the analyses that read it: three or more conditions on the same cases ([DR-0035](DR-0035-repeated-measures-comparison.md)) and the asset × model interaction. It also serves US-13 (dependence) and US-20 (several models through one gateway).

## Context

Most model and asset evaluations run every condition on the same cases: three vendors and a local model on one suite, Opus 5.5 and 5.6 with and without a skill. Each analysis so far has its own input shape, and each accepts exactly two conditions (`compare`, `means --design paired`) or independent groups (`anova`, `categorical`). An analysis of three or more conditions, or of two crossed factors, needs the observations in one table with the design stated.

The maintainer asked (2026-12-15) for the platform to model the levers users vary, with precise statistical terms. In those terms, the evaluations above are **within-case designs with crossed fixed factors**. The case is the random unit, and runs are replicates within a case and condition.

## Decision

### The table

One row per observation, in long format:

| Column | Meaning |
|---|---|
| `case_id` | The unit of analysis: a case, the random factor |
| one column per **factor** | The level of each declared within-case factor: `model`, `asset`, `prompt` |
| `run` (optional) | Replicate of the same case under the same condition |
| `outcome` | The observation: `pass`/`fail` (also `true`/`false`, `1`/`0`) for `--outcome pass-fail`, or a number for `--outcome number` |

Factors are declared with `--factor NAME`, once per factor; the declaration, not the data, says what varies.

### Validation, each refused with what to do instead

- **An undeclared column that takes more than one value for one case under one condition is refused.** That is where pooling happens: two models' results for a case averaged as if they were runs. A column constant within each case and condition is ignored. It may be a constant of the study, an attribute of the case (its category, its input length), or another name for a declared level (a provider id when each file is one model). (Amended 2026-12-15 after review: the first version grouped by condition only, which refused ordinary per-case columns.)
- **Duplicates without a run label:** two rows for one case and condition, with no `run` column to tell them apart, are refused. Undeclared variation is the usual cause.
- **Incomplete crossing:** a case missing a condition is left out of the analysis and counted (complete-case analysis). The analyses need every case under every condition. If fewer than two cases remain, the analysis is refused.
- **A factor with one level:** refused; there is nothing to compare.
- **Runs:**
  - for a number outcome, a case's runs under one condition are averaged before analysis;
  - for pass/fail, a case's runs become its share of runs passed, analysed as a number, and the report says so.
  - Runs are never treated as extra cases: that would understate the uncertainty, which US-13 forbids.

### Promptfoo input

Promptfoo exports are read into the same table:

```
--promptfoo PATH                       # one export; factors from its rows
--promptfoo LEVEL=PATH --file-factor NAME   # several exports, each one level of NAME
```

- **Factors from rows:** `provider` (the provider's label, else its id) and `prompt`. A prompt is named `prompt 1`, `prompt 2`, ... in the order of its index. Promptfoo labels a prompt with its raw text by default, and prompt text must never reach a report.
- **Factors from files:** each file is one level of the factor named by `--file-factor`, for example `model`, given as `LEVEL=PATH`. `--file-factor` needs two or more files, each named, with distinct names. A case and condition met in two files is refused, never averaged: runs are numbered only within one file, for rows that repeat a case under one provider and prompt (`promptfoo --repeat`). Rows must record their provider and `promptIdx`, so that two tests sharing a case_id are not taken for runs.
- **The undeclared-variation rule applies** to `provider`, `prompt` and the file factor alike: two providers for one case under one condition are refused unless `provider` is declared.
- **Outcome:**
  - `--outcome pass-fail` reads `success` (error rows are left out and counted);
  - `--outcome number --metric score|latency|cost` reads the field `means` reads. For latency and cost, cached responses are left out.
- `metadata.case_id` identifies the case, as elsewhere.

### What the table offers analyses

A design summary: factors and levels, cases, complete cases, cases left out by reason, and the fewest and most runs in an analysed cell (each cell's mean counts equally, whatever its runs; the report says so when the counts differ). Also a case × condition matrix of cell values (run means or pass shares). Analyses take that matrix: they never see rows, so the rules above hold for all of them.

## Alternatives rejected

- **A design file (YAML) beside the data:** reusable, but a second artefact and schema for a declaration that is one or two flags today. It can be added later; the flags map onto it directly.
- **Wide format** (one column per condition): it cannot carry two crossed factors or runs without encoding them in column names.
- **Infer factors from every column:** a stray column (a timestamp, a note) would silently become a factor, or be pooled. Declared factors make the design reviewable.
- **Fill missing cells, or use all available observations:** a mixed model would allow incomplete data. It is not available in the standard library; complete-case analysis is the transparent default, and the count left out is reported.
- **Treat runs as cases:** this is pseudoreplication; intervals would be too narrow (US-13).

## Limits

- Within-case factors only. A between-case factor (each case seen by one level) has its own commands (`anova`, `categorical`); a design mixing both is not supported yet.
- Complete-case analysis can bias results if missingness depends on the condition (a model that errors on hard cases). The report states how many cases each condition lost.
- Clusters of cases (several cases from one user) are not modelled yet (US-13).

## Amendment (2026-12-22, DR-0050)

- **Prompts are numbered by `promptId`, not `promptIdx`.** In an export with several providers, Promptfoo's `promptIdx` numbers each prompt and provider pair, so two prompts on four providers read as eight prompts and every provider-by-prompt cell was its own level. Found running a real four-model matrix for US-47. Prompts are now numbered once each, by `promptId` in `promptIdx` order; `promptIdx` remains the fallback for exports without `promptId`. Single-provider exports are unchanged.
- **A provider with no label is named by its id only when the id has the form of a provider name.** An id that may be a path, URL, command, user name or credential is refused, with a request to label the provider, so it can never name a level in a report.

## Amendment (2026-12-22): prompts across files

- **A prompt keeps its number in every file given with `--file-factor`.** Prompts were numbered per file, so if two exports listed their prompts in a different order, `prompt 1` named different prompts and the comparison paired the wrong conditions without any warning. Prompts are now numbered once across all files, by `promptId`, in file order and then `promptIdx` order.
- **Exports without `promptId` are refused when `prompt` is a factor across several files,** since their prompts cannot be matched. One file, or a design without `prompt`, is unchanged.
