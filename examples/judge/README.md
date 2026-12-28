# Judge calibration example (US-25, DR-0015)

A synthetic allergen judge compared with an adjudicated human reference. All data is generated from a fixed seed; none of it is real.

| File | What it holds |
|---|---|
| `calibration.csv` | 30 cases used to build the judge (rubric anchors, prompt wording) |
| `holdout.csv` | 120 held-out cases: the adjudicated reference, the judge, and the judge rerun with the plan's days in reverse order (`judge-v1-swapped`) |
| `allergen-rubric.md`, `judge-prompt.txt` | The rubric and prompt; the report records only their size and SHA-256 |
| `generate.py` | Recreates both CSVs |

The two CSVs share no case ID, which the tool checks.

```powershell
uv run evalid judge --holdout examples/judge/holdout.csv --calibration examples/judge/calibration.csv --judge judge-v1 --reference adjudicated --positive fail --judge-version "synthetic judge v1 (example)" --rubric examples/judge/allergen-rubric.md --prompt examples/judge/judge-prompt.txt --order-check judge-v1-swapped --output reports/judge.md
```

## Held-out results (120 cases, 36 reference fails)

| Measure | Value | 95% interval |
|---|---:|---|
| Hit rate (fails caught) | 88.9% | [74.7%, 95.6%] |
| False-alarm rate (passes flagged) | 7.1% | [3.3%, 14.7%] |
| Precision | 84.2% | [69.6%, 92.6%] |
| Cohen's κ | 0.805 | [0.689, 0.920] |
| Youden's J | 0.817 | none |

- 4 missed fails and 6 false alarms are listed by case ID for review.
- By case type, the judge misses more on multi-day plans (6 of 8 caught, against 26 of 28 for single-day). The intervals overlap widely at these sizes, so this is a lead to investigate, not a finding.
- Reordering the days changed 8 of 120 verdicts (6.7%). Six of the eight moved towards "fail", but the exact McNemar p = 0.29 shows no clear one-directional shift.
- The 30 calibration cases look slightly better (91.7% hit rate, 5.6% false alarms); they are shown as optimistic and do not enter the held-out figures.

## Limits

- Agreement with the adjudicated reference is not proof of validity: the reference can be wrong, and synthetic cases are tidier than real ones.
- The hit-rate interval spans about 21 points because only 36 held-out cases are reference fails. DR-0013's budget assumes positives are not rare.
- Any change to the judge version, rubric or prompt needs a new held-out check; the hashes make such a change visible.

## Corrected pass rate on a judge-only suite (DR-0016)

`suite.csv` holds the judge's verdicts on 400 further synthetic plans, with no human labels. `corrected-rate` re-runs the calibration above and corrects the suite's pass rate for the judge's held-out misses and false alarms:

```powershell
uv run evalid corrected-rate --suite examples/judge/suite.csv --holdout examples/judge/holdout.csv --calibration examples/judge/calibration.csv --judge judge-v1 --reference adjudicated --positive fail --judge-version "synthetic judge v1 (example)" --rubric examples/judge/allergen-rubric.md --prompt examples/judge/judge-prompt.txt --output reports/corrected-rate.md
```

| Pass rate | Value | 95% interval |
|---|---:|---:|
| Judge verdicts as given | 64.5% | [59.7%, 69.0%] |
| Corrected (Rogan-Gladen, Lang-Reiczigel interval) | 65.3% | [55.7%, 73.7%] |
| True (known only because the data is synthetic) | 66.5% | — |

The correction moves the estimate towards the truth, and its interval is honest about how little 120 held-out labels pin down the judge's error rates.
