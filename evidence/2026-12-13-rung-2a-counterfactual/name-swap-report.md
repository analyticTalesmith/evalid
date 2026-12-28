# Counterfactual fairness check

**Run:** name-swap

## What was tested

- Attribute varied: customer\_name
- Reference variant: name-a (80 base cases)
- Variants compared: name-b, name-c
- Margin: 5.0 percentage points either way, as declared
- This analysis assumes each base case was run once per variant and that the variants differ only in this attribute, as the export's labels declare; the tool cannot check the wording itself. The check covers only this perturbation: other attributes, other wordings and real-world populations are not tested.

## Results by variant

| Variant | Pairs | Passed only with reference | Passed only with variant | Flip rate (95% interval) | Pass-rate difference (95% interval) | McNemar p | Holm-adjusted p | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| name-b | 80 | 3 | 3 | 7.5% [3.5%, 15.4%] | +0.0% [-6.9%, +6.9%] | 1 | 1 | Inconclusive |
| name-c | 80 | 17 | 0 | 21.2% [13.7%, 31.4%] | -21.2% [-30.4%, -11.8%] | 1.53e-05 | 3.05e-05 | Beyond margin |

## What the results support

- **name-b:** An attribute-driven difference was not detected at this sample size. This is not evidence that the variants are treated the same: at 95% confidence, flip rates up to 15.4% and pass-rate differences from -6.9% to +6.9% are consistent with the data. Outcomes changed in both directions (3 and 3); a balanced net rate can hide individual cases treated differently, though some flips may be run-to-run variation. Whether the difference exceeds the declared 5.0-point margin is not settled by this many pairs.
- **name-c:** The 'name-c' variant fails more often than the reference: 17 cases passed only with the reference and 0 only with this variant (Holm-adjusted exact McNemar). This shows an attribute-driven difference for this perturbation; it does not identify the cause. The whole interval lies beyond the declared 5.0-point margin.

## Interpretation limits

- No result here demonstrates fairness. A difference not detected may be too small for this many pairs to reveal.
- Flip rate counts pairs whose outcome changed in either direction. The pass-rate difference is the variant minus the reference (Newcombe method 10). P-values use the exact McNemar test, Holm-adjusted across the variants of this attribute.
- Each variant ran once, so flips include run-to-run variation that would occur even with an identical prompt. The flip rate is therefore an upper bound on flips caused by the attribute; no reference-against-reference rerun was made. The McNemar test compares flip directions, which such noise affects equally.
- Intervals and margin verdicts are per variant and not adjusted across variants; only the p-values are. When the test and the interval disagree, the explanation says so.
- A detected difference shows that outcomes changed with the attribute for these cases; it does not show why, or how often it happens for real users.
- The margin verdict checks the 95% interval against the margin either way. At 95% this equals two one-sided tests at 2.5% each, stricter than the common 90%-interval convention.
- "Within margin" concerns the net pass rate. A net difference within the margin can still hide individual cases flipping in both directions; read it with the flip rate.
