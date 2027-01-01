# DR-0055: The gate blocks regressions and critical failures, and warns on inconclusive

- **Status:** accepted (the maintainer, 2026-12-25)
- **Date:** 2026-12-25
- **Applies to:** US-73, `evalid gate`; amends DR-0007 and DR-0046

## Decision

1. **`block_on = "regression"` is the default.** `regressed` blocks. `inconclusive` passes with a warning that states the largest decline the interval can't rule out. `non_inferior` and `improved` pass.
2. **`block_on = "not_shown_safe"`** keeps DR-0007's rule: only `non_inferior` and `improved` pass.
3. **`critical_tags`** lists tags whose cases must all pass. A case is critical if either run gives it a listed tag, so a candidate can't drop the tag to escape the check. Any failure or error in any of its candidate runs blocks, whether or not the baseline failed too. No statistics are involved. A listed tag that matches no case is refused (exit 2). A case missing from one run is refused already.
4. **New candidate errors can block.** The comparison leaves out cases with errors, so a candidate that mostly crashes would read as `inconclusive`. An error is new when the baseline evaluated the case and had fewer errors on it. When there are new errors, the gate compares again with them counted as failures and applies the same policy to that result: `regressed` blocks, and `inconclusive` warns or, in strict mode, blocks. The job summary also shows how many cases were left out because of errors.
5. **No verdict isn't the same as inconclusive.** Repeated runs with fewer than 20 cases, or where every case changed by the same amount, get no verdict (DR-0054). By default these block when the observed decline is at least the margin, and otherwise pass with a warning.
6. **The gate has a status:** `passed`, `warning` or `blocked`, with reasons. It appears in the report, JSON summary, job summary, GitHub output, badge and comment. Critical case IDs and tags appear only in the full report and the `--json` result; the JSON summary repeats the config's tags. The four verdict words are unchanged and still describe only the comparison. Exit codes stay 0, 1 and 2; a warning exits 0.
7. `compare --gate` and `holdout verdict --gate` are unchanged: they pass only on `improved` or `non_inferior`.

## Reason

A pull-request gate that blocks most harmless changes gets switched off. Simulated on paired cases at 95% with a 5-point margin (3,000 replicates; 5% of cases newly fail and 5% newly pass when nothing really changed; the rest behave the same in both runs, 80% passing; script and output in [evidence](../../evidence/2026-12-25-gate-policy/README.md)):

| True change | Cases | Strict blocks | Default blocks | Blocking on any extra failure |
|---|---:|---:|---:|---:|
| None | 60 | 82% | 2% | 42% |
| None | 200 | 38% | 2% | 44% |
| None | 500 | 8% | 3% | 49% |
| 10-point decline | 60 | 100% | 41% | 96% |
| 10-point decline | 200 | 100% | 91% | 100% |

## Alternatives

- **Keep blocking on inconclusive by default:** safest for a release, but it blocks a harmless change 82% of the time at 60 cases. Kept as strict mode.
- **Block on any extra failure:** blocks 42 to 49% of harmless changes on noise, and more cases don't help. Critical tags give this rule to the few cases that deserve it.
- **Block only on critical cases that newly fail:** easier to adopt on a suite that already fails some, but it accepts a critical failure for being old.

## Consequences

- **The default misses more real regressions on small suites:** a 10-point decline on 60 cases passes with a warning more often than it blocks. `evalid plan detectable` shows what a suite can catch. Use strict mode on a larger suite before a release.
- Existing configs become more lenient without being edited. Evalid is unreleased, so no version is broken.
- Critical cases that pass show only that those cases passed. `evalid plan zero-failure` gives the failure rate that many clean cases can rule out.
- Tags come from Promptfoo's `metadata.tags` or JSONL's `tags`. Inspect AI logs carry none here, so `critical_tags` is refused when neither run has them.

- **Missing repeats aren't noticed.** If a candidate's crashed runs never reach its export, a critical case is judged on the runs that did. Ticketed.

## Revisit when

- A consumer wants separate margins or gates per tag or eval kind in one config.
- Teams on the default report regressions that passed with a warning and were ignored.

## Amendment, 2026-12-25: missing runs and an annotation

This replaces the last item under Consequences, and refines Decision 4.

- **Missing repeats count.** With repeated runs, a case should have as many candidate runs as baseline runs. If the candidate repeats cases less by design, the config declares it with `candidate_repeats`. Runs short of that are missing: on a critical case they block, and elsewhere they count as failures in the second comparison, like new errors. The number expected is declared rather than guessed from the candidate's own runs, because a guess hides crashed runs when critical cases are repeated more than others, and one extra run makes every other case look short.
- **New errors are judged by rate.** When the two runs repeat a case a different number of times, the errors to expect are the baseline's error rate on that case times the candidate's runs, rounded up. At least one run must be evaluated if the baseline evaluated any. With equal repeats this is the rule in Decision 4.
- **A warning is annotated in GitHub Actions.** The gate writes a `::warning::` workflow command with the reasons to standard error. GitHub shows it on the run's summary page and among the check's annotations; the pull request's conversation page still shows only a green check. Posting `evalid comment` output puts it there.

## Amendment, 2026-12-25: more reasons to warn

[DR-0056](DR-0056-gate-in-a-real-pipeline.md) adds warnings for added cases that don't pass, allowed removals and edits, and cached responses. Added cases and cached responses warn in both modes. Removed and edited cases that the config allows warn by default and block with `not_shown_safe`. So do cases that couldn't be checked for edits though the baseline allows it. A critical case that was removed, edited or couldn't be checked always blocks. This replaces the end of Decision 3: a case missing from the candidate is still refused by default, but one missing from the baseline is not.

## Amendment, 2026-12-31: `equivalent`, and `compare --gate`

`equivalent` passes wherever `non_inferior` does, here and in `holdout verdict --gate`. `compare --gate` now also needs a passing verdict with new errors counted as failures, which changes item 7 ([DR-0062](DR-0062-compare-follows-the-gate.md)).
