# DR 0044: JSON results with a versioned envelope

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** the CLI's machine-readable output; the MCP server and verdict badge build on it

## Decision

Every analysis command accepts `--json PATH`. `--json -` writes the JSON to standard output and sends the command's usual human-readable lines to standard error. The Markdown report is still written as before. `run` and `label` don't take `--json`: one runs a suite, the other serves a page.

The JSON is one object:

```json
{
  "schema": "evalid.result.v1",
  "evalid_version": "0.2.0.dev0",
  "command": "means",
  "exit_code": 0,
  "verdict": "improved",
  "readings": [{"reading": "improved", "headline": "...", "means": "...", "does_not_mean": "..."}],
  "result": {}
}
```

- **`verdict`** is one of four words, `improved`, `not_worse`, `worse` or `inconclusive`, mapping the domain's `improved`, `non_inferior`, `regressed` and `inconclusive`. It is `null` whenever the command makes no directional comparison, whatever the data, so each word means the same thing everywhere:
  - **A margin decision wins:** `compare`, `gate` and `classification compare` take the word from it, matching the `Verdict:` line they print.
  - **A two-condition comparison with a declared better direction** (`means`, two-level `repeated-measures`) takes it from its single plain-language reading; a `borderline` reading maps to `inconclusive`.
  - **Always `null`:** omnibus tests (`anova`, `categorical`), `means` and `repeated-measures` without `--better`, `interaction`, `fairness` (its verdicts are per variant, in `result`) and descriptive commands.
- **`readings`** are the same plain-language readings the Markdown report opens with (DR-0037), so the two can't disagree. `reading` keeps the precise value (`non_inferior`, `borderline`, `differs`, `higher` and so on).
- **`result`** is the command's domain result, serialized field by field: dataclass fields by name, tuples as arrays, dates as ISO text. Computed properties are not included (for `gate`, pass or block is `exit_code`). Paths are as the command holds them: as given on the command line, but absolute for `gate`, whose config resolves them, so a gate's JSON contains the runner's folder paths. A number that isn't finite (an unbounded interval end, or a statistic that couldn't be computed) becomes `null`; the output is strict JSON.
- **On standard output the JSON is escaped to ASCII,** since a Windows pipe may be cp1252 and cannot hold characters such as η²; in a file it is UTF-8. It is written in one piece, so a failure never leaves part of it.
- **A refused or failed command** still writes the envelope, with `verdict` `null`, no `result`, and `error: {"kind", "message"}`. The kinds are `usage_error` (the command line, exit 2), `refused_input` (an input, exit 2), `internal_error` (exit 3; the message names only the exception type, as on the console), `interrupted` (exit 130) and `no_result`. For a usage error, a file target is written only if it is new or holds an earlier envelope, since the command line could not be checked against the inputs.
- **The JSON path is guarded like a report's:** never an input, the report, a folder or a symlink; for `gate`, never its config, baseline, candidate, report, summary, or the `GITHUB_OUTPUT` and `GITHUB_STEP_SUMMARY` files. A path that can't be written exits 2.

**Stability:** within `evalid.result.v1`, fields are only added. Renaming or removing a field, or changing a verdict word, needs `v2`. A test pins the top-level fields and the result fields of `compare` and `means`.

## Reason

Agents, CI and the planned MCP server need results they can parse, not Markdown. Serializing the domain results directly keeps one source of truth, and taking the verdict from the same readings as the report keeps the JSON and the report consistent.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Envelope plus the serialized domain result** | Covers every command at once; one source of truth | Field names follow the domain types, so a domain rename is a schema change |
| A hand-written schema per command | Curated, minimal fields | 27 schemas to write and keep in step with the reports |
| JSON Schema files and validation | Formal contract for consumers | A dependency or a validator to maintain; deferred until an outside consumer needs it |

## Consequences

- No prompt or output text appears in the JSON, since the domain never holds it (DR-0002). Case IDs, labels and group names do, as they do in the reports.
- Refusals carry a message, not a reason code; typed reason codes are ticketed.

## Revisit when

An outside consumer needs a formal JSON Schema, or a domain refactor would rename fields in `v1`.

## Revision (2026-12-22, same day, before any release)

A fresh review of the first version found that `--json -` broke on Windows pipes, that `classification compare` could give a verdict different from the one it printed, and that `null` versus `inconclusive` depended on the data. The rules above were revised in place, before anything relied on them: the verdict rule, ASCII on standard output, the error kinds and the path guards. The first version is commit d9a0190.

## Amendment, 2026-12-31: schema v2

[DR-0062](DR-0062-compare-follows-the-gate.md) adds the verdict word `equivalent`, so the schema is now `evalid.result.v2`. It also adds a top-level `warnings` list: what the verdict leaves out, for every command whose report has warnings. Nothing else changed. The same stability rule now applies within v2.
