# Rung 5g evidence: measurement invariance (US-14, 2026-12-14)

**Claim:** for 0/1 items and two groups, the platform tests whether the items measure the same way in both groups. It fits three nested two-group 2PL models by marginal maximum likelihood:
- configural: every item free in each group;
- metric: equal discriminations;
- scalar: equal discriminations and difficulties.

It then tests each item in two stages, with one purification step and Holm adjustment, and reports:
- each differing item's gap in the chance of scoring 1, both signed and absolute;
- the focal group's mean and SD, estimated from the anchor items only.

It says that the group comparison is supported by these tests only when:
- every fit converged;
- neither level test rejects;
- no item is flagged.

It never claims invariance is proven.

**State:** verified locally on Windows. Synthetic data only; Linux not exercised.

## Reference checks

No published, printed worked example of multi-group IRT invariance tests was found to transcribe. DR-0026 says so and relies on the checks below. They check the computation, not the method choices; a fixture precomputed with R `mirt` is ticketed for that.

- **SciPy oracle:** an independent NumPy and SciPy implementation of the same likelihood, maximised by `scipy.optimize.minimize`. It covers:
  - the configural, metric and scalar models, with and without missing responses (log-likelihoods to 1e-6);
  - the purified models behind the item tests and the group mean (parameters to 1e-4, χ² to 1e-5).
- **Exact identity:** the configural log-likelihood equals the sum of the two single-group 2PL fits, which DR-0025 checks against the printed LSAT results.
- **Simulation:**
  - with no DIF, item tests reject at about the nominal rate, and their mean χ² is about 2 (2 df);
  - planted uniform DIF is found with the right sign;
  - planted non-uniform DIF is found where Mantel-Haenszel is blind;
  - a planted difference in means is recovered within its interval;
  - with every item flagged, the mean is withheld and stage-1 tests are reported.

[checks.txt](checks.txt): 1,135 tests pass, 21 of them for this slice. ruff and pyright strict are clean.

## Run

On [`examples/invariance/`](../../examples/invariance/README.md): 400 `en` and 400 `es` synthetic answers on 8 checks, with two checks planted to differ ([run.txt](run.txt), [invariance-report.md](invariance-report.md)).
- **Both level tests reject:** metric χ² 38.1 on 7 df, p 3e-6; scalar χ² 33.3 on 7 df, p 2e-5.
- **Both planted checks are found, and no other:**
  - `cites-policy`, uniform: gap −0.166, Holm p 3e-7;
  - `plain-language`, non-uniform: a 1.74 against 0.27, gap +0.060 but absolute gap 0.217, Holm p 6e-7.
- **On the 6 anchors, `es` averages −0.36 reference SDs** (SE 0.09; true −0.3).
- **Mantel-Haenszel on the same files** flags `cites-policy` (ETS C) but rates `plain-language` A (p 0.12).

## Review

The reviewer confirmed:
- the analytic gradient against finite differences, in every layout and with missing responses (to 1.2e-8);
- orientation from mirrored starts in every layout;
- the degrees of freedom and Holm use;
- the effect-size definition;
- the example numbers.

It found:
- **Degenerate results with too few anchors.** When stage 1 flagged every item, every stage-2 χ² came out 0 with Holm p 1, and the report said no item differs. It also gave an unidentified mean (−1.43, true 0). With two anchors, both anchors got the same χ², and the SD came out 0.00. Fixed:
  - stage 2 needs 3 anchors, otherwise stage-1 tests are reported with a warning;
  - the mean and SD need 2 anchors and a converged anchor model.
- **Comparability ignored the item tests.** The level tests are omnibus tests on J − 1 df, so the summary could call scores comparable while listing a flagged item. Fixed: any flagged item now means not comparable, which is the conservative reading. The report says the overall tests hold but single items do not.
- **A one-sided null test.** It would have passed with every χ² at 0. It now bounds the rejection rate from below and checks that the mean χ² is near 2.
- **Missing responses had no oracle check.** The oracle now handles them.
- **Smaller fixes:**
  - DR wording on the minimum group size;
  - blank scores reported;
  - a clear refusal for an item with no scores in a group;
  - orientation decided by the reference slopes only;
  - `p_holm` typed as never None.
- **Ticketed:** a `mirt` fixture; speed (20 items × 2 × 500 subjects takes about 100 s with no progress output).

## Limits

- Two groups.
- Binary items.
- One purification step.
- The 2-df item test does not separate a from b.
- Unidimensionality and local independence are assumed in both groups.
- No printed worked example.
