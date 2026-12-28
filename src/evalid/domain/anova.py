"""A continuous outcome compared across three or more independent groups (US-36, DR-0030)."""

from dataclasses import dataclass

from evalid.domain.means import GroupSummary


@dataclass(frozen=True, slots=True)
class AnovaSetup:
    """groups: the three or more groups to compare, in report order."""

    groups: tuple[str, ...]
    confidence_level: float = 0.95


@dataclass(frozen=True, slots=True)
class AnovaResult:
    label: str
    metric: str
    setup: AnovaSetup
    groups: tuple[GroupSummary, ...]
    units: int
    # Welch's ANOVA: F on (df_between, df_within) df.
    statistic: float
    df_between: float
    df_within: float
    p_value: float
    # The equal-variance decomposition, shown for reference.
    ss_between: float
    ss_within: float
    classic_f: float
    classic_df_within: int
    # Eta squared from Welch's F and df; its interval is two-sided at eta_level = 1 - 2 alpha,
    # so its lower bound is above 0 exactly when the test is significant at alpha.
    eta_squared: float
    eta_level: float
    eta_lower: float
    eta_upper: float
    left_out: tuple[tuple[str, int], ...]
    notes: tuple[str, ...]
    warnings: tuple[str, ...]
