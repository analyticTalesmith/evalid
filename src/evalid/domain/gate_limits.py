"""Limits on how much slower, costlier or lower-scoring a candidate may be (US-75, DR-0057)."""

from dataclasses import dataclass
from typing import Literal

from evalid.domain.interpretation import confidence_text

LimitName = Literal["latency_increase", "cost_increase", "score_decrease"]
LIMIT_NAMES: tuple[LimitName, ...] = ("latency_increase", "cost_increase", "score_decrease")
LimitStatus = Literal["within", "exceeded", "inconclusive"]

METRICS: dict[LimitName, str] = {
    "latency_increase": "latency",
    "cost_increase": "cost",
    "score_decrease": "score",
}


@dataclass(frozen=True, slots=True)
class GateLimit:
    name: LimitName
    value: float
    """A share of the baseline's latency or cost (0.2 = 20%), or a fall in score units."""


@dataclass(frozen=True, slots=True)
class LimitCheck:
    """A limit against the paired change from baseline to candidate."""

    limit: GateLimit
    status: LimitStatus
    cases: int
    unmeasured_cases: int
    """Shared cases the baseline evaluated, where one of the runs has no usable value."""
    change: float
    """A share for latency (typical case) and cost (mean), or a difference in mean score."""
    lower: float | None
    upper: float | None
    """None when the cases support no bounded interval."""
    confidence_level: float
    baseline_mean: float
    candidate_mean: float

    @property
    def metric(self) -> str:
        return METRICS[self.limit.name]

    def text(self, value: float) -> str:
        """A change in this metric, for reports."""
        if self.limit.name == "score_decrease":
            return f"{value:+.3g}"
        return f"{value * 100:+,.1f}%"

    @property
    def limit_text(self) -> str:
        decrease = self.limit.name == "score_decrease"
        return self.text(-self.limit.value if decrease else self.limit.value)

    @property
    def interval_text(self) -> str:
        if self.lower is None or self.upper is None:
            return "no bounded interval"
        level = confidence_text(self.confidence_level)
        return f"{level} interval {self.text(self.lower)} to {self.text(self.upper)}"


def exceeded_reasons(checks: tuple[LimitCheck, ...]) -> list[str]:
    return [
        f"The candidate's {check.metric} exceeds its limit: {_evidence(check)}."
        for check in checks
        if check.status == "exceeded"
    ]


def unsettled_reasons(checks: tuple[LimitCheck, ...]) -> list[str]:
    """Limits the runs neither break nor show to be kept."""
    reasons: list[str] = []
    for check in checks:
        if check.status == "inconclusive":
            reasons.append(
                f"The runs can't show that {check.metric} is within its limit: {_evidence(check)}."
            )
        elif check.status == "within" and check.unmeasured_cases:
            total = check.cases + check.unmeasured_cases
            reasons.append(
                f"The candidate's {check.metric} was measured on {check.cases} of {total} cases, "
                "so its limit isn't checked on the rest."
            )
    return reasons


def _evidence(check: LimitCheck) -> str:
    return f"{check.text(check.change)} ({check.interval_text}), limit {check.limit_text}"
