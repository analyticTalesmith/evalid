"""Generalizability (G) and decision (D) studies for crossed random designs (DR-0021).

Brennan (2001), Generalizability Theory: variance components by expected mean squares,
Satterthwaite intervals, and D-study error variances and coefficients.
"""

import random
from collections.abc import Mapping, Sequence
from math import inf, sqrt
from statistics import fmean

from evalid.domain.generalizability import (
    SOURCE_NAMES,
    SOURCES,
    DStudyRow,
    GResult,
    GSetup,
    ScoreSet,
    VarianceComponent,
)
from evalid.statistics.agreement import parse_number
from evalid.statistics.distributions import chi2_quantile
from evalid.statistics.paired import percentile

Cube = Sequence[Sequence[Sequence[float]]]  # cube[case][rater][run]
FEW = 30
DROPPED_SHARE = 0.10
DEFAULT_SIZES = (1, 2, 3, 5, 10)
FEW_LEVELS = 5
MIN_DF = 1.0
DESIGNS = {
    (True, False): "cases × raters",
    (False, True): "cases × runs",
    (True, True): "cases × raters × runs",
}


def mean_squares(cube: Cube) -> dict[str, tuple[float, int]]:
    """(mean square, df) for each source present; a facet of size 1 is absent."""
    n_p, n_r, n_o = len(cube), len(cube[0]), len(cube[0][0])
    grand = fmean(v for plane in cube for row in plane for v in row)
    p = [fmean(v for row in plane for v in row) for plane in cube]
    r = [fmean(cube[i][j][k] for i in range(n_p) for k in range(n_o)) for j in range(n_r)]
    o = [fmean(cube[i][j][k] for i in range(n_p) for j in range(n_r)) for k in range(n_o)]
    pr = [[fmean(cube[i][j]) for j in range(n_r)] for i in range(n_p)]
    po = [[fmean(cube[i][j][k] for j in range(n_r)) for k in range(n_o)] for i in range(n_p)]
    ro = [[fmean(cube[i][j][k] for i in range(n_p)) for k in range(n_o)] for j in range(n_r)]
    sums = {
        "p": n_r * n_o * sum((m - grand) ** 2 for m in p),
        "r": n_p * n_o * sum((m - grand) ** 2 for m in r),
        "o": n_p * n_r * sum((m - grand) ** 2 for m in o),
        "pr": n_o
        * sum((pr[i][j] - p[i] - r[j] + grand) ** 2 for i in range(n_p) for j in range(n_r)),
        "po": n_r
        * sum((po[i][k] - p[i] - o[k] + grand) ** 2 for i in range(n_p) for k in range(n_o)),
        "ro": n_p
        * sum((ro[j][k] - r[j] - o[k] + grand) ** 2 for j in range(n_r) for k in range(n_o)),
        "pro": sum(
            (cube[i][j][k] - pr[i][j] - po[i][k] - ro[j][k] + p[i] + r[j] + o[k] - grand) ** 2
            for i in range(n_p)
            for j in range(n_r)
            for k in range(n_o)
        ),
    }
    df = {
        "p": n_p - 1,
        "r": n_r - 1,
        "o": n_o - 1,
        "pr": (n_p - 1) * (n_r - 1),
        "po": (n_p - 1) * (n_o - 1),
        "ro": (n_r - 1) * (n_o - 1),
        "pro": (n_p - 1) * (n_r - 1) * (n_o - 1),
    }
    return {source: (sums[source] / df[source], df[source]) for source in df if df[source] > 0}


def _coefficients(n_p: int, n_r: int, n_o: int) -> dict[str, list[tuple[float, str]]]:
    """Each component as a linear combination of mean squares (expected mean squares)."""
    if n_o == 1 or n_r == 1:
        facet, size = ("r", n_r) if n_o == 1 else ("o", n_o)
        residual = "p" + facet
        return {
            "p": [(1 / size, "p"), (-1 / size, residual)],
            facet: [(1 / n_p, facet), (-1 / n_p, residual)],
            residual: [(1.0, residual)],
        }
    return {
        "p": [(c / (n_r * n_o), s) for c, s in ((1, "p"), (-1, "pr"), (-1, "po"), (1, "pro"))],
        "r": [(c / (n_p * n_o), s) for c, s in ((1, "r"), (-1, "pr"), (-1, "ro"), (1, "pro"))],
        "o": [(c / (n_p * n_r), s) for c, s in ((1, "o"), (-1, "po"), (-1, "ro"), (1, "pro"))],
        "pr": [(1 / n_o, "pr"), (-1 / n_o, "pro")],
        "po": [(1 / n_r, "po"), (-1 / n_r, "pro")],
        "ro": [(1 / n_p, "ro"), (-1 / n_p, "pro")],
        "pro": [(1.0, "pro")],
    }


def components_from_mean_squares(
    squares: Mapping[str, float], n_p: int, n_r: int, n_o: int
) -> dict[str, float]:
    """Solve the expected-mean-square equations for the variance components."""
    return {
        source: sum(c * squares[s] for c, s in terms)
        for source, terms in _coefficients(n_p, n_r, n_o).items()
    }


