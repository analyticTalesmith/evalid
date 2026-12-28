"""DR-0020 pairwise preference: Bradley-Terry against BradleyTerry2's printed baseball model."""

import random

import pytest

from evalid.domain.preference import TIE, Comparison, ComparisonSet
from evalid.statistics.distributions import chi2_survival
from evalid.statistics.preference import analyze_preference
from oracles import bradley_terry_glm
from oracles import chi2_survival as scipy_chi2_survival

TEAMS = ["Milwaukee", "Detroit", "Toronto", "New York", "Boston", "Cleveland", "Baltimore"]
# Agresti (2002): 1987 American League East, wins of the row team over the column team.
WINS = [
    [0, 7, 9, 7, 7, 9, 11],
    [6, 0, 7, 5, 11, 9, 9],
    [4, 6, 0, 7, 7, 8, 12],
    [6, 8, 6, 0, 6, 7, 10],
    [6, 2, 6, 7, 0, 7, 12],
    [4, 4, 5, 6, 6, 0, 6],
    [2, 4, 1, 3, 1, 7, 0],
]
# BradleyTerry2 1.1.4 vignette, summary(baseballModel1): estimate (standard error).
PRINTED = {
    "Boston": (1.1077, 0.3339),
    "Cleveland": (0.6839, 0.3319),
    "Detroit": (1.4364, 0.3396),
    "Milwaukee": (1.5814, 0.3433),
    "New York": (1.2476, 0.3359),
    "Toronto": (1.2945, 0.3367),
}


def _baseball() -> ComparisonSet:
    rows: list[Comparison] = []
    for i, first in enumerate(TEAMS):
        for j, second in enumerate(TEAMS):
            for game in range(WINS[i][j]):
                rows.append(Comparison(f"{first}-{second}-{game}", first, second, first, None))
    return ComparisonSet("baseball", tuple(rows))


def test_reproduces_the_printed_baseball_model() -> None:
    result = analyze_preference(_baseball(), "Baltimore", 0.95)
    strengths = {s.system: s for s in result.systems}
    assert strengths["Baltimore"].strength == 0
    for team, (estimate, error) in PRINTED.items():
        assert strengths[team].strength == pytest.approx(estimate, abs=5e-5)
        assert strengths[team].standard_error == pytest.approx(error, abs=5e-5)
    assert result.comparisons == 273 and result.ties == 0
    assert result.deviance_df == 21 - 6
    # Same fit in statsmodels' GLM: deviance 15.7365 on 15 df (Agresti reports G² of 15.7).
    assert result.deviance == pytest.approx(15.7365, abs=5e-5)
    # Milwaukee against Baltimore expects about 2.2 Baltimore wins: too few for the χ² test.
    assert result.fit_p_value is None
    assert "expected count below 5" in (result.fit_untestable_reason or "")


def test_strengths_are_sorted_and_intervals_are_wald() -> None:
    result = analyze_preference(_baseball(), "Baltimore", 0.90)
    assert [s.system for s in result.systems][:2] == ["Milwaukee", "Detroit"]
    milwaukee = result.systems[0]
    z = 1.6448536269514722
    assert milwaukee.lower == pytest.approx(milwaukee.strength - z * milwaukee.standard_error)
    assert milwaukee.expected_share == pytest.approx(1 / (1 + 2.718281828459045**-1.5814), abs=1e-4)


def test_pairs_are_holm_adjusted_and_no_best_team_is_named() -> None:
    result = analyze_preference(_baseball(), "Baltimore", 0.95)
    assert len(result.pairs) == 21
    raw = sorted(pair.p_value for pair in result.pairs)
    adjusted = sorted(pair.adjusted_p_value for pair in result.pairs)
    assert adjusted[0] == pytest.approx(min(1.0, raw[0] * 21))
    assert result.best is None
    assert "Milwaukee" in result.unbeaten and "Baltimore" not in result.unbeaten
    record = next(p for p in result.pairs if {p.first, p.second} == {"Milwaukee", "Baltimore"})
    assert (record.wins, record.losses) == ((11, 2) if record.first == "Milwaukee" else (2, 11))


