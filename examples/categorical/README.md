# Example: categorical outcomes across independent groups (DR-0028)

**Synthetic data.** Three prompt variants each handle their own 200 support tickets. Each ticket is seen by one variant only, so the groups are independent. Each ticket's outcome is one of `resolved`, `escalated`, `wrong-answer` or `refused`.

[generate.py](generate.py) (seed 20261227) plants a difference: `terse` refuses more often (true 20% against 6%) and resolves less. `baseline` and `friendly` share one distribution. The file is one row per ticket: `unit_id,group,outcome`.

```
uv run evalid categorical --data examples/categorical/tickets.csv --group baseline --group terse --group friendly --output reports/categorical.md
```

## What it shows

Checked by `tests/test_categorical_example.py`.

- **A difference is detected.** Pearson χ² is 16.06 on 6 df, p 0.014. Every expected count is at least 5, so the χ² approximation is used.
- **It is small.** Cramér's V is 0.12, 90% interval [0.08, 0.16]. Each end is a one-sided 95% bound, so the lower end is above 0 exactly when the χ² test detects a difference (DR-0028 amendment).
- **The cells show where it comes from:**
  - `terse` refuses 31 of 200 tickets (15.5% [11.1%, 21.2%]), against 12 of 200 (6.0%) for each of the other two;
  - its adjusted residual for `refused` is +3.80, and for `resolved` −2.58;
  - every other cell is within ±2.
- **The residuals are descriptive.** They point to cells to look at; they are not tests corrected for multiplicity.

## A sparse pilot

`pilot.csv` holds 8 tickets per variant for `baseline` and `terse`:

```
uv run evalid categorical --data examples/categorical/pilot.csv --group baseline --group terse --output reports/pilot.md
```

- **All 6 expected counts are below 5**, so the report uses the Fisher-Freeman-Halton exact test instead of χ², and says why.
- **The two variants happened to get identical counts**, so p is 1 and Cramér's V is 0.
- **The report says no difference was detected, not that the variants match.** The interval for V runs to 0.35, but the report marks that bound as the method's floor, √(df / (n (k − 1))), and not a confidence bound: with a χ² of 0, the interval cannot be inverted at its upper end. It also warns that the V interval relies on the χ² approximation, which these counts make rough. Eight tickets each are too few to say how large a difference remains possible.
