"""DR-0025 IRT: Rizopoulos (2006) printed LSAT results, SciPy and NumPy oracles, simulation."""

import random
from math import exp, log1p
from pathlib import Path
from statistics import correlation

import pytest

from evalid.adapters.markdown_irt_report import MarkdownIrtReportWriter
from evalid.cli import main
from evalid.domain.irt import IrtResult, IrtSetup
from evalid.domain.item_analysis import ItemScore, ItemScoreSet
from evalid.statistics.irt import (
    analyze_irt,
    gauss_hermite_normal,
    map_score,
    pattern_probability,
)
from oracles import gauss_hermite_normal as numpy_gauss_hermite
from oracles import information as numpy_information
from oracles import two_pl_marginal_ml

# Rizopoulos (2006), JSS 17(5), p. 14: factor.scores(rasch(LSAT)) for the 30 observed
# response patterns of the LSAT data (Bock and Lieberman 1970): pattern, observed count,
# expected count, empirical Bayes score z1 and its standard error.
LSAT = [
    ("00000", 3, 2.364, -1.910, 0.790),
    ("00001", 6, 5.468, -1.439, 0.793),
    ("00010", 2, 2.474, -1.439, 0.793),
    ("00011", 11, 8.249, -0.959, 0.801),
    ("00100", 1, 0.852, -1.439, 0.793),
    ("00101", 1, 2.839, -0.959, 0.801),
    ("00110", 3, 1.285, -0.959, 0.801),
    ("00111", 4, 6.222, -0.466, 0.816),
    ("01000", 1, 1.819, -1.439, 0.793),
    ("01001", 8, 6.063, -0.959, 0.801),
    ("01011", 16, 13.288, -0.466, 0.816),
    ("01101", 3, 4.574, -0.466, 0.816),
    ("01110", 2, 2.070, -0.466, 0.816),
    ("01111", 15, 14.749, 0.049, 0.836),
    ("10000", 10, 10.273, -1.439, 0.793),
    ("10001", 29, 34.249, -0.959, 0.801),
    ("10010", 14, 15.498, -0.959, 0.801),
    ("10011", 81, 75.060, -0.466, 0.816),
    ("10100", 3, 5.334, -0.959, 0.801),
    ("10101", 28, 25.834, -0.466, 0.816),
    ("10110", 15, 11.690, -0.466, 0.816),
    ("10111", 80, 83.310, 0.049, 0.836),
    ("11000", 16, 11.391, -0.959, 0.801),
    ("11001", 56, 55.171, -0.466, 0.816),
    ("11010", 21, 24.965, -0.466, 0.816),
    ("11011", 173, 177.918, 0.049, 0.836),
    ("11100", 11, 8.592, -0.466, 0.816),
    ("11101", 61, 61.235, 0.049, 0.836),
    ("11110", 28, 27.709, 0.049, 0.836),
    ("11111", 298, 295.767, 0.593, 0.862),
]


def _lsat() -> ItemScoreSet:
    rows: list[ItemScore] = []
    subject = 0
    for pattern, count, *_ in LSAT:
        for _ in range(count):
            subject += 1
            for item, value in enumerate(pattern, start=1):
                rows.append(ItemScore(f"s{subject}", f"Item{item}", value))
    return ItemScoreSet("LSAT", tuple(rows), 0)


@pytest.fixture(scope="module")
def lsat() -> IrtResult:
    return analyze_irt(_lsat(), IrtSetup())


def _v(value: float | None) -> float:
    assert value is not None
    return value


def test_data_matches_the_papers_descriptives() -> None:
    assert sum(row[1] for row in LSAT) == 1000
    shares = [sum(c for p, c, *_ in LSAT if p[i] == "1") / 1000 for i in range(5)]
    assert shares == pytest.approx([0.924, 0.709, 0.553, 0.763, 0.870])


