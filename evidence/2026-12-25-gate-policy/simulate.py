"""How often each gate policy blocks (DR-0055). Paired pass/fail cases, 95%, margin 5 points.

`worse` is the share of cases that newly fail and `better` the share that newly pass. The rest
behave the same in both runs, 80% passing. Run: uv run python <this file>
"""

import random
from collections import Counter

from evalid.statistics.decision import margin_verdict, newcombe_paired_difference

REPLICATES = 3000
SCENARIOS = (
    ("no real change", 0.05, 0.05),
    ("5-point decline", 0.10, 0.05),
    ("10-point decline", 0.15, 0.05),
    ("20-point decline", 0.25, 0.05),
)


def case(draw: random.Random, worse: float, better: float) -> tuple[bool, bool]:
    u = draw.random()
    if u < worse:
        return True, False
    if u < worse + better:
        return False, True
    same = draw.random() < 0.8
    return same, same


def main() -> None:
    draw = random.Random(3)  # noqa: S311 - a simulation, not a secret
    print("true change       cases  strict  default  any extra failure")
    for label, worse, better in SCENARIOS:
        for n in (60, 200, 500):
            verdicts: Counter[str] = Counter()
            more_failures = 0
            for _ in range(REPLICATES):
                old, new = zip(*(case(draw, worse, better) for _ in range(n)), strict=True)
                interval = newcombe_paired_difference(old, new, 0.95)
                verdicts[margin_verdict(interval, 0.05).verdict] += 1
                more_failures += sum(new) < sum(old)
            regressed = verdicts["regressed"]
            strict = (regressed + verdicts["inconclusive"]) / REPLICATES
            default, extra = regressed / REPLICATES, more_failures / REPLICATES
            print(f"{label:17s} {n:5d}  {strict:6.0%}  {default:7.0%}  {extra:17.0%}")


if __name__ == "__main__":
    main()
