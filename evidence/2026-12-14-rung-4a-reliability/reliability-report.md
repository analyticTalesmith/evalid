# Score reliability across raters

**Ratings:** scores

## Design

- Two-way crossed design: 60 cases, each scored by the same 3 raters (judge-a, judge-b, judge-c).
- 1 case not scored by every rater was dropped.
- Scores are treated as interval numbers; an ordinal rubric is assumed to have roughly equal steps.

- Raters were declared **random**: they stand for a wider pool of comparable raters or judges, so the figures describe a score from any such rater.
- Agreement was declared **absolute**: scores are read against a fixed threshold or compared across raters, so a rater who is consistently more lenient or harsher counts as error.

## Reliability

| Score used | Form | Estimate | 95% interval | SEM (score units) |
|---|---|---:|---|---:|
| One rater's score | ICC(A,1) | 0.498 | [0.286, 0.665] | 0.711 |
| Mean of 3 raters' scores | ICC(A,k) | 0.748 | [0.546, 0.856] | 0.411 |

The ICC is the share of score variance that comes from real differences between cases. The standard error of measurement (SEM) is in score units: roughly how far a score typically sits from the case's long-run mean over comparable raters, counting each rater's leniency or harshness as error.

## Where the variance comes from

| Source | Variance | Share |
|---|---:|---:|
| Cases (real differences) | 0.501 | 49.8% |
| Raters (leniency or harshness) | 0.140 | 13.9% |
| Residual (rater-by-case and noise) | 0.365 | 36.3% |

For comparison, the one-way ICC(1,1), which ignores which rater gave which score, is 0.473 [0.320, 0.618].

## Raters on the complete cases

| Rater | Cases scored (all) | Mean (complete cases) | SD (complete cases) |
|---|---:|---:|---:|
| judge-a | 61 | 2.900 | 1.100 |
| judge-b | 60 | 3.517 | 0.965 |
| judge-c | 60 | 2.817 | 0.676 |

A rater whose mean differs from the others is lenient or harsh; one with a much smaller SD may be keeping to the middle of the scale.

## Interpretation limits

- No reliability cutoff is applied. What counts as enough depends on how the scores are used and what an error costs; compare the interval and the SEM with your own tolerance.
- Intervals assume the normal two-way model (McGraw and Wong 1996); the absolute-agreement interval uses approximate degrees of freedom.
- Reliability is not validity: raters can agree and all be wrong.
- Only raters and cases are modelled. Repeated runs of a judge, rubric items or occasions are not separated (generalizability theory is planned for rung 5).
