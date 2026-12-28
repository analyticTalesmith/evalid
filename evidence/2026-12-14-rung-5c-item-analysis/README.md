# Rung 5c evidence: item analysis (2026-12-14)

**Claim:** A builder whose score is a sum of items can see how well the items hang together, with Cronbach's α and its interval. The items can be rubric items for each output, or eval cases for each system. For every item the report gives:
- its mean;
- its correlation with the other items, with an interval;
- α if the item were deleted;
- screening flags, which the report says are not grounds for deletion on their own.

The platform makes no model calls.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Checks

[checks.txt](checks.txt): 973 tests pass, 44 of them for this slice. ruff and pyright strict are clean.

| Check | Reference | Tolerance |
|---|---|---|
| α and its Feldt interval | pingouin `cronbach_alpha` docstring, `cronbach_alpha` dataset (15 subjects × 10 items, transcribed from the source repository): α 0.5917188485995826, [0.195, 0.84] | 1e-12; 3 printed decimals |
| α and its interval, α if deleted | ICC(C,k) and its interval from the rung 4a code, on the full and every reduced matrix | 1e-12; 1e-9 |
| Corrected item-total correlations and Fisher z intervals | SciPy `pearsonr(...).confidence_interval`, all 10 items at 90% and 95% | 1e-9 relative |
| α for 0/1 items | KR-20 from its own formula | 1e-12 |
| Feldt interval coverage | 400 simulated data sets of parallel items | 92–98% at a nominal 95% |

pingouin's documentation page is gone (HTTP 404). The printed example and the data come from its source repository: the docstring of `reliability.py` and `datasets/cronbach_alpha.csv`.

## Run

On [`examples/item-analysis/`](../../examples/item-analysis/README.md): a 7-item rubric scored on 80 answers ([run.txt](run.txt), [item-analysis-report.md](item-analysis-report.md)).

- **α = 0.767 [0.679, 0.837].**
- **`length`** does not track quality: its correlation with the rest is 0.052 [−0.170, 0.268], and α rises to 0.806 without it.
- **`safe`** is flagged as well, because 95% of answers pass it. The README explains why it should become a separate gate rather than be deleted. Without both items, α is 0.840.

## Review

The reviewer confirmed:
- the direction of the Feldt interval, by three independent checks;
- the Fisher z intervals;
- the flag logic;
- that the reference checks are not circular.

It found two floating-point bugs on fractional scores, the most likely input from 0–1 judges. Both are fixed:
- **Equal totals slipped past the refusal.** Equal totals built from decimals (0.7 + 0.1 against 0.4 + 0.4) are not equal as floats, so the zero-variance refusal was missed. The report printed α = −3e31.
- **Constant items went unflagged.** An item that is 0.1 for every subject was flagged "weak" with an interval, instead of "zero variance".

Constancy is now tested exactly, on the decimal scores as written. Running the new tests against the original code showed that they fail there.

Also fixed:
- `nan`, `inf` and `1_000` are refused by the reader, with a line number;
- subjects whose every score is blank are counted as dropped;
- a negative α gets its own note and wording;
- refusals name the least-scored items and say when `--exclude-item` caused them;
- the α note now states the uncorrelated-errors assumption, which one judge scoring every item can violate;
- example README wording;
- tests for the floor flag, the over-10%-dropped warning, the correlation edge cases and the weak flag.

## Limits

- Complete subjects only.
- α assumes items that measure one thing equally well, with uncorrelated errors.
- No ω, IRT or DIF; these are ticketed.
- Flags screen; they do not decide.
