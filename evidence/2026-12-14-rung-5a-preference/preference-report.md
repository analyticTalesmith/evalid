# Pairwise preference

**Comparisons:** comparisons — 360 judgments of 4 systems, 52 ties (each counted as half a win for both systems).
**Raters:** reviewer-1 (180), reviewer-2 (180); pooled, not modelled separately.

## Verdict

No single best system can be named at this sample size. Not significantly beaten by any other system (Holm-adjusted): prompt-v3, prompt-v2, prompt-v1.

- **Warning:** 60 cases hold more than one comparison involving the same system; judgments sharing a case and a system's output are correlated, and the intervals assume they are not, so they may be too narrow.

## Strengths (Bradley-Terry)

Relative to the reference, **prompt-v1** (strength 0). A strength difference of 1 means the stronger system is expected to score about 2.7 times as many points as the weaker against each other, counting a tie as half a point each. The last column is that expected share against the reference, not the chance of being preferred: ties take some of every system's share.

| System | Judgments | Strength | 95% interval | Expected share vs prompt-v1 (ties count half) |
|---|---:|---:|---|---:|
| prompt-v3 | 180 | +0.419 | [+0.053, +0.785] | 60.3% |
| prompt-v2 | 180 | +0.359 | [-0.006, +0.723] | 58.9% |
| prompt-v1 | 180 | +0.000 | reference | 50.0% |
| prompt-v4 | 180 | -0.304 | [-0.671, +0.063] | 42.5% |

## Every pair

| Pair | Record (W–L–T) | Strength difference | 95% interval | p | Holm-adjusted p |
|---|---|---:|---|---:|---:|
| prompt-v3 vs prompt-v2 | 25–28–7 | +0.061 | [-0.304, +0.425] | 0.7448 | 0.7448 |
| prompt-v3 vs prompt-v1 | 29–18–13 | +0.419 | [+0.053, +0.785] | 0.02474 | 0.09897 |
| prompt-v3 vs prompt-v4 | 39–12–9 | +0.723 | [+0.349, +1.096] | 0.000148 | 0.0008881 |
| prompt-v2 vs prompt-v1 | 30–23–7 | +0.359 | [-0.006, +0.723] | 0.05392 | 0.1618 |
| prompt-v2 vs prompt-v4 | 35–17–8 | +0.662 | [+0.290, +1.034] | 0.0004807 | 0.002404 |
| prompt-v1 vs prompt-v4 | 28–24–8 | +0.304 | [-0.063, +0.671] | 0.1049 | 0.2097 |

## Does one ranking fit?

Deviance 1.856 on 3 degrees of freedom, p = 0.6028 (χ² test against one win rate per pair).
No departure from a single ranking was detected.
Ties count as half-wins, which makes this test conservative: it can miss a departure.

## Interpretation limits

- Intervals are model-based (Wald) and assume independent judgments. Several judgments of the same case are correlated, so the intervals may be too narrow. Half-win ties have the opposite effect, making them somewhat wide.
- A system named best may rest partly on pairs never compared directly; the model links them through the other systems.
- The pair intervals are not adjusted for multiplicity; the verdict uses the Holm-adjusted p-values.
- A preference shows which outputs the raters favoured, not that the favoured outputs are correct; check the order effects with `eval-platform bias position`.
