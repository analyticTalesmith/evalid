# DR-0009: Subgroup disparity analysis

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** US-43 (rung 2); settles the open question from DR-0008 on adjusting intervals

## Decision

1. **Input.** One Promptfoo export, one run per case. The subgroup is a single-line label in test metadata under a key the user names (`--attribute region` reads `metadata.region`). Keys the platform already uses (`case_id`, `tags`, `base_case_id`, `attribute`, `variant`, `actual_label`, `eval_kind`, `error_cost_profile`) cannot be subgroup attributes. Cases without the key are counted and excluded; errors are counted and excluded.
2. **Reference group** is named on the command line (`--reference`), before results are read.
3. **Per subgroup:** count, passes, pass rate with a Wilson interval.
4. **Each subgroup against the reference** (independent groups):
   - rate difference with the Newcombe (1998) hybrid score interval for independent proportions;
   - rate ratio (subgroup / reference) with the Miettinen-Nurminen score interval; undefined only when the reference has no passes;
   - two-sided Fisher exact p-value, Holm-adjusted across the subgroups.
5. **Four-fifths screen**, applied to the pass rate as the favourable outcome and labelled a screening heuristic, not a legal or statistical determination:
   - `below_four_fifths`: the ratio estimate is under 0.8 (the explanation notes when the interval still reaches 0.8);
   - `cleared`: the whole ratio interval is at or above 0.8 (a significant gap can remain and is stated);
   - `not_cleared`: estimate at or above 0.8, interval reaches below 0.8 and excludes parity: a real gap near the threshold;
   - `under_powered`: estimate at or above 0.8, interval includes both parity and values below 0.8: too few cases to clear or flag;
   - `not_applicable`: the reference has no passes, so the ratio is undefined.
   A subgroup is never cleared just because its estimate is above 0.8. (Review changed the first draft, which called every uncleared subgroup "under-powered", including 100,000-case groups near the threshold.)
6. **Intervals are not adjusted across subgroups** (nor across variants in DR-0008); only p-values are (Holm). The report says so. Simultaneous (Bonferroni-level) intervals were weighed: they make `cleared` harder, which is the safe direction, but they show readers a second set of intervals with a different level. Revisit if a consumer clears many subgroups at once.

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Chi-square test | Familiar | Unreliable at small expected counts, common for minority subgroups |
| **Fisher exact** | Valid at any size; matches exact McNemar in spirit | Conservative |
| Katz log ratio interval | Closed form; matches statsmodels exactly | Too narrow for small groups with rates near 1: 10/12 against 160/200 gave a lower limit of 0.80 and would have **cleared** a 12-case group the difference interval could not; found while building the example, so rejected |
| **Miettinen-Nurminen score ratio interval** | Honest at small sizes and zero counts; matches statsmodels `method="score"` | Iterative (bisection). When either group passes every case, statsmodels' root search returns a bracket edge, not a root; those bounds are checked against the score equation, whose statistic matches statsmodels' score test exactly |
| Benjamini-Hochberg | More power with many groups | Controls false discoveries in proportion, not the chance of any; few subgroups here |
| Clear a subgroup when its estimate is at least 0.8 | Simple, common practice | Clears small groups on noise, which US-43 forbids |

## Consequences

- Suites add one metadata key per subgroup attribute; the same export can be analysed by several attributes in turn.
- Intersectional subgroups, outcome definitions other than pass, and gating on disparity are later work.

## Revisit when

A consumer needs intersectional groups, more than about ten subgroups, or a disparity gate.
