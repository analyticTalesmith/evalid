# Rater agreement examples (US-12, DR-0014)

Two ratings files in the CSV format of [DR-0014](../../docs/decisions/DR-0014-ratings-file-and-agreement-methods.md). Both are synthetic or published; neither holds private data.

## `krippendorff-2011.csv`: the published worked example

Four observers rate twelve units on a 1–5 scale, with missing ratings. It is from Krippendorff (2011), "Computing Krippendorff's Alpha-Reliability", section C. The tool reproduces the published values:

```powershell
uv run evalid agreement --ratings examples/agreement/krippendorff-2011.csv --scale nominal --output reports/k2011-nominal.md
```

| Scale | Published α | Tool |
|---|---:|---:|
| nominal | 0.743 | 0.743 |
| ordinal | 0.815 | 0.815 |
| interval | 0.849 | 0.849 |

Cohen's κ is not shown here: there are four observers, and κ needs exactly two.

## `meal-plan-reviews.csv`: two reviewers, two dimensions

150 synthetic meal plans, each rated by two reviewers on two dimensions:

- `allergen` (`pass` or `fail`): a clear rule, so reviewers seldom differ;
- `tone` (`warm` or `flat`): a judgement call, with more disagreement on multi-day plans.

Reviewer B skipped three tone ratings (blank cells). `generate.py` recreates the file from a fixed seed:

```powershell
uv run python examples/agreement/generate.py
```

```powershell
uv run evalid agreement --ratings examples/agreement/meal-plan-reviews.csv --scale nominal --adjudication "A third reviewer settles each disagreement; original ratings are kept." --output reports/agreement.md
```

| Dimension | Cases | Raw agreement | Cohen's κ | Krippendorff's α | To adjudicate |
|---|---:|---:|---:|---:|---:|
| allergen | 150 | 91.3% [85.7%, 94.9%] | 0.765 [0.644, 0.886] | 0.765 [0.633, 0.873] | 13 |
| tone | 147 | 70.7% [62.9%, 77.5%] | 0.413 [0.266, 0.561] | 0.415 [0.267, 0.564] | 43 |

What it shows:

- 91% raw agreement on `allergen` is only κ 0.77, because most plans pass and chance agreement is already high.
- `tone` agreement is moderate at best. Before a judge is calibrated against these ratings (US-25), the 43 disagreements need adjudicating, and the rubric for `tone` probably needs sharper anchors.
- Multi-day plans disagree more on `tone` (67% raw agreement against 72%), but the case-type rows have no interval and that gap is within noise.

## Limits

- Agreement is reliability, not validity: both reviewers can be wrong together.
- The tool cannot tell whether the reviewers rated independently.
- The synthetic data has a known structure; real reviewers will disagree in less tidy ways.