@pytest.mark.parametrize("points", [1, 2, 5, 21, 40])
def test_quadrature_matches_numpy(points: int) -> None:
    nodes, weights = gauss_hermite_normal(points)
    expected_nodes, expected_weights = numpy_gauss_hermite(points)
    assert sorted(nodes) == pytest.approx(sorted(expected_nodes), abs=1e-12)
    assert sum(weights) == pytest.approx(1.0, abs=1e-14)
    order = sorted(range(points), key=lambda i: nodes[i])
    expected = sorted(range(points), key=lambda i: expected_nodes[i])
    assert [weights[i] for i in order] == pytest.approx(
        [expected_weights[i] for i in expected], abs=1e-14
    )


def test_rasch_reproduces_the_printed_lsat_fit(lsat: IrtResult) -> None:
    # summary(rasch(LSAT)): Dffclt and Dscrmn values with std.err, log.Lik, AIC, BIC.
    rasch = lsat.rasch
    printed = [
        (-3.6153, 0.3266),
        (-1.3224, 0.1422),
        (-0.3176, 0.0977),
        (-1.7301, 0.1691),
        (-2.7802, 0.2510),
    ]
    for item, (difficulty, se) in zip(rasch.items, printed, strict=True):
        assert item.difficulty == pytest.approx(difficulty, abs=1e-4)
        assert _v(item.difficulty_se) == pytest.approx(se, abs=1e-4)
        assert item.discrimination == pytest.approx(0.7551, abs=1e-4)
        assert _v(item.discrimination_se) == pytest.approx(0.0694, abs=1e-4)
    assert rasch.log_likelihood == pytest.approx(-2466.938, abs=1e-3)
    assert rasch.aic == pytest.approx(4945.875, abs=2e-3)
    assert rasch.bic == pytest.approx(4975.322, abs=2e-3)
    assert rasch.parameters == 6 and rasch.converged


def test_two_pl_and_the_likelihood_ratio_test_match_the_paper(lsat: IrtResult) -> None:
    # anova(rasch(LSAT), ltm(LSAT ~ z1)): AIC 4953.31, BIC 5002.38, log.Lik -2466.65,
    # LRT 0.57 on 4 df, p 0.967.
    two_pl = lsat.two_pl
    assert two_pl.log_likelihood == pytest.approx(-2466.65, abs=6e-3)
    assert two_pl.aic == pytest.approx(4953.31, abs=6e-3)
    assert two_pl.bic == pytest.approx(5002.38, abs=6e-3)
    assert two_pl.parameters == 10
    assert lsat.lrt_chi2 == pytest.approx(0.57, abs=6e-3)
    assert lsat.lrt_df == 4
    assert lsat.lrt_p == pytest.approx(0.967, abs=6e-4)


def test_two_pl_parameters_match_scipy_on_the_same_quadrature(lsat: IrtResult) -> None:
    patterns = [tuple(int(v) for v in p) for p, *_ in LSAT]
    counts = [c for _, c, *_ in LSAT]
    a, b, loglik = two_pl_marginal_ml(patterns, counts, 21)
    for item, slope, difficulty in zip(lsat.two_pl.items, a, b, strict=True):
        assert item.discrimination == pytest.approx(slope, abs=1e-4)
        assert item.difficulty == pytest.approx(difficulty, abs=1e-4)
    assert lsat.two_pl.log_likelihood == pytest.approx(loglik, abs=1e-6)


def test_two_pl_is_close_to_the_exact_integral(lsat: IrtResult) -> None:
    patterns = [tuple(int(v) for v in p) for p, *_ in LSAT]
    counts = [c for _, c, *_ in LSAT]
    a, b, loglik = two_pl_marginal_ml(patterns, counts, 101)
    for item, slope, difficulty in zip(lsat.two_pl.items, a, b, strict=True):
        assert item.discrimination == pytest.approx(slope, abs=5e-3)
        assert item.difficulty == pytest.approx(difficulty, abs=1e-2)
    assert lsat.two_pl.log_likelihood == pytest.approx(loglik, abs=1e-2)


