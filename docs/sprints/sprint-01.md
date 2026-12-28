# Sprint 1 — Local evidence loop

**Goal:** A builder can run a deterministic suite on their machine, compare two Promptfoo exports using case-aligned statistics, and read a local report that explains uncertainty and limits without sending data or incurring provider usage.

**State:** Local run and compare commands have been exercised with the bundled deterministic suite and synthetic exports. Run completed with 2/2 cases passed; comparison generated an aggregate report. The generated export and report remain under ignored local paths.

## Selected stories

- [US-01 — Compare system versions locally](../discovery/stories.md#us-01--compare-system-versions-locally-p0)
- [US-02 — Understand what the evidence supports](../discovery/stories.md#us-02--understand-what-the-evidence-supports-p0)
- [US-03 — Run the starter evaluation without paid services](../discovery/stories.md#us-03--run-the-starter-evaluation-without-paid-services-p0)
- [US-04 — Add methods without rewiring](../discovery/stories.md#us-04--add-statistical-methods-without-rewiring-the-application-p1) as the architecture foundation

## Sprint slices

1. **Local result contract:** read the pinned Promptfoo JSON v3 envelope; require stable `metadata.case_id`; reject unsupported, duplicate, or misaligned comparisons and report errors separately.
2. **Statistics core:** Wilson pass-rate intervals, exact two-sided McNemar for paired binary outcomes, and seeded paired-bootstrap intervals for paired pass-rate and numeric-score differences.
3. **Local compare command:** compose the local reader, analysis service, and Markdown report writer through typed ports.
4. **Local run command:** run the repository's deterministic fake-provider Promptfoo suite and write an ignored local export; disable sharing, telemetry, and update checks.
5. **Usable example:** provide synthetic baseline/candidate exports and a concise README path that a fresh local install can follow.

## Done when

- The local run and compare flow needs no API key, hosted service, account, upgrade, or usage charge.
- Comparisons align by stable case ID and reject invalid pairs rather than silently pairing by row order.
- Reports separate pass/fail from execution error and show n, interval, effect, discordant counts, confidence level, and limitations.
- The domain/statistics modules import no Promptfoo, filesystem, CLI, or report adapter; adapters are selected at the composition root.
- `README.md`, architecture journal, component diagram, threat model, and quickstart describe the implemented local slice and mark hosted work deferred.

## Outside the sprint

Reusable hosted workflow execution, PR comments, Pages/publishing, hosted providers, calibration/labeling UI, IRT, fairness/validity claims, and meal planner.
