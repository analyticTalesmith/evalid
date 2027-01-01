# DR-0056: Suites that change, accepted baselines and a wheel-based CI recipe

- **Status:** accepted (the maintainer approved the slice on 2026-12-25; the details below were chosen while building it)
- **Date:** 2026-12-25
- **Applies to:** US-74, `evalid gate`, `evalid baseline accept`; amends DR-0007, DR-0047 and DR-0055

## Decision

1. **A failing test isn't a failed suite step.** Promptfoo exits 100 when any test fails, which stopped the workflow before the gate. The workflow and the recipe set `PROMPTFOO_FAILED_TEST_EXIT_CODE=0`, so failures reach the gate. A crash still exits nonzero and stops the job. Provider errors become error rows, which the gate already counts (DR-0055). **An aborted run also exits 0 now:** when a provider answers with HTTP 401, 403, 404 or 501, Promptfoo stops and writes what it has. Promptfoo's export holds that status in the row that stopped it, so the gate and `baseline accept` refuse such a run.
2. **Added cases are allowed.** The gate compares the cases both runs have, and reports how many were added and how many of those failed or errored. If any did, the gate warns: there is no baseline to say whether that is worse. Added critical cases must pass.
3. **Removed and edited cases are refused** (exit 2), because dropping or loosening a failing case would otherwise raise the pass rate unseen. The best fix is to run the baseline again on the new suite. `allow_case_changes = true` leaves those cases out of the comparison instead, and then the gate can at best pass with a warning. With `block_on = "not_shown_safe"` it blocks, because cases left out aren't shown safe. A removed or edited critical case always blocks.
4. **An edited case is one whose definition changed under the same ID.** From Promptfoo, the definition is the test's `vars`, `assert`, `threshold`, `options` and `providerOutput`. From JSONL, it is `case_version` and `expected`, whichever the row has. Each part is compared as a SHA-256 hash, and never shown. A part that both runs have and that differs is an edit. If the candidate lacks a part the baseline has (it dropped a field, or is in another format), the case couldn't be checked: the gate warns, and blocks in strict mode or if the case is critical. If the baseline has no definition, the report only counts the case. A `file://` reference counts by file name only, because Promptfoo exports absolute paths that differ between machines; the report says how many cases read files.
5. **Cached candidate responses warn.** They may come from an earlier model version, and repeats served from a cache aren't independent runs. Only Promptfoo exports record this.
6. **`evalid baseline accept --config eval-gate.toml`** makes the candidate the new baseline. It writes a JSONL file with each run's case ID, outcome, score, tags and definition hash, and **no prompts or outputs**, plus a `.record.json` beside it: when, the commit checked out, the models, the counts and the file's hash. The gate refuses an accepted baseline that doesn't match its record or has lost it.
7. **Accepting needs a reason when the gate wouldn't pass it.** If a baseline exists and the gate blocks the candidate, can't compare it, leaves out removed or edited cases, or couldn't check some for edits, `--reason TEXT` is required. So it is when the baseline file is gone but its record remains. The record keeps the reason and what the gate said, and every later gate report shows both, so a lowered bar stays visible. A first baseline says that it wasn't compared with an earlier one.
8. **`baseline accept` isn't an MCP tool.** An agent that could move the baseline could make its own regression the standard.
9. **CI installs Evalid from a wheel committed to the consumer's repository.** The recipe in `examples/ci/` needs no access to the Evalid repository, no package index and no token, because the core has no dependencies.

## Reason

The gate's statistics were sound, but ordinary pipelines broke around them: any failing test skipped the gate, adding one case refused it, and changing every expected answer passed it.

**Accept baselines at releases, not on every merge.** `non_inferior` allows a decline up to the margin. If each passing change becomes the next baseline, small declines add up and no single gate sees them; clinical trials call this biocreep. A fixed baseline measures the total change.

## Alternatives

- **Leave out removed and edited cases by default, with a warning:** smoother, but a pull request could delete its failing cases and stay green.
- **Refuse added cases too (as before):** every suite change would then need a new baseline before anything could be gated.
- **Copy the candidate's export as the baseline:** keeps more data, but commits prompts and model outputs to the repository's history.
- **Ignore every nonzero exit from the suite command:** would also hide crashes.
- **A token that lets the workflow check out the private repository:** needs a secret in every consumer.

## Consequences

- A definition hash of short, guessable text can be confirmed by someone who guesses the text. The baseline normally sits beside the suite that already holds it.
- **Not noticed:** a change inside a file that a variable or an assertion points to (`file://context.txt`), an `assertScoringFunction` (Promptfoo doesn't export it), a changed grader model set outside the test, or any edit in an Inspect log, whose inputs Evalid doesn't read.
- **Variables generated at run time,** such as dates or random IDs, make every case look edited. Fix their values in the suite. A test's `options.prefix` and `options.suffix` count as part of the case, so changing them for the whole suite needs a new baseline.
- Promptfoo labels are recorded as written (DR-0050), so they enter the repository's history. A model name that may hold a local path isn't recorded.
- Two files with one name in different folders count as the same reference.
- **Moving a suite to another format** (Promptfoo to JSONL, say) needs a new baseline before strict mode or critical cases can pass.
- Accepted rows use the field `evalid_definition`, so a `definition` column of the user's own is still ignored.
- `compare` still refuses any difference in case IDs and doesn't check for edited cases. Ticketed.
- The recorded commit is what was checked out when the baseline was accepted. It isn't proof that the run came from it.

## Revisit when

- Teams need limits on latency, cost or score in the same gate (the next slice).
- Evalid is published, so a pinned package can replace the committed wheel.

## Amendment, 2026-12-25: latency and cost in accepted baselines

An accepted baseline also keeps each run's `latency_ms` and `cost`, except from cached responses, for the limits in [DR-0057](DR-0057-gate-limits.md).

## Amendment, 2026-12-31: `compare` checks for edited cases

`compare` now refuses cases edited under the same ID, by item 4's definition ([DR-0062](DR-0062-compare-follows-the-gate.md)). `holdout` and the other paired commands still don't.
