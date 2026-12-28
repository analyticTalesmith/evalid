# DR-0057: Limits on latency, cost and score in the gate

- **Status:** accepted (the maintainer approved the slice on 2026-12-25; the details below were chosen while building it)
- **Date:** 2026-12-25
- **Applies to:** US-75, `evalid gate`, `evalid baseline accept`; extends DR-0055 and DR-0056

## Decision

1. **A `[gate.limits]` table** declares how much worse the candidate may be, before the results exist:

   | Key | Limit on | Measured as |
   |---|---|---|
   | `latency_increase = 0.2` | the typical case's latency | ratio of geometric means: a paired t interval on each case's log ratio |
   | `cost_increase = 0.1` | cost, in total or per case | ratio of means, with Fieller's interval. The decision tests each case's cost beyond the allowed share, because the ratio can lack an upper bound and still be far beyond the limit |
   | `score_decrease = 0.05` | the mean score, in the score's own units | paired t interval on the difference, widened to allow for a rare drop (item 4) |

2. **The interval decides.** Entirely beyond the limit: exceeded, and the gate blocks. Entirely inside it: within. Otherwise the limit is inconclusive, which follows `block_on` like an inconclusive pass rate: a warning by default, a block in strict mode.
3. **The case is the unit.** Repeats of a case are averaged first (for latency, the mean of the logs). Only cases both runs have, unedited, are compared.
4. **A sample without large drops doesn't rule out rare ones.** The lower end of the score interval therefore also allows for one imaginary case that fell from the baseline's top score to zero. This assumes that scores start at zero. With a limit of 0.05 on a 0 to 1 scale, a suite whose scores don't change needs about 60 cases to read as within, and one whose scores vary with an SD of 0.1 needs about 100.
5. **Not measured:** error rows, latencies of zero, latency and cost of responses Promptfoo marks as cached, and the zero cost Promptfoo exports for a model it has no price for. If cases the baseline evaluated have no value, a limit that would be within makes the gate warn, or block in strict mode. A candidate case that only errored counts as unmeasured for latency, because slow cases time out. For cost and score, errors are left to the pass rate (DR-0055).
6. **A limit that can't be checked at all is refused** (exit 2), like a critical tag no case carries: no usable value in one of the runs, a negative cost, or a baseline that cost nothing. Inspect logs give scores only.
7. **Accepted baselines keep `latency_ms` and `cost`,** except from cached responses.

## Reason

A candidate 90 times slower and 500 times more expensive passed the gate.

**The plain t interval fails for scores.** With a true decrease exactly at the limit, made of rare full drops, it read "within" in up to 82% of simulated suites. With the extra case that was at most 4.5% (nominal 2.5%), whether the other scores stayed the same or varied. An earlier version added the case only when most scores were unchanged; a little random variation was enough to switch that off. Adding it always costs small suites a warning, which is the honest answer there.

**Latency and cost need different averages.** In [simulation](../../evidence/2026-12-25-gate-limits/README.md) at the limit, the log-ratio test was wrong at most 2.7% of the time on each side (nominal 2.5%), and it finds more real slowdowns than the ratio of means. For a true 1.5 times slowdown on 20 cases:

| Timing noise | Log ratio | Ratio of means |
|---|---:|---:|
| Steady | 92% | 61% |
| Steady, with 2% of calls 20 times slower | 57% | 29% |
| Very noisy | 13% | 6% |

Latency is skewed, and one cold start can decide a mean. But a bill is a total, so an average that plays down the expensive cases would be the wrong quantity for cost. Costs can also be zero, which has no logarithm.

## Alternatives

- **Block on the observed increase, without an interval:** simple, but it blocks and passes on noise.
- **Absolute limits** (`p95 < 2 s`): a service-level check, which needs load like production's. Promptfoo's own `latency` and `cost` assertions already do this per case.
- **Decide cost from Fieller's interval alone:** misses clear increases when most baseline cases were free.
- **A limit on the 95th percentile:** what users feel most, but 60 cases have three beyond it, so an interval says almost nothing.
- **Block when the interval is above zero change,** as for the pass rate: would block a real 2% slowdown on a large suite, which nobody minds. A limit is declared so that it can be used.

## Consequences

- **A slowdown confined to a few cases can read as within the latency limit.** With 5% of cases 20 times slower, that happened in 14% to 28% of simulated suites of 5 to 200 cases. The report shows both runs' means beside the typical change. The cost limit sees such cases only on larger suites: it read "within" in 17% of suites of 20 cases, and 0.1% of 200.
- **One dominant cost can hide an increase.** If one case has nearly all the baseline's cost, even a large increase may only warn, because the total rests on that case. An increase by the same share in every case is always decided.
- **Scores below zero break the score limit's guard,** so don't use it on a scale that goes negative.
- **Noisy latency makes a weak limit:** most real slowdowns then only warn.
- **Latency depends on the machine, the provider's load and the time of day.** The baseline and candidate should run under the same conditions; the gate can't tell when they didn't.
- JSONL doesn't mark cached rows, so leave out their latency and cost.
- A limit that can't be checked refuses the run, so the report of anything else that would have blocked isn't written.
- Each limit is tested at the config's confidence level. Every added limit adds its own chance, up to about 2.5% at 95%, of blocking a change that is exactly at the limit.
- Baselines accepted before this change have no latency or cost. Accept again to use those limits.

## Revisit when

- A user needs a tail limit and has suites large enough to support one.
- The joint decision across quality, cost and latency (US-56) is built.
