# Judge bias probe: position

**Ratings:** position-ratings
**Judge:** judge-x

## What was probed

Each of 80 pairs was judged twice, with the candidates in both orders. A verdict that changes with the order comes from position or from run-to-run noise, not from the content.

## Verdicts across the two orders

| Outcome | Pairs | Share |
|---|---:|---:|
| Consistent (same verdict in both orders; 1 of them a tie both times) | 42 | 52.5% |
| Followed the first slot (whichever candidate is shown first wins) | 25 | 31.2% |
| Followed the second slot | 3 | 3.8% |
| Leaned first (a tie in one order, the first slot won the other) | 4 | 5.0% |
| Leaned second (a tie in one order, the second slot won the other) | 6 | 7.5% |

- **Consistency:** 52.5% [41.7%, 63.1%] (95% Wilson interval). A judge that ties every pair is fully consistent, so read it with the tie count.
- **Slot preference:** of the 28 pairs whose verdict followed the slot, 89.3% [71.8%, 97.7%] favoured the first slot (95% exact Clopper-Pearson interval); exact sign test against 50%: p = 2.744e-05. The interval and the test always agree.
- A lean towards the first slot was detected among order-driven verdicts.
- Pairs that leaned one way are counted but left out of the slot test, which uses only pairs whose verdict followed the slot in both orders.

The categories are adapted from Zheng et al. (2023), who judge each pair in both orders and count a pair as consistent when the verdict is the same. In a real evaluation, judging both orders and treating an order-dependent verdict as a tie removes the slot effect from the result; dropping inconsistent pairs instead would keep only the easier pairs.

## Interpretation limits

- No bias cutoff is applied: how much bias is acceptable depends on what the judge decides. Compare the interval with your own tolerance.
- Each case was judged once, so the result includes the judge's run-to-run noise.
- Intervals assume independent items; probes are separate analyses and are not adjusted for each other.
