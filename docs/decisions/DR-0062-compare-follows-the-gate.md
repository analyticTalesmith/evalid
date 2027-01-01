# DR-0062: `compare` follows the gate on errors and edited cases, and can say "equivalent"

- **Status:** accepted (the maintainer chose the rule for errors, the new verdict and the rule for removed cases on 2026-12-31, and decided that judge calibration stays out of the gate)
- **Date:** 2026-12-31
- **Applies to:** US-79; `compare`, `gate`, `classification compare`, `holdout`, `means --better`, `review runs`. Amends [DR-0045](DR-0045-local-mcp-server.md), [DR-0055](DR-0055-gate-policy.md), [DR-0044](DR-0044-json-results.md), [DR-0046](DR-0046-verdict-badge-and-comment.md), [DR-0056](DR-0056-gate-in-a-real-pipeline.md), [DR-0059](DR-0059-fit-a-real-consumer.md) and [DR-0060](DR-0060-hand-labels-to-compare.md).

## Context

A read of the code found that `compare --gate` passed changes that `gate` blocks. With 40 passes before, and 30 passes and 10 errors after, `compare` dropped the 10 errors and reported "not worse". It also compared cases whose expected answers had changed. Agents get `compare` through MCP and not `gate`, so they had the weaker check.

`non_inferior` was also the only word for "no large decline", whether or not a large gain was possible.

## Decision

1. **`compare` counts the candidate's new errors as failures too,** by the gate's rule: errors beyond the baseline's own rate on the same case. The verdict itself still describes the evaluated cases. A warning beside it says how many cases were left out and what the verdict would be with the errors counted. `--gate` exits 1 unless both verdicts are `improved`, `equivalent` or `non_inferior`. That is the gate's strict mode: `--gate` has always blocked an inconclusive result.
2. **`compare` refuses edited cases** (exit 2): the same case ID with different inputs or checks, by DR-0056's definition. If the candidate lacks the definition the baseline records, the report warns. There is no option to leave edited cases out, as the gate has. It also refuses a run its provider cut short, as the gate does, and warns when the candidate has fewer runs than the baseline.
3. **A new verdict, `equivalent`:** the whole interval lies strictly within the margin on both sides. It passes wherever `non_inferior` does. An interval entirely above zero is still `improved`. One entirely below zero but inside the margin is `equivalent`, and the explanation says there is a small decline. Plain-language readings use the same rule, and read "About the same".
4. **Deleting a case that ran a critical check blocks,** even with `allow_case_changes`, as deleting a critical-tagged case does. This reverses DR-0059's item 4.
5. **The JSON envelope becomes `evalid.result.v2`,** because a result that read `not_worse` may now read `equivalent`. It gains a top-level `warnings` list. `badge` and `comment` still read v1 files. A `compare --gate` that exits 1 makes a badge and comment that say "blocked", as a blocked gate does.
6. **`review runs` never overwrites a file,** as `review prepare` doesn't. If either target exists, neither is written.
7. **Judge calibration and the corrected pass rate don't affect the gate.** No judge has been calibrated against real labels yet, so there is nothing to design or test a rule on. Ticketed.

## Statistics

`equivalent` is the two one-sided tests procedure read from an interval (Schuirmann 1987). With the default 95% interval, each side is tested at 2.5%, stricter than the 90% interval customary for equivalence at 5%. Using one interval for every verdict keeps them consistent. In a holdout verdict on several candidates, Holm's procedure covers the claims "better" and "not worse". The upper side of an `equivalent` reading is descriptive.

## Alternatives

| Option | Why not |
|---|---|
| Keep `compare` looser and say so | An agent or a quick check would still see "not worse" for a change that crashes a quarter of the cases |
| Count errors as failures in the verdict itself | An outage would read as a regression, with no way to see what the evaluated cases say |
| Warn about edited cases instead of refusing | The verdict would still be wrong, and DR-0056 already refuses them |
| Keep schema v1 | DR-0044 promises that a changed verdict word gets a new version; a strict reader would reject a good result without knowing why |
| Block a removed case only if it failed the check before | A change could break a passing case and then delete it, with only a warning |

## Consequences

- **A critical check that runs on every case makes any removal block,** whatever `allow_case_changes` says. To remove a case on purpose, accept a new baseline with `--reason`, which every later report shows.
- **A prompt or setting passed as a test variable makes every case look edited.** Put what you are testing in the prompt or provider, not in `vars`.
- **`compare` still doesn't cover** critical cases, critical checks or limits, and it only warns about missing repeats. It has no config to declare them in.
- **Edits in Inspect logs go unnoticed,** as in the gate: they record no case definition Evalid reads. Results from different formats may share nothing to compare; if only the candidate lacks it, `compare` warns.
- `holdout` and the other paired commands still don't check for edited cases. Ticketed.
- JSON readers that check for `evalid.result.v1` need to accept v2.

## Revisit when

- A judge has been calibrated on real labels (item 7).
- Someone needs the rest of US-44: equivalence p-values, independent groups, and a planning estimate for an inconclusive result.
