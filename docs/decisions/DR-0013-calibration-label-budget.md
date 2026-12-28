# DR 0013: Calibration label budget of about 150 human labels

- **Status:** accepted
- **Date:** 2026-12-14
- **Applies to:** rung 3 (US-12, US-25, Rogan-Gladen corrected pass rates); feeds a consumer's judge calibration

## Decision

The maintainer chose about 150 human labels for rung 3 judge calibration, not about 60.

Reading used until the maintainer says otherwise: 150 labels in total per judge and rubric, split into
- about 30 **calibration** labels: rubric anchors, judge prompt checks and any threshold choice;
- about 120 **held-out** labels: the only labels used for agreement, hit rate, false-alarm rate and the Rogan-Gladen correction.

The two sets share no cases (US-25: calibration examples are distinct from held-out examples).

## Reason

Precision of the held-out estimates, at a judge that agrees with humans 90% of the time (95% intervals; Wilson half-widths for rates, asymptotic half-width for Cohen's κ):

| Held-out labels | Human-positive share | Hit-rate half-width | False-alarm half-width | κ half-width |
|---:|---:|---:|---:|---:|
| 150 | 50% | ±6.7 points | ±6.7 points | ±0.10 |
| 120 | 50% | about ±7.7 points | about ±7.7 points | about ±0.11 |
| 150 | 30% | ±9.3 points | ±5.9 points | ±0.11 |
| 60 | 50% | ±11.1 points | ±11.1 points | ±0.15 |
| 60 | 30% | ±14.8 points | ±9.1 points | ±0.18 |

At about 60 labels the Rogan-Gladen correction inherits hit and false-alarm intervals wide enough that a corrected pass rate is rarely more informative than the raw one. About 150 keeps both rates within about ±8 points when positives are not rare.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| **About 150 labels** | Hit and false-alarm rates within about ±8 points at balanced prevalence | About 2.5 times the labelling time |
| About 60 labels | Quick to label | Intervals about 1.6 times wider; corrected pass rates seldom informative |
| 150 held-out plus a separate calibration set | Full 150-label precision | More labelling than the maintainer chose |

## Consequences

- Rung 3 tools report the held-out size and the human-positive count next to every rate, and refuse a corrected pass rate when hit rate plus false-alarm complement is not above 1 (Youden's J ≤ 0).
- When human positives are rare (under about 30% of held-out cases), the hit-rate interval widens fast; the report says so rather than enriching the sample, because enrichment needs reweighting that rung 3 does not add.
- The labelling tool and examples plan for about 150 cases per judge and rubric.

## Revisit when

- The maintainer means 150 held-out labels plus a separate calibration set.
- Observed human-positive share on a consumer is under about 30%, making the hit rate too imprecise.
- A consumer needs subgroup-level judge accuracy (each subgroup then needs its own labels).
