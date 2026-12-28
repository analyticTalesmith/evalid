# Validity evidence record

**Instrument:** Support-answer helpfulness judge: 7-item rubric, judge prompt v3
**Interpretation:** A higher summed rubric score means an answer more likely to resolve the customer's problem
**Use:** Block a prompt change when mean helpfulness on the regression suite drops by more than 0.3
**Population:** English support questions from the billing and account queues
**Record updated:** 2026-12-14; reviewed 2026-12-14.

## Coverage

| Source | State | Collected | Planned | Missing | Not applicable |
|---|---|---:|---:|---:|---:|
| Content | evidence collected | 1 | 0 | 1 | 0 |
| Response processes | evidence collected | 1 | 1 | 0 | 0 |
| Internal structure | evidence collected | 2 | 0 | 0 | 0 |
| Relations to other variables | evidence collected | 1 | 0 | 1 | 0 |
| Consequences | planned | 0 | 1 | 0 | 0 |

**evidence collected:** at least one entry collected; the platform does not judge whether it supports or counts against the interpretation; **planned:** evidence planned, none collected; **known gap:** named as missing, nothing planned; **not applicable:** does not apply, with a reason; **unexamined:** no entry at all.

## Warnings

- Evidence 4 (response-processes) was due 2026-11-30 and is still planned.

## Evidence

### Content

- **collected** (evidence 1): Two support leads mapped each rubric item to the escalation guide; length and safety do not belong in the sum. Collected 2026-12-01. Artifact: [reviews/rubric-review.md](../../examples/validity/reviews/rubric-review.md).
- **missing** (evidence 2): No rubric item covers whether the answer follows the refund policy.

### Response processes

- **collected** (evidence 3): Position, verbosity, self-preference and central-tendency probes on the judge. Collected 2026-12-10. Artifact: [../bias/README.md](../../examples/bias/README.md).
- **planned** (evidence 4): Repeat the position probe after the judge prompt changed to v3. Planned, due 2026-11-30.

### Internal structure

- **collected** (evidence 5): Item analysis: alpha 0.767 \[0.679, 0.837\]; length does not track the other items. Collected 2026-12-14. Artifact: [../item-analysis/README.md](../../examples/item-analysis/README.md).
- **collected** (evidence 6): G study: run-to-run noise is the largest error; two judges by three runs gives E rho squared 0.764. Collected 2026-12-14. Artifact: [../generalizability/README.md](../../examples/generalizability/README.md).

### Relations to other variables

- **collected** (evidence 7): Judge calibrated against an adjudicated human reference on held-out cases. Collected 2026-12-12. Artifact: [../judge/README.md](../../examples/judge/README.md).
- **missing** (evidence 8): No comparison yet with customers' own satisfaction ratings.

### Consequences

- **planned** (evidence 9): Review every blocked prompt change for a month: was the block right, and did teams work around the gate? Planned, due 2027-02-01.

## What this record does and does not say

It shows which kinds of evidence have been collected for the stated interpretation, use and population, and which are planned, missing or unexamined. Collected evidence can support the interpretation or count against it. It does not say the instrument is valid: validity is a judgement about an interpretation for a use, built from all of this evidence together, and it can change when the use or population changes. The record holds what its authors wrote; the platform checks its structure, dates and artifact paths, not whether the evidence is sound.
