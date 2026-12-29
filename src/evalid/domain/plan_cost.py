"""Calls and cost of a planned study (US-78, DR-0061)."""

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite


@dataclass(frozen=True, slots=True)
class CallPlan:
    """How many calls each case takes, what they cost, and the most that may be spent.

    Prices and the budget share one currency, which Evalid never needs to know. Raises
    ValueError when an option is out of range or the total would leave out a price.
    """

    repeats: int = 1
    versions: int = 1
    judge_calls: int = 0
    price_per_call: float | None = None
    judge_price_per_call: float | None = None
    budget: float | None = None
    max_calls: int | None = None

    def __post_init__(self) -> None:
        for name, count, least in (
            ("--repeats", self.repeats, 1),
            ("--judge-calls", self.judge_calls, 0),
            ("--max-calls", self.max_calls, 1),
        ):
            if count is not None and count < least:
                raise ValueError(f"{name} must be at least {least}.")
        for name, amount in (
            ("--price-per-call", self.price_per_call),
            ("--judge-price-per-call", self.judge_price_per_call),
            ("--budget", self.budget),
        ):
            if amount is not None and not (isfinite(amount) and amount >= 0):
                raise ValueError(f"{name} must be a number that is at least 0.")
        if self.judge_price_per_call is not None and not self.judge_calls:
            raise ValueError("--judge-price-per-call needs --judge-calls.")
        if self.judge_price_per_call is not None and self.price_per_call is None:
            raise ValueError("Give --price-per-call too (0 for a local model).")
        judged = self.price_per_call is not None and self.judge_calls > 0
        if judged and self.judge_price_per_call is None:
            raise ValueError(
                "Give --judge-price-per-call too (0 for a local judge); without it the total "
                "would leave out the judge."
            )
        if self.budget is not None:
            if self.price_per_call is None:
                raise ValueError(
                    "--budget needs --price-per-call. To limit calls, use --max-calls."
                )
            if not self.cost_per_case:
                raise ValueError("These calls cost nothing; use --max-calls instead of --budget.")

    @property
    def outputs_per_case(self) -> int:
        """Model calls for one case."""
        return self.repeats * self.versions

    @property
    def calls_per_case(self) -> int:
        """Model and judge calls for one case."""
        return self.outputs_per_case * (1 + self.judge_calls)

    @property
    def cost_per_case(self) -> Fraction | None:
        """Exact cost of one case, or None without a price."""
        if self.price_per_call is None:
            return None
        judge = _exact(self.judge_price_per_call or 0.0) * self.judge_calls
        return (_exact(self.price_per_call) + judge) * self.outputs_per_case

    @property
    def affordable_cases(self) -> int | None:
        """The most cases the budget and call limit both cover, or None without a limit."""
        limits: list[int] = []
        if self.max_calls is not None:
            limits.append(self.max_calls // self.calls_per_case)
        if self.budget is not None and self.cost_per_case:
            limits.append(_exact(self.budget) // self.cost_per_case)
        return min(limits, default=None)


@dataclass(frozen=True, slots=True)
class PlanCost:
    """A plan's calls and cost, and what the affordable part of it can do.

    `affordable_value` is what `affordable_measure` names, for `affordable_cases` cases. It is
    None when the limit covers the whole plan, or when that many cases can't decide anything.
    """

    model_calls: int
    judge_calls: int
    total_calls: int
    total_cost: float | None
    affordable_cases: int | None
    covers_plan: bool | None
    affordable_measure: str
    affordable_value: float | None


def _exact(amount: float) -> Fraction:
    """The decimal number as typed, so 0.1 is one tenth and not its nearest binary float."""
    return Fraction(str(amount))