def test_scores_and_expected_counts_match_the_printed_table(lsat: IrtResult) -> None:
    rasch = lsat.rasch
    a = [item.discrimination for item in rasch.items]
    b = [item.difficulty for item in rasch.items]
    for pattern, _, expected, z1, se in LSAT:
        responses = tuple(int(v) for v in pattern)
        theta, theta_se = map_score(responses, a, b)
        assert theta == pytest.approx(z1, abs=1e-3)
        assert theta_se == pytest.approx(se, abs=1e-3)
        assert 1000 * pattern_probability(responses, a, b) == pytest.approx(expected, abs=1e-3)


def test_missing_responses_are_skipped_not_scored() -> None:
    theta_all, _ = map_score((1, None, None), [1.0, 1.0, 1.0], [0.0, 5.0, -5.0])
    theta_one, _ = map_score((1,), [1.0], [0.0])
    assert theta_all == pytest.approx(theta_one)


def _simulate(
    rng: random.Random, n: int, a: list[float], b: list[float], missing: float = 0.0
) -> ItemScoreSet:
    rows: list[ItemScore] = []
    for subject in range(n):
        theta = rng.gauss(0, 1)
        for item, (slope, difficulty) in enumerate(zip(a, b, strict=True)):
            if rng.random() < missing:
                continue
            p = 1 / (1 + exp(-slope * (theta - difficulty)))
            rows.append(ItemScore(f"s{subject}", f"q{item + 1}", "1" if rng.random() < p else "0"))
    return ItemScoreSet("sim", tuple(rows), 0)


A = [0.6, 1.0, 1.5, 2.0, 0.9, 1.2, 0.3, 1.8]
B = [-1.5, -0.5, 0.0, 0.5, 1.0, -1.0, 0.2, 1.5]


def test_two_pl_recovers_known_parameters() -> None:
    data = _simulate(random.Random(3), 3000, A, B)
    result = analyze_irt(data, IrtSetup())
    for item, slope, difficulty in zip(result.two_pl.items, A, B, strict=True):
        assert item.discrimination == pytest.approx(slope, abs=0.2)
        if slope >= 0.5:
            assert item.difficulty == pytest.approx(difficulty, abs=0.25)
    assert result.lrt_p < 0.001
    assert "low discrimination" in " ".join(result.two_pl.items[6].flags)


def test_missing_responses_are_counted_and_noted() -> None:
    data = _simulate(random.Random(3), 150, A[:5], B[:5], missing=0.1)
    result = analyze_irt(data, IrtSetup())
    assert 0 < result.partial_subjects < 150
    assert result.rasch.converged and result.two_pl.converged
    assert any("missing at random" in note for note in result.notes)


def test_rasch_data_is_not_rejected_too_often() -> None:
    rng = random.Random(4)
    rejections = sum(
        analyze_irt(_simulate(rng, 300, [1.0] * 6, B[:6]), IrtSetup()).lrt_p < 0.05
        for _ in range(20)
    )
    assert rejections <= 4


