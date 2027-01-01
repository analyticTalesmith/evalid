# Example: compare two versions by hand (DR-0060)

Twelve support questions, answered by two made-up versions of an assistant. You label the answers without knowing which version wrote which, then `compare` says whether the candidate is better.

## 1. Mix the outputs

`baseline.csv` and `candidate.csv` hold one output per case: `case_id,content`. Both need the same case IDs.

```powershell
uv run evalid review prepare --baseline examples/review/baseline.csv --candidate examples/review/candidate.csv --cases reports/review/cases.csv --key reports/review/key.csv
```

`cases.csv` holds the outputs in a shuffled order under IDs such as `item-001`. When both versions gave the same output for a case, it appears once. `key.csv` records what each item is: **don't show it, or the two input files, to the people labeling.** The command refuses to replace either file, so a key can't be swapped out from under labels already made. `review runs` in step 3 doesn't overwrite files either.

## 2. Label

```powershell
uv run evalid label --cases reports/review/cases.csv --ratings reports/review/labels.csv --labels pass,fail
```

The [labeling example](../labelling/README.md) shows how to build the page and how two people review each other. To skip this step here, use the included `examples/review/labels.csv` in the next one.

## 3. Turn the labels into two runs

```powershell
uv run evalid review runs --ratings examples/review/labels.csv --key reports/review/key.csv --baseline reports/review/baseline.jsonl --candidate reports/review/candidate.jsonl
```

How each item is decided:

| Ratings for an item | Result |
|---|---|
| The adjudicator (`adjudicated`, or `--reference`) rated it | That rating |
| Everyone else who rated it agrees | That answer |
| They disagree | Refused: settle it on the labeling tool's **Adjudicate** page |
| Nobody rated it | Refused: label it |

Nothing is guessed or left out, because dropping the hard cases could favor either version. `pass` and `fail` are the default labels; for a 1 to 5 scale use `--pass 4,5 --fail 1,2,3`. If a judge's verdicts share the ratings file, add `--exclude-rater judge-v1`.

## 4. Compare

```powershell
uv run evalid compare --baseline reports/review/baseline.jsonl --candidate reports/review/candidate.jsonl --output reports/review/compare.md
```

With the included labels, 5 of 12 pass before and 10 of 12 after: **improved**, with a wide interval, +6.1 to +65.4 points.

## What the result does not cover

The interval reflects which cases you happened to test. It does not reflect how different raters might have judged them, so check that with `evalid agreement`. Blinding hides the version and case ID, not anything in the output text that gives a version away.
