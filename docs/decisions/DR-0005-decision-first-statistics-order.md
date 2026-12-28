# DR-0005: Decision-first statistics order within the ladder

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** rung contents in the roadmap (refines the mapping that DR-0004 introduced; DR-0004's decision stands)

## Decision

Order statistical work by how directly it settles a practitioner's decision about a prompt or system change:

1. **Rung 1** adds, before the reusable workflow's gate: a predeclared-margin verdict (better / not worse / worse / inconclusive, using non-inferiority and equivalence logic; US-15, US-37), precision and sample-size planning (US-26), repeated runs per case with flakiness and cluster-level resampling (US-13), a zero-failure upper bound (US-40), and a regression drill-down listing flipped cases by tag (US-38, comparison part).
2. **Rung 2** adds fairness: counterfactual paired variants (US-42) first, then subgroup disparity with intervals, multiplicity control and a labeled four-fifths screen (US-43).
3. Rung 3 (judge calibration, κ, Rogan-Gladen) is unchanged. ROC and threshold choice (US-07) feed calibration. Specialist methods (α, ICC, IRT, ANOVA, item analysis) stay in rungs 4–5 or later.

Decided by the maintainer on 2026-12-13 after reviewing a ranked proposal.

## Reason

The existing comparison reports "uncertain" and stops; a builder still cannot tell whether to ship. A declared margin turns the same paired evidence into a decision. Planning shows whether a suite can answer its question at all, repeated runs separate model nondeterminism from real change, and a gate built on these is meaningful. Counterfactual tests reuse the paired machinery and need no real demographic data.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Keep DR-0004's mapping (ROC and thresholds next) | Follows the original plan literally | The gate would decide on raw pass rates; ROC helps few prompt-change decisions directly |
| **Decision-first order** | Every method added changes a ship/block decision | Rung 1 grows; ROC waits until calibration needs it |
| Breadth first (cycle 1 tests: ANOVA, independent tests) | Broader method catalogue | Least decision value for typical prompt work |

## Consequences

- New stories US-42 and US-43; roadmap rung table updated.
- The reusable workflow gates on the margin verdict, not on a raw pass-rate threshold.

## Revisit when

A consumer's decision needs a method from a later rung first.