def test_counts_warnings_and_flags() -> None:
    data = _simulate(random.Random(5), 80, [1.0, 1.2, -0.8, 1.0], [0.0, -0.5, 0.3, 3.5])
    blank = ItemScoreSet("sim", data.scores, 2, (*{s.subject_id for s in data.scores}, "ghost"))
    result = analyze_irt(blank, IrtSetup())
    assert result.subjects == 80 and result.dropped_subjects == 1
    assert any("fewer than 100" in w for w in result.warnings)
    assert any("fewer than 200" in w for w in result.warnings)
    flags = {item.item: item.flags for item in result.two_pl.items}
    assert any("negative" in f for f in flags["q3"])


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("non-binary", "0 or 1"),
        ("constant", "1 for all 40 subjects"),
        ("two-items", "at least 3 items"),
        ("few", "IRT needs at least 10"),
        ("unknown-exclude", "'nope'"),
    ],
)
def test_refusals(change: str, message: str) -> None:
    data = _simulate(random.Random(6), 40, [1.0] * 4, [0.0, 0.5, -0.5, 1.0])
    setup = IrtSetup()
    if change == "non-binary":
        data = ItemScoreSet("x", (*data.scores[1:], ItemScore("s0", "q1", "0.5")), 0)
    elif change == "constant":
        data = ItemScoreSet(
            "x",
            tuple(
                ItemScore(s.subject_id, s.item_id, "1" if s.item_id == "q2" else s.value)
                for s in data.scores
            ),
            0,
        )
    elif change == "two-items":
        setup = IrtSetup(("q1", "q2"))
    elif change == "few":
        data = ItemScoreSet("x", tuple(s for s in data.scores if int(s.subject_id[1:]) < 9), 0)
    else:
        setup = IrtSetup(("nope",))
    with pytest.raises(ValueError, match=message):
        analyze_irt(data, setup)


def test_cli_and_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data = _lsat()
    scores = tmp_path / "lsat.csv"
    scores.write_text(
        "subject_id,item_id,score\n"
        + "\n".join(f"{s.subject_id},{s.item_id},{s.value}" for s in data.scores),
        encoding="utf-8",
    )
    output = tmp_path / "out" / "irt.md"
    assert main(["irt", "--scores", str(scores), "--output", str(output)]) == 0
    out = capsys.readouterr().out
    assert "5 items, 1000 subjects." in out
    assert "2PL vs Rasch: chi2 0.57 on 4 df, p 0.967" in out
    report = output.read_text(encoding="utf-8")
    assert "| Rasch | 6 | -2466.94 | 4945.88 | 4975.32 |" in report
    assert "| Item1 | 0.924 | -3.62 (0.33) |" in report
    assert "neither is tested here" in report
    assert (
        main(
            [
                "irt",
                "--scores",
                str(scores),
                "--exclude-item",
                "Item9",
                "--output",
                str(tmp_path / "x.md"),
            ]
        )
        == 2
    )


def test_report_escapes_item_names() -> None:
    data = _simulate(random.Random(7), 60, [1.0] * 4, [0.0, 0.5, -0.5, 1.0])
    renamed = ItemScoreSet(
        "a|b",
        tuple(ItemScore(s.subject_id, "<b>" + s.item_id, s.value) for s in data.scores),
        0,
    )
    report = MarkdownIrtReportWriter().render(analyze_irt(renamed, IrtSetup()))
    assert "&lt;b&gt;q1" in report and "<b>" not in report
    assert "a\\|b" in report


def test_information_matches_numpy_at_the_lsat_estimates(lsat: IrtResult) -> None:
    for fit in (lsat.rasch, lsat.two_pl):
        a = [item.discrimination for item in fit.items]
        b = [item.difficulty for item in fit.items]
        for point in fit.information:
            expected = numpy_information(point.theta, a, b)
            assert point.information == pytest.approx(expected, rel=1e-12)
            assert point.theta_se == pytest.approx(expected**-0.5, rel=1e-12)
    assert lsat.rasch.information[1].information == pytest.approx(0.6035, abs=1e-3)


def test_reliability_matches_the_printed_score_table(lsat: IrtResult) -> None:
    thetas = [z for _, count, _, z, _ in LSAT for _ in range(count)]
    errors = [se * se for _, count, _, _, se in LSAT for _ in range(count)]
    mean = sum(thetas) / 1000
    spread = sum((t - mean) ** 2 for t in thetas) / 999
    printed = spread / (spread + sum(errors) / 1000)
    assert lsat.rasch.reliability == pytest.approx(printed, abs=2e-3)


