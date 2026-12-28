"""Locate where a comparison changed: cases that moved, and tags ordered worst first."""

from statistics import fmean

from evalid.domain.analysis import CaseChange, Drilldown, TagChange

UNTAGGED = "(untagged)"


def locate_changes(
    rates: tuple[tuple[str, tuple[str, ...], float, float], ...],
) -> Drilldown:
    """Build a drill-down from (case_id, tags, baseline rate, candidate rate) per case."""
    changes = tuple(CaseChange(case_id, tags, old, new) for case_id, tags, old, new in rates)
    regressed = tuple(
        sorted(
            (change for change in changes if change.candidate_rate < change.baseline_rate),
            key=lambda change: (change.candidate_rate - change.baseline_rate, change.case_id),
        )
    )
    improved = tuple(
        sorted(
            (change for change in changes if change.candidate_rate > change.baseline_rate),
            key=lambda change: (change.baseline_rate - change.candidate_rate, change.case_id),
        )
    )
    groups: dict[str, list[CaseChange]] = {}
    for change in changes:
        for tag in change.tags or (UNTAGGED,):
            groups.setdefault(tag, []).append(change)
    by_tag = tuple(
        sorted(
            (
                TagChange(
                    tag=tag,
                    cases=len(members),
                    regressions=sum(m.candidate_rate < m.baseline_rate for m in members),
                    improvements=sum(m.candidate_rate > m.baseline_rate for m in members),
                    baseline_rate=fmean(m.baseline_rate for m in members),
                    candidate_rate=fmean(m.candidate_rate for m in members),
                )
                for tag, members in groups.items()
            ),
            key=lambda group: (
                group.candidate_rate - group.baseline_rate,
                -group.regressions,
                group.tag,
            ),
        )
    )
    return Drilldown(regressed=regressed, improved=improved, by_tag=by_tag)
