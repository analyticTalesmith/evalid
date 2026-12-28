# Labelling example (DR-0017)

Six synthetic meal plans to try the local labelling tool. Each plan either breaks the household's allergy rule or follows it. No real data.

## Run

Build the interface once (needs Node 26), then start the tool:

```powershell
npm ci --prefix labelling-ui
```

```powershell
npm run build --prefix labelling-ui
```

```powershell
uv sync --extra labelling
```

```powershell
uv run evalid label --cases examples/labelling/cases.csv --ratings reports/labels.csv --labels fail,pass --hidden-rater judge-v1
```

Open http://127.0.0.1:8765/ on the same machine.

## Double review

1. **Label.** Each rater enters their own name and labels every plan. Each rater gets a different order and sees only their own labels. Number keys choose a label.
2. **Adjudicate.** When everyone has finished, open **Adjudicate**:
   - set the reference label on each disagreement;
   - then use **Adopt agreed labels** for the cases where the raters agreed.

   Reference labels are saved as rater `adjudicated`.
3. **Analyse.** `reports/labels.csv` follows the DR-0014 ratings format, so the analysis commands read it directly:

```powershell
uv run evalid agreement --ratings reports/labels.csv --scale nominal --exclude-rater adjudicated --exclude-rater judge-v1
```

`--exclude-rater` keeps the reference and the judge out of agreement between people; the report names who was left out. Rows already in the ratings file must carry the same `case_type` as `cases.csv`, or the tool refuses to start (the analysis commands would refuse the file later). If the judge's verdicts are in the same file under `judge-v1`, `--hidden-rater judge-v1` keeps them out of view of both the raters and the adjudicator. `evalid judge` can then compare the judge against the `adjudicated` reference.

The server listens on 127.0.0.1 only and makes no network calls. Run one tool per ratings file: if anything else changes the file, the tool stops saving and asks for a restart.

Blinding depends on each person using only their own name: the tool has no logins.

**Trust model ([DR-0038](../../docs/decisions/DR-0038-local-trust-boundaries.md)):** the tool is for one machine and the people at it. Any program on that machine can read the cases and write labels, and the adjudication view shows every rater's labels by design, so it is not a way to keep raters from each other. Case IDs and case types in `cases.csv` may not start with `=`, `+`, `-` or `@`, because they go into the ratings file a spreadsheet may open; requests over 1 MiB are refused.
