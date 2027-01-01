# DR 0046: The verdict badge and the pull-request comment

- **Status:** accepted
- **Date:** 2026-12-22
- **Applies to:** `evalid badge`, `evalid comment`

## Decision

Two commands turn a result saved with `--json` (DR-0044) into something to share. They read only the envelope, so they work the same after any command, after the MCP server and in CI, and never see prompt or output text (DR-0002).

- **`evalid badge --result R.json [--format svg|text] --output PATH`** makes a flat two-part badge: `evalid` on the left; on the right the verdict word in bold, the estimate with its interval, and the sample. For example `evalid | improved · +23.3 pts [+12.1, +35.5] · n=60 paired`. The text format is the same line for logs.
  - **Only a directional verdict gets a badge** (`compare`, `gate`, `classification compare`, or `means` or `repeated-measures` with `--better`). A result with a `null` verdict, a failed command's envelope, another schema or malformed JSON is refused with exit 2.
  - **The estimate** is a paired difference in proportions, in percentage points, for `compare`, `gate` and `classification compare`; a mean difference in the metric's units, with enough decimals for three significant figures, for `means`. Other results show the verdict alone.
  - **Colors** are one per verdict, each at least 4.5:1 against the white text (WCAG AA, tested). The word is always shown, so color is never the only signal. The SVG has `role="img"`, an `aria-label` and a `<title>` that includes the confidence level.
  - **All text from the data is XML-escaped.**
- **`evalid comment --result R.json --output PATH`** writes a Markdown comment: the marker line `<!-- evalid:comment -->`, then `### Evalid: **improved**`, the command, the sample and the confidence level, the gate's consumer and result, the estimate, the margin decision's explanation, and every plain-language reading. A result with no verdict gets "no directional verdict" and its readings.
  - **Text from the data is made inert:** HTML is escaped and `@` becomes `&#64;`, so a group or consumer name can't add markup or mention people.
  - **Posting is the workflow's job** (for example `gh pr comment --body-file`). The marker lets it find and update its earlier comment.

## Reason

The verdict is the product's recognizable output ([product brief](../product/evalid.md)). Making both from the saved envelope keeps one source of truth: a badge can't disagree with the JSON, and JSON can't disagree with the report.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **Separate commands that read the saved JSON** | One code path for every command, MCP and CI; nothing reruns | One more step in a workflow |
| A `--badge` option on each command | One step | Repeated on every command, and only after a fresh run |
| A badge service (shields.io endpoint JSON) | Live badges in READMEs | Needs hosting or a public file; no spend allowed now |
| Posting the comment from evalid | One command in CI | Needs a GitHub token and network access, which evalid avoids |

## Consequences

- The text width in the SVG is estimated (6.6 px a character at 11 px Verdana) and fixed with `textLength`, so the badge never overflows; spacing can be slightly tighter or looser than a font-measured badge.
- A shields.io endpoint format can be added later as another `--format`.

## Revisit when

A hosted Evalid exists (live badges), or a workflow needs the comment posted by evalid itself.

## Amendment, 2026-12-25

For a `gate` result, the comment opens with the gate's status when it is `blocked` or `warning`, and names the comparison's verdict below it. A blocked gate's badge reads "blocked" in the `worse` color, so a change stopped by a critical case never shows as "improved" ([DR-0055](DR-0055-gate-policy.md)). Other badges and comments are unchanged.

## Amendment, 2026-12-31: new errors and warnings

Badges and comments read v1 and v2 results ([DR-0062](DR-0062-compare-follows-the-gate.md)). `equivalent` has the color of `not_worse`. When `compare` found new errors, the sample says how many, and the comment shows the result's warnings.
