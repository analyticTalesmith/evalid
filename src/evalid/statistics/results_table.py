"""Turn a results table into a complete case-by-condition matrix (DR-0034)."""

from collections import defaultdict
from itertools import product

from evalid.domain.results_table import CellMatrix, ResultsTable, condition_name

__all__ = ["cell_matrix", "condition_name"]


def cell_matrix(table: ResultsTable, factors: tuple[str, ...]) -> CellMatrix:
    """Average each case's runs per condition; keep the cases seen under every condition."""
    missing_factors = [name for name in factors if name not in table.factors]
    if missing_factors:
        raise ValueError(
            f"Factor {missing_factors[0]!r} is not in {table.label}; its factors are "
            f"{', '.join(table.factors)}."
        )
    positions = [table.factors.index(name) for name in factors]
    levels: list[list[str]] = [[] for _ in factors]
    cells: dict[str, dict[tuple[str, ...], list[float]]] = defaultdict(lambda: defaultdict(list))
    runs: dict[tuple[str, tuple[str, ...]], list[str | None]] = defaultdict(list)
    for observation in table.observations:
        condition = tuple(observation.levels[i] for i in positions)
        for factor_levels, level in zip(levels, condition, strict=True):
            if level not in factor_levels:
                factor_levels.append(level)
        cells[observation.case_id][condition].append(observation.value)
        runs[(observation.case_id, condition)].append(observation.run)
    for (case_id, condition), labels in runs.items():
        if len(labels) > 1 and (None in labels or len(set(labels)) != len(labels)):
            raise ValueError(
                f"Case {case_id!r} has {len(labels)} rows under {condition_name(condition)} "
                "that a run label does not tell apart. Give each replicate a distinct `run`, or "
                "declare the column that differs between them as a factor (DR-0034)."
            )
    for name, factor_levels in zip(factors, levels, strict=True):
        if len(factor_levels) < 2:
            raise ValueError(
                f"Factor {name!r} has one level ({factor_levels[0] if factor_levels else 'none'}); "
                "there is nothing to compare."
            )
    conditions = tuple(product(*levels))
    complete = [
        case for case, by_condition in cells.items() if set(by_condition) >= set(conditions)
    ]
    if len(complete) < 2:
        raise ValueError(
            f"Only {len(complete)} complete cases (seen under every condition); at least 2 are "
            "needed. Check that every condition ran on the same case IDs."
        )
    counts = [len(runs[(case, c)]) for case in complete for c in conditions]
    missing = {
        condition_name(condition): sum(condition not in cells[case] for case in cells)
        for condition in conditions
    }
    left_out = dict(table.left_out)
    incomplete = len(cells) - len(complete)
    if incomplete:
        left_out["cases missing a condition"] = incomplete
    return CellMatrix(
        factors=factors,
        levels=tuple(tuple(factor_levels) for factor_levels in levels),
        conditions=conditions,
        cases=tuple(complete),
        values=tuple(
            tuple(sum(cells[case][c]) / len(cells[case][c]) for c in conditions)
            for case in complete
        ),
        has_runs=max(counts) > 1,
        run_range=(min(counts), max(counts)),
        missing_by_condition=tuple((name, count) for name, count in missing.items() if count),
        left_out=tuple(left_out.items()),
    )
