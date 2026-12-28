"""DR-0021 generalizability study: Brennan's printed D study, ICC identities, statsmodels."""

import random
from collections.abc import Sequence
from math import sqrt

import pytest

from evalid.domain.generalizability import GSetup, Score, ScoreSet
from evalid.statistics.distributions import chi2_quantile
from evalid.statistics.generalizability import (
    analyze_generalizability,
    components_from_mean_squares,
    d_study,
    g_components,
    mean_squares,
)
from evalid.statistics.reliability import icc_table
from oracles import chi2_quantile as scipy_chi2_quantile
from oracles import three_way_mean_squares
from test_reliability import PINGOUIN, SHROUT_FLEISS, WINE

# Brennan (2004), SAGE Encyclopedia of Social Science Research Methods, "Generalizability
# Theory": G-study components for p x t x r. Here tasks map to runs (o), raters to raters.
BRENNAN = {"p": 0.25, "o": 0.06, "r": 0.02, "po": 0.15, "pr": 0.04, "ro": 0.00, "pro": 0.12}


def _v(value: float | None) -> float:
    assert value is not None
    return value


def test_reproduces_brennans_printed_d_study() -> None:
    # n't = 3 prompts (runs here) and n'r = 2 raters.
    relative, absolute, generalizability, dependability = d_study(BRENNAN, raters=2, runs=3)
    assert absolute == pytest.approx(0.12, abs=1e-12)  # printed 0.12
    assert round(sqrt(absolute), 2) == 0.35  # printed σ(Δ) = 0.35
    assert relative == pytest.approx(0.09, abs=1e-12)  # printed 0.09
    assert round(sqrt(relative), 2) == 0.30  # printed σ(δ) = 0.30
    assert round(generalizability, 2) == 0.74  # printed Eρ² = 0.74
    assert round(dependability, 2) == 0.68  # printed Φ = 0.68


def _cube(matrix: Sequence[Sequence[float]]) -> list[list[list[float]]]:
    """A cases x raters matrix as a cube with one run."""
    return [[[value] for value in row] for row in matrix]


@pytest.mark.parametrize("matrix", [WINE, SHROUT_FLEISS])
def test_one_facet_coefficients_are_the_icc_forms(matrix: list[list[float]]) -> None:
    components = {s: c.estimate for s, c in g_components(_cube(matrix), 0.95).items()}
    table = icc_table(matrix, 0.95)
    k = len(matrix[0])
    _, _, g_k, phi_k = d_study(components, raters=k, runs=1)
    _, _, g_1, phi_1 = d_study(components, raters=1, runs=1)
    assert g_k == pytest.approx(_v(table["ICC(C,k)"].estimate), abs=1e-12)
    assert phi_k == pytest.approx(_v(table["ICC(A,k)"].estimate), abs=1e-12)
    assert g_1 == pytest.approx(_v(table["ICC(C,1)"].estimate), abs=1e-12)
    assert phi_1 == pytest.approx(_v(table["ICC(A,1)"].estimate), abs=1e-12)


def test_wine_coefficients_match_pingouins_printed_icc() -> None:
    components = {s: c.estimate for s, c in g_components(_cube(WINE), 0.95).items()}
    _, _, g_k, phi_k = d_study(components, raters=4, runs=1)
    assert round(g_k, 3) == PINGOUIN["ICC(C,k)"][0]
    assert round(phi_k, 3) == PINGOUIN["ICC(A,k)"][0]


@pytest.mark.parametrize("shape", [(5, 3, 2), (8, 2, 4), (30, 3, 3)])
def test_mean_squares_match_statsmodels(shape: tuple[int, int, int]) -> None:
    rng = random.Random(sum(shape))
    n_p, n_r, n_o = shape
    cube = [[[rng.gauss(0, 1) for _ in range(n_o)] for _ in range(n_r)] for _ in range(n_p)]
    ours = {source: ms for source, (ms, _) in mean_squares(cube).items()}
    assert ours == pytest.approx(three_way_mean_squares(cube), rel=1e-9)


@pytest.mark.parametrize("probability", [0.001, 0.025, 0.5, 0.975, 0.999])
@pytest.mark.parametrize("df", [0.7, 1, 3.4, 12, 150])
def test_chi2_quantile_matches_scipy(probability: float, df: float) -> None:
    assert chi2_quantile(probability, df) == pytest.approx(
        scipy_chi2_quantile(probability, df), rel=1e-8
    )