def raw_components(cube: Cube) -> dict[str, float]:
    squares = {source: ms for source, (ms, _) in mean_squares(cube).items()}
    return components_from_mean_squares(squares, len(cube), len(cube[0]), len(cube[0][0]))


def g_components(cube: Cube, confidence_level: float) -> dict[str, VarianceComponent]:
    """Components with Satterthwaite intervals.

    No interval when the estimate is not positive, when it rests on less than MIN_DF
    effective degrees of freedom, or when the interval would not contain the estimate
    (a known failure of Satterthwaite's method with negative coefficients).
    """
    squares = mean_squares(cube)
    alpha = 1 - confidence_level
    result: dict[str, VarianceComponent] = {}
    for source, terms in _coefficients(len(cube), len(cube[0]), len(cube[0][0])).items():
        estimate = sum(c * squares[s][0] for c, s in terms)
        if estimate <= 0:
            result[source] = VarianceComponent(source, estimate, None, None, None)
            continue
        df = estimate**2 / sum((c * squares[s][0]) ** 2 / squares[s][1] for c, s in terms)
        if df < MIN_DF:
            result[source] = VarianceComponent(source, estimate, None, None, df)
            continue
        lower = df * estimate / chi2_quantile(1 - alpha / 2, df)
        bottom = chi2_quantile(alpha / 2, df)
        upper = df * estimate / bottom if bottom > 0 else inf
        if not lower <= estimate <= upper:
            result[source] = VarianceComponent(source, estimate, None, None, df)
            continue
        result[source] = VarianceComponent(source, estimate, lower, upper, df)
    return result


def d_study(
    components: Mapping[str, float], raters: int, runs: int
) -> tuple[float, float, float, float]:
    """(relative error, absolute error, Eρ², Φ) averaging over raters and runs, all random.

    Negative components count as 0; a source absent from the design contributes nothing.
    """

    def c(source: str) -> float:
        return max(components.get(source, 0.0), 0.0)

    relative = c("pr") / raters + c("po") / runs + c("pro") / (raters * runs)
    absolute = relative + c("r") / raters + c("o") / runs + c("ro") / (raters * runs)
    universe = c("p")
    if universe == 0:
        return relative, absolute, 0.0, 0.0
    return relative, absolute, universe / (universe + relative), universe / (universe + absolute)


def _simulate(
    components: Mapping[str, float], n_p: int, n_r: int, n_o: int, rng: random.Random
) -> list[list[list[float]]]:
    def sd(source: str) -> float:
        return sqrt(max(components.get(source, 0.0), 0.0))

    def draws(source: str, count: int) -> list[float]:
        return [rng.gauss(0, sd(source)) for _ in range(count)]

    p, r, o = draws("p", n_p), draws("r", n_r), draws("o", n_o)
    pr = [draws("pr", n_r) for _ in range(n_p)]
    po = [draws("po", n_o) for _ in range(n_p)]
    ro = [draws("ro", n_o) for _ in range(n_r)]
    noise = sd("pro") if "pro" in components else 0.0
    if n_o == 1:
        noise = sd("pr")
        pr = [[0.0] * n_r for _ in range(n_p)]
    elif n_r == 1:
        noise = sd("po")
        po = [[0.0] * n_o for _ in range(n_p)]
    return [
        [
            [
                p[i] + r[j] + o[k] + pr[i][j] + po[i][k] + ro[j][k] + rng.gauss(0, noise)
                for k in range(n_o)
            ]
            for j in range(n_r)
        ]
        for i in range(n_p)
    ]


