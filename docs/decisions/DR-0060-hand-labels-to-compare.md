# DR-0060: From blind hand labels to `compare`

- **Status:** accepted
- **Date:** 2026-12-28
- **Applies to:** `evalid review prepare` and `evalid review runs`

## Context

The labeling tool (DR-0017) writes a ratings file (DR-0014); `compare` reads one run per version (DR-0047). Nothing connected them, so someone comparing two versions by hand had to build the runs themselves, and had to label outputs knowing which version wrote them.

## Decision

- `review prepare` mixes both versions' outputs into one labeling file with opaque item IDs in a seeded order, and writes a separate key. A case with identical outputs becomes one item. It never overwrites either file.
- `review runs` turns the ratings and key into two JSONL runs. The reference rater's rating wins; otherwise all raters of an item must agree. A disagreement or an unrated item is refused, and nothing is written.
- Pass and fail labels are declared (`--pass`, `--fail`, defaulting to the words themselves). Any other rating is refused.
- Both commands prepare files, so like `label` they take no `--json` and are not MCP tools.

## Statistics

Each case still gives one outcome per version, so `compare`'s paired analysis applies unchanged and extra raters are never counted as extra cases. Blind, shuffled labeling keeps rater error from leaning toward a version. The interval covers sampling of cases, not of raters; `agreement` measures that separately.

## Alternatives

| Option | Why not |
|---|---|
| Let `compare` read ratings files | Puts matching, blinding and disagreement rules inside the comparison |
| One converter from ratings to JSONL, no `prepare` | Raters would label files that show the version |
| Majority vote | Silently decides a split, and ties still need a rule |
| Drop disagreed or unrated cases | The hard cases are the ones dropped, which can bias the result |

## Revisit when

- People want scores rather than pass/fail compared (feed `means`).
- More than two versions need labeling at once.

## Amendment, 2026-12-31: `review runs` never overwrites

`review runs` refuses to replace an existing file, and then writes neither ([DR-0062](DR-0062-compare-follows-the-gate.md)).