def test_residual_interval_is_the_exact_chi2_interval() -> None:
    rng = random.Random(3)
    cube = [[[rng.gauss(0, 1) for _ in range(3)] for _ in range(4)] for _ in range(10)]
    ms, df = mean_squares(cube)["pro"]
    residual = g_components(cube, 0.95)["pro"]
    assert residual.estimate == pytest.approx(ms)
    assert residual.df == pytest.approx(df)
    assert _v(residual.lower) == pytest.approx(df * ms / scipy_chi2_quantile(0.975, df), rel=1e-8)
    assert _v(residual.upper) == pytest.approx(df * ms / scipy_chi2_quantile(0.025, df), rel=1e-8)


TRUE = {"p": 0.5, "r": 0.1, "o": 0.05, "pr": 0.1, "po": 0.08, "ro": 0.02, "pro": 0.2}


def _simulate(rng: random.Random, n_p: int, n_r: int, n_o: int) -> list[list[list[float]]]:
    effect = {
        "p": [rng.gauss(0, sqrt(TRUE["p"])) for _ in range(n_p)],
        "r": [rng.gauss(0, sqrt(TRUE["r"])) for _ in range(n_r)],
        "o": [rng.gauss(0, sqrt(TRUE["o"])) for _ in range(n_o)],
    }
    pr = [[rng.gauss(0, sqrt(TRUE["pr"])) for _ in range(n_r)] for _ in range(n_p)]
    po = [[rng.gauss(0, sqrt(TRUE["po"])) for _ in range(n_o)] for _ in range(n_p)]
    ro = [[rng.gauss(0, sqrt(TRUE["ro"])) for _ in range(n_o)] for _ in range(n_r)]
    return [
        [
            [
                3
                + effect["p"][i]
                + effect["r"][j]
                + effect["o"][k]
                + pr[i][j]
                + po[i][k]
                + ro[j][k]
                + rng.gauss(0, sqrt(TRUE["pro"]))
                for k in range(n_o)
            ]
            for j in range(n_r)
        ]
        for i in range(n_p)
    ]


def test_components_are_unbiased_in_simulation() -> None:
    rng = random.Random(11)
    totals = dict.fromkeys(TRUE, 0.0)
    replicates = 400
    for _ in range(replicates):
        for source, component in g_components(_simulate(rng, 20, 4, 4), 0.95).items():
            totals[source] += component.estimate
    for source, value in TRUE.items():
        assert totals[source] / replicates == pytest.approx(value, abs=0.035)


def _scores(cube: list[list[list[float]]], with_runs: bool = True) -> ScoreSet:
    rows = [
        Score(f"c{i}", f"judge-{j}", f"{k + 1}" if with_runs else None, f"{value:.6f}", None)
        for i, plane in enumerate(cube)
        for j, row in enumerate(plane)
        for k, value in enumerate(row)
    ]
    return ScoreSet("scores", tuple(rows), 0)


def test_bootstrap_intervals_cover_in_simulation() -> None:
    rng = random.Random(21)
    rel = TRUE["pr"] / 2 + TRUE["po"] / 2 + TRUE["pro"] / 4
    absolute = rel + TRUE["r"] / 2 + TRUE["o"] / 2 + TRUE["ro"] / 4
    true_g = TRUE["p"] / (TRUE["p"] + rel)
    true_phi = TRUE["p"] / (TRUE["p"] + absolute)
    covered_g = covered_phi = 0
    replicates = 120
    for index in range(replicates):
        cube = _simulate(rng, 30, 2, 2)
        setup = GSetup(d_raters=(2,), d_runs=(2,), resamples=300, seed=index)
        result = analyze_generalizability(_scores(cube), setup, 0.95)
        row = next(r for r in result.d_study if r.observed)
        covered_g += row.generalizability_lower <= true_g <= row.generalizability_upper
        covered_phi += row.dependability_lower <= true_phi <= row.dependability_upper
    assert 0.88 <= covered_g / replicates <= 0.99
    assert 0.85 <= covered_phi / replicates <= 0.99


