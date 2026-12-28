# DR-0004: Ladder-first sequencing; private remote with CI off

- **Status:** accepted
- **Date:** 2026-12-13
- **Applies to:** roadmap order, cycle plans, repository hosting

## Decision

1. Deliver the original plan's ladder first: rungs 1–3 (statistics core and reusable workflow, constraints and thresholds with error-cost profiles, binary judge calibration). Then rungs 4–5, then the remaining DR-0003 cross-modal and task-suite cards. DR-0003's scope stands; only the order changes.
2. The repository gets a private GitHub remote. GitHub Actions and Dependabot stay disabled until the maintainer decides to make the repository public. Workflow files are written and tested locally; a local runner performs the gating meanwhile.

Decided by the maintainer on 2026-12-13.

## Reason

Other projects of the maintainer's wait on this one: one needs rung 1, and another needs rung 3's judge calibration. Under the cycle order that followed DR-0003, rung 3 sat behind twelve inferential cards in cycle 1. Ladder-first unblocks the consumers and keeps the "evaluating the evaluation" contribution at the front. Keeping CI off avoids spending free Actions minutes on a private repo before the public contract is settled, and keeps all execution local (no new spend).

## Alternatives

| Option | Benefit | Cost |
|---|---|---|
| Keep the cycle order (cycle 1 inferential cards first) | Broader statistics before evaluator quality | Rung 3 and its consumers wait behind twelve cards |
| **Ladder first, then cross-modal cards** | Unblocks both projects; matches the original plan | Some cycle-1 methods (ANOVA, independent tests, power planning) arrive later |
| Enable Actions on the private remote now | CI runs on every push | Uses Actions minutes on a private repo; hosted execution before the contract is reviewed |

## Consequences

- `docs/roadmap.md` and `docs/cycles/README.md` show the ladder order and map each rung to its cards.
- Cards keep their stories and acceptance criteria; only the order changes. Cards not on the ladder stay in their cycles.
- The reusable workflow (rung 1, card 2 in `docs/milestones/rung-1.md`) is built and tested locally; its "runs on GitHub" scenarios stay unverified until Actions are enabled.
- Every statistic is still tested against a published worked example or a reference implementation before its rung is called done.

## Revisit when

- The maintainer decides to make the repository public (enable Actions and Dependabot, then verify the workflow on GitHub).
- A consumer needs a cycle-1 method sooner than its rung (for example, power planning for the calibration label budget).
