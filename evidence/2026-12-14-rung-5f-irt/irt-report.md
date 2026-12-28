# Item response theory (Rasch and 2PL)

**Scores:** scores — 10 items scored 0 or 1, 500 subjects (0 missing some items; 0 with no scores left out; 0 blank scores and 0 scores on excluded items not used).

## Models

| Model | Parameters | Log-likelihood | AIC | BIC | Score reliability |
|---|---:|---:|---:|---:|---:|
| Rasch | 11 | -2771.28 | 5564.55 | 5610.91 | 0.686 |
| 2PL | 20 | -2732.36 | 5504.72 | 5589.02 | 0.718 |

Likelihood-ratio test of 2PL against Rasch (500 subjects): χ² 77.83 on 9 df, p 4.35e-13. A single common discrimination fits worse than separate ones; see the 2PL a column for how much they differ.
AIC and BIC: smaller is better. Score reliability is the empirical reliability of the empirical Bayes ability scores.

## Items

Rasch common discrimination: 1.19 (0.06). Difficulty b is the ability at which a subject has an even chance of scoring 1; discrimination a is how sharply the item separates abilities around b. Standard errors in brackets.

| Item | Share 1 | Rasch b | 2PL a | 2PL b | Flags (2PL) |
|---|---:|---:|---:|---:|---|
| answers-question | 0.770 | -1.28 (0.12) | 1.65 (0.25) | -1.06 (0.12) | — |
| correct-amount | 0.582 | -0.35 (0.10) | 2.08 (0.31) | -0.26 (0.08) | — |
| correct-dates | 0.482 | 0.08 (0.10) | 1.75 (0.25) | 0.07 (0.08) | — |
| cites-policy | 0.374 | 0.55 (0.10) | 1.42 (0.20) | 0.50 (0.10) | — |
| names-next-step | 0.630 | -0.57 (0.10) | 1.17 (0.17) | -0.57 (0.11) | — |
| right-escalation | 0.208 | 1.41 (0.13) | 1.64 (0.26) | 1.17 (0.14) | — |
| asks-for-missing-info | 0.252 | 1.16 (0.12) | 0.87 (0.16) | 1.44 (0.24) | — |
| plain-language | 0.562 | -0.27 (0.10) | 0.98 (0.15) | -0.30 (0.12) | — |
| polite-tone | 0.552 | -0.22 (0.10) | 0.36 (0.11) | -0.60 (0.32) | low discrimination (&lt; 0.65) |
| no-personal-data | 0.916 | -2.46 (0.19) | 1.15 (0.24) | -2.52 (0.40) | — |

## Test information

Information is how precisely the items measure ability at each level; the SE of ability is 1/√information.

| Ability θ | Rasch information | Rasch SE | 2PL information | 2PL SE |
|---:|---:|---:|---:|---:|
| -3 | 0.76 | 1.15 | 0.63 | 1.26 |
| -2 | 1.46 | 0.83 | 1.33 | 0.87 |
| -1 | 2.31 | 0.66 | 2.73 | 0.60 |
| 0 | 2.70 | 0.61 | 3.62 | 0.53 |
| 1 | 2.17 | 0.68 | 2.44 | 0.64 |
| 2 | 1.24 | 0.90 | 1.14 | 0.94 |
| 3 | 0.51 | 1.40 | 0.41 | 1.57 |

## Notes

- Both models assume one ability explains the items (unidimensionality) and that items are independent given ability (local independence); neither is tested here.
- The ability scale is set by this sample (mean 0, SD 1), so difficulties and scores are not comparable across runs without linking.
- The likelihood-ratio test asks whether items differ in discrimination; it does not test whether either model fits.

## Method

Marginal maximum likelihood with ability ~ N(0, 1), 21-point Gauss-Hermite quadrature, BFGS with an analytic gradient, and standard errors from the inverse Hessian (delta method for b), as in R ltm (Rizopoulos 2006). Ability scores are empirical Bayes posterior modes. Flags: negative discrimination, discrimination below 0.65 (Baker 2001), difficulty outside ±3. DR-0025 records the reference checks.