def test_design_detection_and_default_grid() -> None:
    rng = random.Random(5)
    cube = _simulate(rng, 12, 3, 2)
    result = analyze_generalizability(_scores(cube), GSetup(resamples=50), 0.95)
    assert result.design == "cases × raters × runs"
    assert (result.raters, result.runs) == (("judge-0", "judge-1", "judge-2"), ("1", "2"))
    sizes = {(row.raters, row.runs) for row in result.d_study}
    assert (3, 2) in sizes and (10, 5) in sizes and (1, 1) in sizes
    assert sum(row.observed for row in result.d_study) == 1
    assert {c.source for c in result.components} == set(TRUE)

    one_run = analyze_generalizability(
        _scores([[[row[0]] for row in plane] for plane in cube], with_runs=False),
        GSetup(resamples=50),
        0.95,
    )
    assert one_run.design == "cases × raters"
    assert {c.source for c in one_run.components} == {"p", "r", "pr"}
    assert all(row.runs == 1 for row in one_run.d_study)

    one_rater = analyze_generalizability(
        _scores([[plane[0]] for plane in cube]), GSetup(resamples=50), 0.95
    )
    assert one_rater.design == "cases × runs"
    assert {c.source for c in one_rater.components} == {"p", "o", "po"}


def test_incomplete_cases_are_dropped_and_counted() -> None:
    rng = random.Random(6)
    data = _scores(_simulate(rng, 10, 2, 2))
    kept = tuple(s for s in data.scores if not (s.case_id == "c0" and s.run == "2"))
    result = analyze_generalizability(ScoreSet(data.label, kept, 3), GSetup(resamples=50), 0.95)
    assert (result.complete_cases, result.dropped_cases, result.blank_scores) == (9, 1, 3)
    assert any("fewer than 30" in w for w in result.warnings)


def test_excluded_raters_and_negative_components() -> None:
    matrix = [[1, 5, 3], [5, 1, 3], [3, 3, 4], [2, 4, 3]]
    data = _scores(_cube(matrix), with_runs=False)
    result = analyze_generalizability(data, GSetup(resamples=50), 0.95)
    negative = [c for c in result.components if c.estimate < 0]
    assert negative and all(c.lower is None for c in negative)
    assert any("negative" in note for note in result.notes)
    reduced = analyze_generalizability(
        data, GSetup(excluded_raters=("judge-2",), resamples=50), 0.95
    )
    assert reduced.raters == ("judge-0", "judge-1") and reduced.excluded_scores == 4


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        (
            [("c1", "j", "1", "1"), ("c2", "j", "1", "2"), ("c3", "j", "1", "3")],
            "one rater and one run",
        ),
        (
            [
                ("c1", "a", None, "1"),
                ("c1", "b", None, "2"),
                ("c2", "a", None, "1"),
                ("c2", "b", None, "3"),
            ],
            "at least 3",
        ),
        ([(f"c{i}", r, None, "2") for i in range(4) for r in "ab"], "no variance"),
        ([("c1", "a", None, "x"), ("c1", "b", None, "1")], "judge|'x'"),
    ],
)
def test_refusals(rows: list[tuple[str, str, str | None, str]], message: str) -> None:
    data = ScoreSet("s", tuple(Score(c, r, o, v, None) for c, r, o, v in rows), 0)
    with pytest.raises(ValueError, match=message):
        analyze_generalizability(data, GSetup(resamples=50), 0.95)


def test_bad_confidence_and_unknown_excluded_rater() -> None:
    data = _scores(_simulate(random.Random(8), 5, 2, 2))
    with pytest.raises(ValueError, match="confidence"):
        analyze_generalizability(data, GSetup(resamples=50), 0)
    with pytest.raises(ValueError, match="'nobody'"):
        analyze_generalizability(data, GSetup(excluded_raters=("nobody",), resamples=50), 0.95)


def test_bootstrap_is_reproducible_with_a_seed() -> None:
    data = _scores(_simulate(random.Random(9), 15, 2, 2))
    first = analyze_generalizability(data, GSetup(resamples=100, seed=4), 0.95)
    second = analyze_generalizability(data, GSetup(resamples=100, seed=4), 0.95)
    assert first.d_study == second.d_study


