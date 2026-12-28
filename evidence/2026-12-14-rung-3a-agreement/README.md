# Rung 3a evidence: rater agreement, US-12 (2026-12-14)

**Claim:** A builder with independently rated cases can see, for each rubric dimension:
- raw agreement with an interval;
- a chance-corrected estimate with an interval: Cohen's κ for two raters on a nominal scale, and Krippendorff's α (nominal, ordinal or interval) for any number of raters and missing ratings;
- each rater's rating counts;
- disagreement by case type;
- the disagreeing cases, as an adjudication worklist under a stated protocol.

**State:** verified locally on Windows. Synthetic and published data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 511 tests pass; ruff and pyright strict are clean.

| US-12 scenario step | Evidence |
|---|---|
| Independently rated cases, rater IDs, a declared scale and an adjudication protocol | Ratings CSV contract (DR-0014) with structural errors refused by line; `--scale` required; `--adjudication` echoed, and its absence flagged. Independence is stated as an assumption: the file cannot show it |
| Raw agreement and a chance-corrected or scale-appropriate estimate with uncertainty | Wilson or case-bootstrap interval for raw agreement; κ with the Fleiss, Cohen and Everitt (1969) interval; α with a seeded case-bootstrap interval; warnings for small or skewed dimensions |
| Disagreement by rubric dimension and case type | One section per dimension, never pooled; case-type table; adjudication worklist |

Reference checks (`test_agreement.py`):
- Krippendorff (2011) worked example: α nominal 0.743, ordinal 0.815, interval 0.849, and observed agreement 0.800;
- the standard two-rater κ example (0.40);
- statsmodels `cohens_kappa` κ and standard error, to 1e-12;
- κ interval coverage of 93–97% at 120 cases (2,000 replicates);
- invariance properties for α.

Invalid and boundary cases covered by tests:
- unknown, duplicate or missing columns;
- ragged rows and blank IDs;
- duplicate ratings and conflicting case types;
- non-UTF-8 files;
- multi-line quoted notes;
- non-numeric ratings on numeric scales;
- undefined κ and α;
- withheld intervals;
- the κ clip at 1;
- a rater only on single-rated cases;
- a sparse dimension, skipped rather than fatal;
- Markdown escaping;
- notes never reaching the report or stdout.

## Runs

[runs.txt](runs.txt) and [meal-plan-agreement.md](meal-plan-agreement.md): the synthetic meal-plan reviews and the published Krippendorff data through the CLI (see `examples/agreement/README.md`).

| Dimension | Raw agreement | Cohen's κ | Krippendorff's α | To adjudicate |
|---|---:|---:|---:|---:|
| allergen | 91.3% [85.7%, 94.9%] | 0.765 [0.644, 0.886] | 0.765 [0.633, 0.873] | 13 |
| tone | 70.7% [62.9%, 77.5%] | 0.413 [0.266, 0.561] | 0.415 [0.267, 0.564] | 43 |

## Review

A fresh-eyes reviewer found no blocking defect. Fixed:
- raw agreement's definition in DR-0014 did not match the code for more than two raters, and that value had no reference check;
- the κ coverage claim named only its best case (the interval covers about 92% at 30 cases and about 87% with 10% positives), so the report now warns on small or skewed dimensions;
- the 10% undefined-resample rule, the direction of its bias, the κ clip and an undocumented interval stretch were missing from the record (the stretch is removed);
- a rater who appeared only on single-rated cases blocked κ;
- one sparse dimension aborted the whole file;
- report and reader tests were missing.

Ticketed in the journal:
- a case bootstrap for κ at small n;
- weighted κ and per-dimension scales;
- semicolon-separated spreadsheet CSVs;
- an α coverage simulation.

## Limits

- Agreement is reliability, not validity.
- The tool cannot verify independent rating.
- Case-type rows are descriptive.
- Intervals at the ~30-case calibration set are rough, and the report warns about this.
