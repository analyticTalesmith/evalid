# Cycle plans

Cycles group implementation cards by outcome. Delivery order follows the ladder first ([DR-0004](../decisions/DR-0004-ladder-first-sequencing.md); mapping in the [roadmap](../roadmap.md#delivery-order-ladder-first-dr-0004)), so ladder cards are pulled forward from cycles 1 and 2. Each card maps to one user story; the story in `docs/discovery/stories.md` holds the observable Given/When/Then acceptance criteria.

| Cycle | Plan | Cards | State |
|---|---|---|---|
| 0 | [Local evidence workbench](cycle-00-local-evidence-workbench.md) | 5 story cards | Complete locally; full suite 28 tests passing (2026-12-13) and deterministic fixture run verified |
| 1 | [Inferential foundations](cycle-01-inferential-foundations.md) | 23 story cards | 11 complete locally, US-38 partly; 11 added 2026-12-19 from the evaluation-facets map, planned |
| 2 | [Measurement and evaluator quality](cycle-02-evaluator-quality.md) | 15 story cards | 8 complete locally (US-24 for one design), US-05 planned; 6 added 2026-12-19, planned |
| 3 | [Diagnostic task suite](cycle-03-diagnostic-task-suite.md) | 9 story cards | Planned; solver choice for the meal-planner optimality gap (US-58) open |
| 4 | [Cross-modal pipelines](cycle-04-cross-modal-pipelines.md) | 6 story cards | Planned |
| 5 | [Reusable observability](cycle-05-reusable-observability.md) | 2 story cards | US-22 complete locally (hosted run waits for a public repository); US-21 planned |
| 6 | [Benchmark construction](cycle-06-benchmark-construction.md) | 9 story cards | Planned, added 2026-12-19; US-63 deferred |

Mark a card complete only when its story scenarios have reproducible evidence. Keep implemented, unverified, and deferred behavior distinct.
