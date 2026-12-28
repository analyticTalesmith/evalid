# Judge-corrected pass rate

**Suite:** suite — **Holdout:** holdout

## Judge

- Judge rater judge-v1, version synthetic judge v1 (example).
- Rubric allergen-rubric.md, SHA-256 `8eab8691387c04470741f8603ea065d240f5e406c841ab2fb9c69efff3a6f4d4`; prompt judge-prompt.txt, SHA-256 `06db7c05962a137fe7cefa68c325bf2fdd418888db84eed32532a2a011d11156` (CRLF read as LF; text not copied).
- Failing label fail, judged against reference adjudicated.

## Judge error rates on the holdout

- Hit rate (failures caught): 88.9% (32 of 36 reference failures).
- Specificity (passes kept): 92.9% (78 of 84 reference passes).
- Youden's J: 0.817.
- Run `eval-platform judge` with the same files for the full calibration report.

## Suite

- 400 suite cases with a judge verdict; the judge flagged 142 as fail. 0 cases had no judge verdict and are excluded.

## Pass rate

| Measure | Value | Interval | Method |
|---|---:|---|---|
| Apparent pass rate (judge verdicts as given) | 64.5% | [59.7%, 69.0%] | Wilson 95% interval; uncorrected for judge errors |
| Corrected pass rate | 65.3% | [55.7%, 73.7%] | Lang-Reiczigel 95% interval (Rogan-Gladen estimate) |
| Corrected failure rate | 34.7% | [26.3%, 44.3%] | Lang-Reiczigel 95% interval (Rogan-Gladen estimate) |

The corrected rate removes the judge's expected misses and false alarms (Rogan-Gladen 1978). Its interval (Lang and Reiczigel 2014) carries the uncertainty of the suite count and of both held-out error rates.

## Interpretation limits

- The correction assumes the judge makes errors on the suite at the held-out rates. That needs the same judge version, rubric and prompt (hashes above) and a similar case mix; error rates can differ by case type.
- The held-out rates come from agreement with the reference, which is not proof of validity: if the reference is wrong, so is the correction.
- Suite cases are treated as independent.
- This corrects one suite. Comparing two versions, or gating on corrected rates, is not covered.
