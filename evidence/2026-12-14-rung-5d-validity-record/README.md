# Rung 5d evidence: validity evidence record (US-23, 2026-12-14)

**Claim:** A measurement lead can keep a validity evidence record for an evaluation instrument. The record sets out the instrument, how its scores are interpreted, how they are used, and the population they apply to. It records evidence under the five sources of the AERA/APA/NCME *Standards*. The platform reports which sources have evidence collected, planned, named as missing, not applicable, or unexamined. It never gives a verdict that the instrument is valid.

**State:** verified locally on Windows. Synthetic record only; Linux not exercised.

## US-23 acceptance criteria

| Criterion | How it is met | Tests |
|---|---|---|
| Record evidence about content, response processes, internal structure, relations to other variables and consequences, as applicable | `[[evidence]]` entries with one of the five sources; `not-applicable` with a reason covers "as applicable" | `test_reads_a_full_record`, `test_coverage_states_by_precedence` |
| Collected, planned and missing evidence are distinguished | Statuses `collected`, `planned`, `missing` and `not-applicable`; coverage separates a named gap ("known gap") from a source with no entry ("unexamined") | `test_coverage_states_by_precedence`, `test_warnings` |
| The record does not label the instrument simply valid from one statistic | No verdict key, and a `verdict` key is refused. The report never computes a verdict and says so. "Valid" verdict wording in the record is flagged. | `test_reader_refusals`, `test_valid_wording_is_flagged`, `test_report_never_gives_a_verdict_and_escapes_text` |

## Checks

[checks.txt](checks.txt): 1,031 tests pass, 58 of them for this slice. ruff and pyright strict are clean.

There is no statistic in this slice, so there is no reference oracle. The tests cover:
- the reader's refusals;
- the coverage and warning rules;
- the "valid" wording detector, with phrases it should and should not flag;
- Markdown escaping and link rewriting;
- the CLI.

## Run

On [`examples/validity/`](../../examples/validity/README.md): a record for a synthetic support-answer judge, whose artifacts are the platform's other examples ([run.txt](run.txt), [validity-report.md](validity-report.md)).

- **Evidence collected:**
  - content (+1 missing);
  - response processes (+1 planned);
  - internal structure;
  - relations to other variables (+1 missing).
- **Consequences:** planned only.
- **Warning:** one plan has been overdue since 2026-11-30.

## Review

The reviewer confirmed that all three criteria are met. It found:
- **"supported" overclaimed.** The state was given to any collected entry, including evidence that counts against the interpretation, and the platform does not read the evidence. It is now "evidence collected", and the closing text says collected evidence can count either way.
- **Absolute and UNC artifact paths reached the report.** They were accepted and echoed into the report, against the no-local-paths rule. They are now refused, as are backslash paths (which break on Linux) and control characters.
- **Markdown injection.** A line break in a URL artifact could open a second, working `javascript:` link. Control characters are now refused, and URLs are percent-encoded.
- **Fields rendered under the wrong status.** `date`, `due` and `reason` were accepted on any status and rendered under the wrong one. Each now belongs to one status.
- **Wrong version types were accepted.** `version = true` and `1.0` were read as version 1.
- **The "valid" detector missed common phrasings**, such as "proven valid", "establishes validity" and "a valid measure". Added.
- **Untested refusals.** Datetimes, times, an empty `[[evidence]]` table, a single `[evidence]` table and nested values now have refusal tests.
- **The example README would go stale** after the next plan's due date. Its wording now names the date.

I caught one problem myself before review: artifact links rewritten for a report outside the project climbed through home folders. Links are now rewritten only inside the working directory.

## Limits

- The platform checks structure, dates and artifact paths, not whether the evidence is sound.
- Wording detection is a nudge: it also flags phrases such as "is valid JSON".
- "Today" is the UTC date.
- Ticketed: entries generated from the platform's own reports, a `--strict` mode for CI, and warnings for future dates.
