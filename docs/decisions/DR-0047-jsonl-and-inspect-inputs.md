# DR 0047: Generic JSONL and Inspect AI logs as inputs

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** `compare`, `gate`, `means` (with `--baseline` and `--candidate`) and `classification compare`; the readers behind them

## Decision

The commands that read a baseline and a candidate run accept three formats, chosen from the file itself: a Promptfoo JSON export (as before), a **JSONL file** (`.jsonl`), and an **Inspect AI log** (`.eval`, or `.json` that starts with the `version` and `status` keys, as Inspect writes every log). The format is told from the name and the first 4 KiB, so a file is parsed once: parsing it in full only to detect its format added 35% to reading a 20,000-row Promptfoo export. An Inspect log whose keys were reordered after Inspect wrote it fails as a Promptfoo export, and only then is it parsed again to name the problem and the `inspect log convert` command. The two files may be in different formats; their case IDs are paired as before.

### JSONL: one case result per line

UTF-8 (a byte-order mark is allowed), `\n` or `\r\n`, blank lines skipped. Lines are split on `\n` only, because U+2028 and U+0085 may appear unescaped inside a JSON string. Each line is a JSON object:

| Field | Type | Used by |
|---|---|---|
| `case_id` | non-empty string, required | all |
| `outcome` | `"pass"`, `"fail"` or `"error"` | `compare`, `gate`; required there |
| `score` | finite number | `means --metric score` |
| `latency_ms`, `cost` | finite number | `means --metric latency`, `cost` |
| `expected`, `predicted` | label strings; `predicted` is required unless the outcome is `error`, and a prediction that isn't label-shaped counts as invalid (DR-0002) | `classification compare` |
| `tags` | list of strings | case and tag drill-down |

Other fields are ignored and never read, so a file may carry prompts and outputs without them reaching a report (DR-0002). A repeated `case_id` means the case was run more than once, as with Promptfoo's `--repeat`. Errors name the line number.

### Inspect AI logs