def _random_comparisons(seed: int, systems: int, per_pair: int, tie_rate: float) -> ComparisonSet:
    rng = random.Random(seed)
    names = [f"s{index}" for index in range(systems)]
    true = {name: rng.gauss(0, 1) for name in names}
    rows: list[Comparison] = []
    for i, first in enumerate(names):
        for second in names[i + 1 :]:
            for k in range(per_pair):
                if rng.random() < tie_rate:
                    winner = TIE
                else:
                    p = 1 / (1 + pow(2.718281828459045, true[second] - true[first]))
                    winner = first if rng.random() < p else second
                rows.append(Comparison(f"{first}{second}{k}", first, second, winner, "r1"))
    return ComparisonSet("random", tuple(rows))


@pytest.mark.parametrize(("seed", "systems", "tie_rate"), [(1, 3, 0.0), (2, 5, 0.2), (3, 8, 0.1)])
def test_matches_statsmodels_glm_with_half_win_ties(
    seed: int, systems: int, tie_rate: float
) -> None:
    data = _random_comparisons(seed, systems, 25, tie_rate)
    result = analyze_preference(data, "s0", 0.95)
    wins: dict[tuple[str, str], float] = {}
    for row in data.comparisons:
        if row.winner == TIE:
            for a, b in ((row.system_a, row.system_b), (row.system_b, row.system_a)):
                wins[a, b] = wins.get((a, b), 0.0) + 0.5
        else:
            loser = row.system_b if row.winner == row.system_a else row.system_a
            wins[row.winner, loser] = wins.get((row.winner, loser), 0.0) + 1
    names = sorted({s.system for s in result.systems})
    strengths, errors, deviance = bradley_terry_glm(names, wins, "s0")
    for system in result.systems:
        assert system.strength == pytest.approx(strengths[system.system], abs=1e-8)
        assert system.standard_error == pytest.approx(errors[system.system], abs=1e-8)
    assert result.deviance == pytest.approx(deviance, abs=1e-8)


@pytest.mark.parametrize("value", [0.0, 0.5, 3.0, 15.7365, 40.0, 150.0])
@pytest.mark.parametrize("df", [1, 2, 7.5, 15, 60])
def test_chi2_survival_matches_scipy(value: float, df: float) -> None:
    assert chi2_survival(value, df) == pytest.approx(
        scipy_chi2_survival(value, df), rel=1e-9, abs=1e-300
    )


def _rows(*games: tuple[str, str, str]) -> ComparisonSet:
    return ComparisonSet(
        "games",
        tuple(Comparison(f"c{i}", a, b, w, None) for i, (a, b, w) in enumerate(games)),
    )


def test_a_clear_best_system_is_named() -> None:
    games = [("a", "b", "a")] * 45 + [("a", "b", "b")] * 5
    games += [("a", "c", "a")] * 46 + [("a", "c", "c")] * 4
    games += [("b", "c", "b")] * 25 + [("b", "c", "c")] * 25
    result = analyze_preference(_rows(*games), "b", 0.95)
    assert result.best == "a"
    assert result.unbeaten == ("a",)


def test_refuses_a_system_that_never_loses() -> None:
    games = [("a", "b", "a")] * 5 + [("b", "c", "b")] * 3 + [("b", "c", "c")] * 2
    with pytest.raises(ValueError, match="'a' never lost against"):
        analyze_preference(_rows(*games), "b", 0.95)


def test_ties_make_a_finite_maximum() -> None:
    games = [("a", "b", "a")] * 5 + [("a", "b", TIE)] + [("b", "c", "b"), ("b", "c", "c")]
    result = analyze_preference(_rows(*games), "b", 0.95)
    assert result.ties == 1