def test_fits_are_not_mirrored() -> None:
    # 30 items x 1000 subjects (seed 17) once converged to (-a, c) for Rasch.
    a = [random.Random(j).uniform(0.4, 2.2) for j in range(30)]
    b = [random.Random(j + 99).uniform(-2, 2) for j in range(30)]
    result = analyze_irt(_simulate(random.Random(17), 1000, a, b), IrtSetup())
    assert result.rasch.items[0].discrimination > 0
    assert all(item.discrimination > 0 for item in result.two_pl.items)
    for fit in (result.rasch, result.two_pl):
        assert correlation([item.difficulty for item in fit.items], b) > 0.9


@pytest.mark.parametrize("responses", [(1, 1, 1, 0), (1, 1, 1, 1), (0, 0, 0, 0), (0, 1, 0, 1)])
def test_map_scores_converge_on_steep_items(responses: tuple[int, ...]) -> None:
    a, b = [20.0] * 4, [-1.0, 0.0, 0.5, 1.0]
    theta, se = map_score(responses, a, b)
    grid = [i / 1000 for i in range(-4000, 4001)]

    def log_posterior(t: float) -> float:
        value = -t * t / 2
        for x, slope, difficulty in zip(responses, a, b, strict=True):
            z = slope * (t - difficulty) * (1 if x else -1)
            value -= log1p(exp(-z)) if z > -700 else -z  # log of the response's probability
        return value

    best = max(grid, key=log_posterior)
    assert theta == pytest.approx(best, abs=2e-3)
    assert 0 < se <= 1


def test_flags_and_warnings_for_extreme_items() -> None:
    data = _simulate(random.Random(8), 400, [1.0, 1.2, 0.9, 6.0, 1.1], [0.0, -0.5, 3.6, 0.2, 0.5])
    result = analyze_irt(data, IrtSetup())
    flags = {item.item: " ".join(item.flags) for item in result.two_pl.items}
    assert "outside +/-3" in flags["q3"]
    assert any("q4" in w and "extreme and unstable" in w for w in result.warnings)
    assert not result.lrt_trustworthy
    report = MarkdownIrtReportWriter().render(result)
    assert "likelihood-ratio test of 2PL against Rasch is not reported" in report


def test_rasch_slope_near_zero_hides_rasch_difficulties() -> None:
    data = _simulate(random.Random(9), 300, [1.5, 1.5, -1.5, -1.5], [0.0, 0.5, 0.0, -0.5])
    result = analyze_irt(data, IrtSetup())
    assert not result.rasch.difficulties_defined
    assert any("indistinguishable from zero" in w for w in result.warnings)
    report = MarkdownIrtReportWriter().render(result)
    assert "| q1 | " in report and " | — | " in report


def test_non_convergence_and_failed_two_pl_are_warned() -> None:
    from evalid.domain.irt import ModelFit
    from evalid.statistics import irt

    lsat = analyze_irt(_lsat(), IrtSetup())
    broken = ModelFit(
        "2PL",
        lsat.two_pl.items,
        lsat.rasch.log_likelihood - 1,
        10,
        0,
        0,
        False,
        0.5,
        0.7,
        True,
        lsat.two_pl.information,
    )
    warnings = irt._warnings(1000, lsat.rasch, broken, -2.0)  # pyright: ignore[reportPrivateUsage]
    assert any("2PL fit did not converge" in w for w in warnings)
    assert any("2PL fit failed" in w for w in warnings)


def test_report_counts_blank_and_excluded_scores() -> None:
    data = _simulate(random.Random(10), 60, [1.0] * 5, [0.0, 0.5, -0.5, 1.0, -1.0])
    with_blanks = ItemScoreSet("x", data.scores, 7)
    result = analyze_irt(with_blanks, IrtSetup(("q5",)))
    assert (result.blank_scores, result.excluded_scores) == (7, 60)
    report = MarkdownIrtReportWriter().render(result)
    assert "7 blank scores and 60 scores on excluded items not used" in report
