# DR 0023: Validity evidence record

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** US-23 (roadmap rung 5d)

## Decision

`eval-platform validity --record FILE` reads a validity evidence record for one evaluation instrument and reports:
- which kinds of evidence have been collected for the intended interpretation;
- which evidence is planned;
- which is known to be missing;
- which has not been examined at all.

It never gives a verdict that the instrument is "valid".

### The record: a TOML file written by hand

The record is TOML because:
- people write and maintain it;
- TOML allows comments;
- Python's standard library reads it (`tomllib`).

```toml
version = 1
instrument = "Support-answer helpfulness judge, prompt v3"
interpretation = "Higher scores mean answers that resolve the customer's problem"
use = "Block prompt changes whose mean helpfulness drops by more than 0.3"
population = "English support questions from the billing and account queues"
updated = 2026-12-14

[[evidence]]
source = "content"            # one of the five sources below
status = "collected"          # collected | planned | missing | not-applicable
summary = "Rubric reviewed by two support leads against the escalation guide"
artifact = "reviews/rubric-review.md"   # path relative to the record, or a URL
date = 2026-12-01             # when collected
```

**Top-level keys.** `version` (must be 1), `instrument`, `interpretation`, `use` and `population` are required non-blank strings. `updated` is a required TOML date.

**Each `[[evidence]]` entry:**
- **`source`:** one of the sources of validity evidence in the *Standards for Educational and Psychological Testing* (AERA, APA and NCME 2014):
  - `content`;
  - `response-processes`;
  - `internal-structure`;
  - `relations-to-other-variables`;
  - `consequences`.
- **`status`:**
  - **`collected`** needs a `summary` and a `date`. An `artifact` is recommended, and a warning is given without one.
  - **`planned`** needs a `summary`. A `due` date is optional.
  - **`missing`** is a known gap. It needs a `summary` saying what is missing.
  - **`not-applicable`** needs a `reason`.

**Artifacts** must be a URL (http or https, any case) or a path relative to the record, written with forward slashes; `..` is allowed. Absolute, drive-qualified and UNC paths are refused because they would put local folder names into the report, backslashes because they break on Linux, and control characters because they could break out of a Markdown link. URLs are percent-encoded in links. `date` is allowed only on collected entries, `due` only on planned ones, and `reason` only on not-applicable ones.

**What is refused**, naming the key or entry:
- unknown keys;
- any version other than the integer 1 (`true` and `1.0` are refused);
- blank required text;
- a wrong type, such as a date given as a string.

There is deliberately no `verdict` or `valid` key.

### Review rules (pure, tested)

- **Coverage.** Each of the five sources is shown as one of:
  - evidence collected (at least one collected entry; the platform does not judge whether it supports or counts against the interpretation);
  - planned only;
  - known gap;
  - not applicable;
  - **unexamined**: no entry at all.

  "Unexamined" is kept apart from "missing": a gap someone has named is not the same as one nobody has looked at.
- **Warnings:**
  - collected evidence with no artifact;
  - an artifact path that does not exist on disk (URLs are not fetched);
  - a planned entry past its `due` date (today's date comes from the CLI, in UTC);
  - a collected entry dated after `updated`;
  - an unexamined source.
  - Wording that labels the instrument as a whole valid, such as "is valid", "validated", or "proves validity". Validity belongs to an interpretation for a use, supported by evidence, not to an instrument.
- **No overall verdict.** The report ends with what the record supports and what it does not. It does not compute a score or a pass mark from the coverage.

### Report

Markdown, with these parts:
- the claim: instrument, interpretation, use, population;
- a coverage table by source;
- each entry grouped by source and status, with its artifact as a link;
- warnings;
- the limits.

All record text is escaped for Markdown. The record holds what its author writes. The template comments say to describe prompts and rubrics rather than paste them, so that prompt and rubric text do not reach reports.

## Reason

- US-23 asks for collected, planned and missing evidence to be kept distinct across the five sources, and for no "valid" label from one statistic. The platform's other commands each produce one piece of evidence; this record is where those pieces are tied to a claim and a use:
  - agreement, calibration and bias probes are response-process evidence;
  - reliability, the G study and item analysis are internal-structure evidence;
  - ROC and the judge-corrected rate are relations-to-other-variables evidence.
- A file kept in the user's repository fits the local-first boundary. It can be reviewed in pull requests, and it needs no database.
- There is no statistic here, so there is no reference oracle. The tests check the validation, coverage and warning rules, and the escaping.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **TOML record, validated and rendered** | Hand-editable, commented, standard-library reader, reviewable in git | A new file format to keep stable (versioned) |
| JSON or YAML | Familiar | JSON has no comments; YAML needs a dependency |
| Markdown template only | No parser | Nothing checks coverage, dates or "valid" wording |
| A computed validity score | A single number | Exactly what US-23 forbids |
| A database or web form | Multi-user editing | Server and storage outside the local-first scope |

## Consequences

- Command: `eval-platform validity --record FILE [--output reports/validity.md]`.
- Exit code 0 when the record is readable, even with warnings; 2 when it is refused.
- Ticketed: generating evidence entries automatically from the platform's own reports, and a `--strict` mode that exits non-zero on warnings for use in CI.

## Revisit when

A second consumer keeps a record and needs fields this one lacks, or records should be generated from runs.