def test_refuses_disconnected_systems() -> None:
    games = [("a", "b", "a"), ("a", "b", "b"), ("c", "d", "c"), ("c", "d", "d")]
    with pytest.raises(ValueError, match="never compared"):
        analyze_preference(_rows(*games), "a", 0.95)


def test_refuses_unknown_reference_and_bad_confidence() -> None:
    games = [("a", "b", "a"), ("a", "b", "b")]
    with pytest.raises(ValueError, match="'z'"):
        analyze_preference(_rows(*games), "z", 0.95)
    with pytest.raises(ValueError, match="confidence"):
        analyze_preference(_rows(*games), "a", 1.0)


def test_warnings_for_thin_indirect_and_repeated_comparisons() -> None:
    games = [("a", "b", "a"), ("a", "b", "b"), ("b", "c", "b"), ("b", "c", "c")]
    data = ComparisonSet(
        "games",
        (
            *(Comparison("same", a, b, w, None) for a, b, w in games[:2]),
            *(Comparison(f"c{i}", a, b, w, None) for i, (a, b, w) in enumerate(games[2:])),
        ),
    )
    result = analyze_preference(data, "a", 0.95)
    text = " ".join(result.warnings)
    assert "fewer than 30" in text
    assert "never compared directly: a vs c" in text
    assert "1 cases hold more than one comparison" in text


def test_raters_are_counted() -> None:
    data = ComparisonSet(
        "games",
        (
            Comparison("c1", "a", "b", "a", "human-1"),
            Comparison("c2", "a", "b", "b", "judge"),
            Comparison("c3", "a", "b", "b", "judge"),
        ),
    )
    assert analyze_preference(data, "a", 0.95).raters == (("human-1", 1), ("judge", 2))


# --- review regressions -----------------------------------------------------------------


def test_refusal_names_the_never_winning_system_and_groups() -> None:
    games = [("a", "b", "a"), ("a", "b", "b"), ("a", "c", "a"), ("b", "c", "b")]
    with pytest.raises(ValueError, match=r"the group \{'a', 'b'\} never lost.*'c' never won"):
        analyze_preference(_rows(*games), "a", 0.95)


def test_tree_designs_have_no_fit_test() -> None:
    games = [("a", "b", "a")] * 20 + [("a", "b", "b")] * 20
    games += [("b", "c", "b")] * 20 + [("b", "c", "c")] * 20
    result = analyze_preference(_rows(*games), "a", 0.95)
    assert result.deviance_df == 0 and result.fit_p_value is None
    assert "no degrees of freedom" in (result.fit_untestable_reason or "")


def test_fit_is_tested_when_every_pair_has_enough_judgments() -> None:
    data = _random_comparisons(5, 4, 200, 0.0)
    result = analyze_preference(data, "s0", 0.95)
    assert result.fit_p_value is not None and result.fit_untestable_reason is None


def test_far_tail_p_values_are_not_zero() -> None:
    # z is about 33 here; 2 * (1 - Phi(z)) underflows to 0 beyond z of about 8.3.
    games = [("a", "b", "a")] * 3000 + [("a", "b", "b")] * 100
    result = analyze_preference(_rows(*games), "b", 0.95)
    assert 0 < result.pairs[0].p_value < 1e-200


def test_warnings_list_at_most_ten_pairs() -> None:
    data = _random_comparisons(6, 12, 3, 0.2)
    result = analyze_preference(data, "s0", 0.95)
    thin = next(w for w in result.warnings if "fewer than 30" in w)
    assert "and 56 more" in thin


def test_cases_shared_across_pairs_are_flagged() -> None:
    data = ComparisonSet(
        "games",
        (
            Comparison("same", "a", "b", "a", None),
            Comparison("same", "a", "c", "c", None),
            Comparison("other", "b", "c", "b", None),
            Comparison("other2", "a", "b", "b", None),
        ),
    )
    result = analyze_preference(data, "a", 0.95)
    assert any("involving the same system" in w for w in result.warnings)