def _size_text(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def analyze_generalizability(
    data: ScoreSet, setup: GSetup, confidence_level: float = 0.95
) -> GResult:
    if not 0 < confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")
    dimensions = {score.dimension for score in data.scores}
    if setup.dimension is None and len(dimensions) > 1:
        names = ", ".join(sorted(repr(name) for name in dimensions))
        raise ValueError(
            f"{data.label} has several dimensions ({names}); choose one with --dimension."
        )
    if setup.dimension is not None and setup.dimension not in dimensions:
        raise ValueError(f"Dimension {setup.dimension!r} is not in {data.label}.")
    selected = [s for s in data.scores if setup.dimension in (None, s.dimension)]
    present = {s.rater for s in selected}
    for name in setup.excluded_raters:
        if name not in present:
            raise ValueError(f"--exclude-rater {name!r} has no scores in {data.label}.")
    kept = [s for s in selected if s.rater not in setup.excluded_raters]
    raters = tuple(sorted({s.rater for s in kept}))
    runs = tuple(sorted({s.run or "1" for s in kept}))
    has_run_column = any(s.run is not None for s in kept)
    if len(raters) < 2 and len(runs) < 2:
        raise ValueError(
            "Only one rater and one run: there is no facet to generalize over. Add scores "
            "from another rater, or repeat the run."
        )
    values: dict[str, dict[tuple[str, str], float]] = {}
    for score in kept:
        values.setdefault(score.case_id, {})[score.rater, score.run or "1"] = parse_number(
            score.value, f"{score.rater} on case {score.case_id}"
        )
    cells = [(rater, run) for rater in raters for run in runs]
    complete = sorted(case for case, row in values.items() if all(c in row for c in cells))
    if len(complete) < 3:
        raise ValueError(
            f"Only {len(complete)} cases were scored by every rater in every run; at least 3 "
            "are needed."
        )
    cube = [[[values[case][rater, run] for run in runs] for rater in raters] for case in complete]
    flat = [v for plane in cube for row in plane for v in row]
    if max(flat) == min(flat):
        raise ValueError("Every complete score is the same, so there is no variance to split.")
    n_p, n_r, n_o = len(cube), len(raters), len(runs)
    components = g_components(cube, confidence_level)
    raw = {source: component.estimate for source, component in components.items()}

    has_raters, has_runs = n_r > 1, n_o > 1
    if setup.d_raters and not has_raters:
        raise ValueError("--d-raters needs scores from more than one rater.")
    if setup.d_runs and not has_runs:
        raise ValueError("--d-runs needs scores from more than one run.")
    rater_sizes = sorted(set(setup.d_raters or DEFAULT_SIZES) | {n_r}) if has_raters else [1]
    run_sizes = sorted(set(setup.d_runs or DEFAULT_SIZES) | {n_o}) if has_runs else [1]
    grid = [(a, b) for a in rater_sizes for b in run_sizes]

    rng = random.Random(setup.seed)  # noqa: S311 - seeded statistical resampling, not security (DR-0042)
    simulated: dict[tuple[int, int], tuple[list[float], list[float]]] = {
        size: ([], []) for size in grid
    }
    for _ in range(setup.resamples):
        resample = raw_components(_simulate(raw, n_p, n_r, n_o, rng))
        for size in grid:
            _, _, g, phi = d_study(resample, size[0], size[1])
            simulated[size][0].append(g)
            simulated[size][1].append(phi)
    alpha = 1 - confidence_level
    rows: list[DStudyRow] = []
    for size in grid:
        relative, absolute, g, phi = d_study(raw, size[0], size[1])
        g_draws, phi_draws = sorted(simulated[size][0]), sorted(simulated[size][1])
        rows.append(
            DStudyRow(
                raters=size[0],
                runs=size[1],
                relative_error=relative,
                absolute_error=absolute,
                generalizability=g,
                generalizability_lower=percentile(g_draws, alpha / 2),
                generalizability_upper=percentile(g_draws, 1 - alpha / 2),
                dependability=phi,
                dependability_lower=percentile(phi_draws, alpha / 2),
                dependability_upper=percentile(phi_draws, 1 - alpha / 2),
                observed=size == ((n_r if has_raters else 1), (n_o if has_runs else 1)),
            )
        )
    notes: list[str] = []
    negative = [SOURCE_NAMES[s] for s in SOURCES if raw.get(s, 0.0) < 0]
    if negative:
        notes.append(
            "Some variance estimates are negative (" + "; ".join(negative) + "). They are "
            "shown as estimated and counted as 0 in shares and the D study; a negative "
            "estimate usually means the true component is near 0 and the sample is small."
        )
    highest = "pro" if has_raters and has_runs else ("pr" if has_raters else "po")
    notes.append(
        f"With one score per cell, the {SOURCE_NAMES[highest].lower()} component also holds "
        "residual error; the two cannot be separated."
    )
    few = [
        _size_text(count, noun)
        for count, noun in ((n_r, "rater"), (n_o, "run"))
        if 1 < count < FEW_LEVELS
    ]
    if few:
        notes.append(
            "Only " + " and ".join(few) + ": components for a facet's overall level rest on "
            "few degrees of freedom, so their intervals are very wide, and so is the "
            "uncertainty in Φ, which depends on them."
        )
    warnings: list[str] = []
    if n_p < FEW:
        warnings.append(f"Only {n_p} complete cases: fewer than {FEW}, so the intervals are wide.")
    dropped = len(values) - n_p
    if dropped / len(values) > DROPPED_SHARE:
        warnings.append(
            f"{dropped} of {len(values)} cases ({dropped / len(values):.1%}) were dropped "
            "because not every rater scored them in every run; the result describes the "
            "complete cases only."
        )
    return GResult(
        label=data.label,
        setup=setup,
        design=DESIGNS[has_raters, has_runs],
        confidence_level=confidence_level,
        raters=raters,
        runs=runs if has_run_column else (),
        complete_cases=n_p,
        dropped_cases=dropped,
        blank_scores=data.blank_scores,
        excluded_scores=len(selected) - len(kept),
        components=tuple(
            components[s] for s in ("p", "r", "o", "pr", "po", "ro", "pro") if s in components
        ),
        d_study=tuple(rows),
        notes=tuple(notes),
        warnings=tuple(warnings),
    )


class StatisticalGeneralizabilityAnalyzer:
    def analyze(self, data: ScoreSet, setup: GSetup, confidence_level: float = 0.95) -> GResult:
        return analyze_generalizability(data, setup, confidence_level)
