# Evidence: plain-language readings in every comparison report, and a margin for classification (2026-12-15)

**Claim:** every comparison report now opens with an **In plain language** section ([DR-0037](../../docs/decisions/DR-0037-plain-language-reading.md) and its amendments, US-37). This adds `categorical`, `anova`, `classification report` and `classification compare` to `means`, `repeated-measures` and the two-factor interaction. `classification compare --margin` declares the largest accuracy decline that would not matter and reads it as `compare` reads a pass rate.

**State:** verified locally on Windows.

## Checks

[checks.txt](checks.txt): the full suite, ruff and pyright strict.

The readings are rules, not new statistics. Tests in `tests/test_plain_language_reports.py` pin each reading on the shipped examples and on hand-made edge cases that a review reproduced:
- an exact McNemar test that does not confirm an interval excluding zero (5 to 0 discordant cases: borderline);
- a χ² p of 0.040 beside a Cramér's V interval starting at 0 (the interval is not quoted);
- the V floor never shown as a bound;
- tied and undefined sensitivities, and a run with one referenced class;
- accuracy below the most-common-class rate;
- small effect sizes never rounded to zero.

## Run

[run.txt](run.txt). Reports:
- **[categorical.md](categorical.md):** "Evidence that the groups differ in outcome shares" (V 0.12, χ² p 0.0135); terse gives refused more often (adjusted residual +3.80).
- **[categorical-pilot.md](categorical-pilot.md):** inconclusive (exact test, p 1). The data are too few to say how large a difference they still allow, and the method's floor is not quoted as a bound.
- **[anova.md](anova.md):** the groups differ in mean quality score (η² 0.19, 90% interval 0.08 to 0.29). The highest and lowest means are named, and the reading says that pair is not tested.
- **[router-open-set.md](router-open-set.md):** one run is described, not judged.
  - Accuracy is 76.8%, against 34.6% for always predicting the most common class.
  - It misses legal most often.
  - Coverage is 91.1%, and it flags 65.0% of out-of-scope requests.
- **[router-compare.md](router-compare.md):** evidence of improvement, +4.6 percentage points [1.8, 7.8]; the candidate finds more legal cases (unadjusted).
- **[router-reversed-margin.md](router-reversed-margin.md):** the same runs swapped, with `--margin 0.10`. The reading is "not worse by more than the margin": at most 7.8 points worse. The verdict printed is `non_inferior`.
- **Refused:** `--margin 5` exits 2 with "a positive fraction below one".
