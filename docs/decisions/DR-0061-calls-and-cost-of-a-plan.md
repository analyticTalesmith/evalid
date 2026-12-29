# DR-0061: Calls and cost of a plan

- **Status:** accepted
- **Date:** 2026-12-29
- **Applies to:** every kind of `evalid plan`

## Context

`plan` said how many cases a study needs but not what they cost. Repeats, a second version and an AI judge each multiply the calls, so a suite large enough to decide can cost many times what its case count suggests. On a local model the same calls cost hours.

## Decision

- Every kind of plan takes `--repeats`, `--judge-calls` (per output), `--price-per-call` and `--judge-price-per-call`. The two comparison plans, `paired` and `detectable`, count both versions, or only the new one with `--saved-baseline`.
- Model calls = cases x repeats x versions. Judge calls = model calls x judge calls per output.
- `--budget` (money) and `--max-calls` say how many cases fit, and what that many can do: the difference they detect, the margin they can check, the failure rate they bound or the interval's half-width. With both, the smaller one decides.
- Prices come from the user and carry no currency. Evalid ships no price list.
- A judge without a price is refused when the model has one, because the total would be too low. A local model or judge is priced 0.
- The JSON result gains a `cost` object when any of these options is given. Nothing else in it changes.

## Statistics

The sample sizes don't change with `--repeats`. They are for one run per case, and repeats of a case are not extra cases. The output says so. A repeated comparison on fewer than 20 cases gets no verdict from `compare`, so the plan promises none.

For a fixed number of calls, more cases beat more repeats when the aim is the average difference. With `n` cases of `r` repeats and `T = n r` calls on each side, the variance of the mean difference is `(between-case + within-case / r) / n`, which equals `(r x between-case + within-case) / T`. It never falls as `r` rises, and it grows when the true difference varies between cases. Repeats are for measuring how consistent one case is, or for finding intermittent failures.

The margin a smaller suite can check inverts the plan's own non-inferiority formula, so both share its approximation.

## Alternatives

| Option | Why not |
|---|---|
| A built-in price list | Goes stale silently, and prices depend on tokens, tier and contract |
| Estimate from tokens per call | Two more guesses; the user can multiply them into a price per call |
| Read cost from an earlier run | Useful, but needs a run first; it can fill in the price later |
| Stop a run early when the answer is clear | Could save many calls, but checking results as they arrive raises false positives unless the design allows for it. It needs its own decision |

## Revisit when

- People keep working out the price from an earlier export by hand.
- A sequential design is wanted.