def _expected_mean_squares(v: dict[str, float], n_p: int, n_r: int, n_o: int) -> dict[str, float]:
    """Brennan (2001), Table 3.3: expected mean squares for the random p x r x o design."""
    return {
        "p": v["pro"] + n_o * v["pr"] + n_r * v["po"] + n_r * n_o * v["p"],
        "r": v["pro"] + n_o * v["pr"] + n_p * v["ro"] + n_p * n_o * v["r"],
        "o": v["pro"] + n_r * v["po"] + n_p * v["ro"] + n_p * n_r * v["o"],
        "pr": v["pro"] + n_o * v["pr"],
        "po": v["pro"] + n_r * v["po"],
        "ro": v["pro"] + n_p * v["ro"],
        "pro": v["pro"],
    }


@pytest.mark.parametrize("sizes", [(20, 4, 4), (7, 2, 5), (50, 3, 2)])
def test_three_facet_coefficients_invert_the_expected_mean_squares(
    sizes: tuple[int, int, int],
) -> None:
    squares = _expected_mean_squares(TRUE, *sizes)
    assert components_from_mean_squares(squares, *sizes) == pytest.approx(TRUE, abs=1e-12)


@pytest.mark.parametrize("sizes", [(20, 4, 1), (9, 1, 3)])
def test_one_facet_coefficients_invert_the_expected_mean_squares(
    sizes: tuple[int, int, int],
) -> None:
    n_p, n_r, n_o = sizes
    facet, size = ("r", n_r) if n_o == 1 else ("o", n_o)
    truth = {"p": 0.7, facet: 0.2, "p" + facet: 0.4}
    squares = {
        "p": truth["p" + facet] + size * truth["p"],
        facet: truth["p" + facet] + n_p * truth[facet],
        "p" + facet: truth["p" + facet],
    }
    assert components_from_mean_squares(squares, *sizes) == pytest.approx(truth, abs=1e-12)


@pytest.mark.parametrize("df", [0.001, 0.01])
def test_chi2_quantile_underflows_to_zero_like_scipy(df: float) -> None:
    assert scipy_chi2_quantile(0.025, df) < 1e-300
    assert chi2_quantile(0.025, df) == 0.0


def test_too_uncertain_components_get_no_interval() -> None:
    # Near-zero true case variance: the case component's Satterthwaite df collapses.
    rng = random.Random(1)
    found = False
    for _ in range(50):
        matrix = [[rng.gauss(0, 1) for _ in range(2)] for _ in range(40)]
        for component in g_components(_cube(matrix), 0.95).values():
            if component.df is not None and component.df < 1:
                found = True
                assert component.lower is None and component.upper is None
            if component.lower is not None and component.upper is not None:
                assert component.lower <= component.estimate <= component.upper
    assert found


def _one_facet_cube(
    rng: random.Random, n_p: int, levels: int, facet: str
) -> list[list[list[float]]]:
    case = [rng.gauss(0, sqrt(0.5)) for _ in range(n_p)]
    level = [rng.gauss(0, sqrt(0.1)) for _ in range(levels)]
    rows = [
        [case[i] + level[j] + rng.gauss(0, sqrt(0.3)) for j in range(levels)] for i in range(n_p)
    ]
    if facet == "rater":
        return [[[value] for value in row] for row in rows]
    return [[row] for row in rows]


@pytest.mark.parametrize("facet", ["rater", "run"])
def test_bootstrap_intervals_cover_for_one_facet(facet: str) -> None:
    rng = random.Random(31 if facet == "rater" else 32)
    true_g = 0.5 / (0.5 + 0.3 / 3)
    true_phi = 0.5 / (0.5 + 0.4 / 3)
    covered_g = covered_phi = 0
    replicates = 100
    for index in range(replicates):
        cube = _one_facet_cube(rng, 30, 3, facet)
        setup = (
            GSetup(d_raters=(3,), resamples=200, seed=index)
            if facet == "rater"
            else GSetup(d_runs=(3,), resamples=200, seed=index)
        )
        result = analyze_generalizability(_scores(cube, with_runs=facet == "run"), setup, 0.95)
        row = next(r for r in result.d_study if r.observed)
        covered_g += row.generalizability_lower <= true_g <= row.generalizability_upper
        covered_phi += row.dependability_lower <= true_phi <= row.dependability_upper
    assert 0.86 <= covered_g / replicates <= 0.99
    assert 0.84 <= covered_phi / replicates <= 0.99