- **Only finished logs:** the log's `status` must be `success`; a `started`, `cancelled` or `error` log is refused, since its missing samples would bias a comparison.
- **What is read:** the task, model and eval ID, and each sample's `id`, `epoch`, `scores` and `error`. From a `.eval` archive only `header.json` and `summaries.json` are opened, never the per-sample files with the full inputs and outputs. The summaries still hold shortened inputs and the scorers' answers and explanations; those fields are not read. A member that would inflate past 256 MiB is refused before it is read, so a small archive can't fill memory.
- **The scorer:** a log with one scorer uses it; with several, `--scorer NAME` (or `scorer` in a gate config) is required, and a refusal lists the scorers.
- **A case** is the sample `id` as text; each epoch is one run of it, so a multi-epoch log is a repeated-runs design. A sample and epoch that occur twice (including `1` and `"1"`, or ids that differ only by surrounding spaces) are refused: Inspect writes each once, so the log was merged or edited, and keeping either copy would change the result.
- **Pass or fail** (for `compare` and `gate`): `"C"` passes; `"I"` and `"N"` (no answer) fail, as in Inspect's `accuracy`; `true`/`false`, the numbers `1`/`0`, and `"yes"`/`"no"`/`"true"`/`"false"` in any case. A partial `"P"`, any other number and any other string are refused: a pass-fail comparison would have to invent a cut-off, so the refusal points to `means`.
- **A score** (for `means --metric score`): Inspect's own `value_to_float` mapping, `"C"` 1, `"P"` 0.5, `"I"` and `"N"` 0, booleans, numbers, and `yes`/`no`/`true`/`false` and numeric strings. Where Inspect would score anything else 0 with a warning, Evalid refuses. Latency and cost aren't read from Inspect logs: a sample's `total_time` includes scoring and is not the model's latency.
- **Errors:** a sample with an `error`, no score from the scorer, or an unscored value (`NaN`, or `reason: "excluded"`) counts as an error row. Errors are left out of the pairs and counted, as for Promptfoo; Inspect also leaves errored samples out of its metrics (`means` lists errored and unscored samples separately among the left-out rows).
- **Limits:** a sample that hit a token, message or time limit keeps its score. Inspect scores such a sample on its state at the limit (checked in Inspect's source, `_eval/task/run.py`), and counts it in its metrics. Treating it as an error would drop exactly the cases a version runs out on, and inflate that version's pass rate. A limit sample with no score is an error row like any other.
- **Compression:** Inspect 0.3.206 and later compress `.eval` contents with Zstandard, which Python's standard library reads only from 3.14. On an older Python such a file is refused with the conversion command: `inspect log convert LOG --to json --output-dir DIR`. `.json` logs, and `.eval` files without Zstandard, work on every supported Python.
- **Not yet:** `classification compare` from Inspect logs (it would read the scorer's `answer`), and other commands that read Promptfoo exports.

## Reason

Many teams evaluate with Inspect or their own harness, not Promptfoo. JSONL is the smallest contract any harness can write; Inspect is the most common open evaluation framework with a documented log format. Reading files directly keeps the runtime on the standard library (DR-0006).

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Read the files directly** | No dependency; only the fields needed are read | Must follow Inspect's format changes |
| Use the `inspect_ai` package to read logs | Always matches Inspect | A large runtime dependency tree, against DR-0006 |
| A `convert` command to Promptfoo's format | One reader | An extra step, and Promptfoo's format has no epochs or scorers |
| Treat `"P"` as a pass, or any score ≥ 0.5 as a pass | Partial-credit logs work in `compare` | An invented threshold changes the verdict silently |

## Evidence

The Inspect examples in `examples/inspect-ai/` are real logs made by Inspect 0.3.298 with its offline mock model (`task.py`), with the local home path in one traceback redacted and the event detail evalid doesn't read removed. Tests check that the pass counts match the accuracy Inspect itself reports in the same log, and that a JSONL copy of the getting-started Promptfoo exports gives the same comparison as the exports.

## Revisit when

Inspect changes its log version (currently 2), `classification compare` is needed from Inspect logs, or Zstandard should work before Python 3.14 (that would need a dependency, and the maintainer's OK).

## Amendment (2026-12-22): one label rule

- **Every reader uses one rule for a label** (a case id, tag, class or predicted label): one line of at most 128 printable characters, by `str.isprintable` (`evalid.domain.labels`). The Promptfoo, JSONL, Inspect and repeated-runs readers each had their own check for C0 controls only, which let in DEL, C1 controls, U+2028, zero-width characters, no-break spaces and bidirectional overrides. Those can make two different case ids look the same or reorder the text around a label in a report.
- **Reports show any such character that reaches them as a visible `\uXXXX` escape** (`\UXXXXXXXX` above U+FFFF, so an invisible tag character can't pass for a shorter escape followed by a digit), in table cells and code spans, so readers that take labels from CSV files without this rule cannot hide or reorder text either.
- **Costs accepted:** a case id with a no-break space or a zero-width joiner is refused; the refusal says the id must be printable. `str.isprintable` follows the running Python's Unicode tables, so a character assigned in a newer Unicode version (a recent emoji) may be refused on Python 3.11 and accepted on 3.13. A literal `\u202e` typed into a CSV label shows the same as the character it names; escaping every backslash would end that, at the cost of every report's readability, and is ticketed.

## Amendment (2026-12-25): `case_version`

- **JSONL has an optional `case_version`**, under the same label rule. The gate compares it and `expected` between runs to notice an edited case ([DR-0056](DR-0056-gate-in-a-real-pipeline.md)). Change it when a case's inputs or checks change. An accepted baseline also carries `evalid_definition`, which Evalid writes.
- **Inspect logs can't be checked for edits:** their inputs are still never read. The gate reports how many cases weren't checked.
