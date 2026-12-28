# Rung 3d evidence: local labelling and double-review tool (2026-12-14)

**Claim:** People can label cases blind, each in their own order, and settle disagreements in an adjudication screen. The result is written straight into the DR-0014 ratings file that `agreement`, `judge` and `corrected-rate` read. Hidden raters, such as a judge sharing the file, are never shown.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised; the interface has no unit tests (checked in a browser, below).

## Checks

[checks.txt](checks.txt):
- 601 tests pass, 35 of them for the tool.
- ruff and pyright strict are clean.
- The interface type-checks (TypeScript strict) and builds.
- `npm audit` finds no vulnerabilities.

The tests cover:
- **Ratings file:** values in other rows are kept; it reads back through `CsvRatingsReader` after labelling, adjudication and adoption, starting from a file with a hidden judge's rows.
- **Case types:** case-type conflicts are refused at start.
- **Saving:** a failed save changes neither the file nor memory; a file changed on disk by another program or a second tool stops saving.
- **Blinding:** each rater gets their own order; a rater sees only their own labels; hidden raters are never shown; `case_type` is not sent to raters.
- **Names:** reserved names are refused in any letter case; names match existing raters ignoring case; formula and control characters are refused in names; formula starts in notes are kept as text.
- **Adjudication:** references can be set; adopting agreed labels never overwrites a reference, including while a reference is being set at the same moment.
- **Local only:** foreign `Host` headers are refused; changes without the tool's header are refused; no CORS headers are sent; security headers are set on responses.
- **`agreement --exclude-rater`:** excluded raters are left out, named in the report, and a misspelt name is refused.

## Browser check

Run in the in-app browser against `examples/labelling/cases.csv`, with a ratings file holding one `judge-v1` row hidden by `--hidden-rater judge-v1`:

1. **Start:** entering "Ann" asked for confirmation as a new rater before starting.
2. **Labelling:** number keys labelled the case on screen, and the next unlabelled case followed in Ann's order. Pressing "1" four times quickly labelled one case, not four; this was the reviewer's finding 2, re-checked after the fix.
3. **Adjudication:**
   - With Bob's labels added, the screen listed one disagreement (plan-05) with both raters' notes. The judge's row was not shown.
   - Setting the reference and pressing "Adopt agreed labels" gave all six cases a reference.
   - The page logged no console errors.
4. **Analysis:** `agreement --exclude-rater adjudicated --exclude-rater judge-v1` on the resulting file gave 83.3% raw agreement, κ 0.667 and α 0.686 on 6 cases.

## Review

A fresh-eyes reviewer probed the tool. These problems were fixed:
- **Unreadable file:** the tool could write a file the analysis commands refuse. A judge's rows without a `case_type` beside new rows with one made the file unreadable, in the README's own workflow.
- **Unseen cases labelled:** repeated or fast key presses labelled cases the rater had not seen yet, carrying the previous case's notes.
- **Adopt race:** "adopt agreed" could overwrite a reference set at the same moment.
- **Lost edits:** edits made outside the tool, or by a second tool, were silently overwritten.
- **Names:**
  - blank adjudicator and dimension names were accepted;
  - a hidden rater in a different letter case showed up as a person;
  - the same person in two letter cases became two raters.
- **Formula guard:** it refused ordinary "- note" bullets, yet let control characters into names.
- **Wording:** the record overstated how untouched rows are kept, and named JSON instead of the custom header as the cross-site guard.

Decided rather than fixed:
- **Install:** the tool runs from a checkout, because the built interface is not in the wheel. Shipping it is ticketed.
- **Stale references:** when a rater changes a label after adoption, the reference is not flagged as stale. Ticketed.

The security checks held under probing: host and port variants, cross-site requests and preflights, and path traversal on the static files.

## Limits

- One person at a time on one machine; no logins, so blinding relies on each person using only their own name.
- No frontend unit tests.
