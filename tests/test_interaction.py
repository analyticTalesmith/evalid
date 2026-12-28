"""Two crossed within-case factors: the interaction (DR-0036)."""

import random
from pathlib import Path

import pytest

import oracles
from evalid.cli import main
from evalid.domain.interaction import EffectTest, UntestedEffect
from evalid.domain.results_table import (
    Observation,
    OutcomeKind,
    RepeatedSetup,
    ResultsTable,
)
from evalid.statistics.interaction import analyze_interaction, two_way_rm_anova

Cube = list[list[list[float]]]


def _cube(n: int, a: int, b: int, seed: int, interaction: float = 0.0) -> Cube:
    rng = random.Random(seed)
    cube: Cube = []
    for _ in range(n):
        case = rng.gauss(0, 0.3)
        cube.append(
            [
                [
                    0.5 + 0.1 * i + 0.05 * j + interaction * i * j + case
                    + rng.gauss(0, 0.1 + 0.03 * i * j)
                    for j in range(b)
                ]
                for i in range(a)
            ]
        )  # fmt: skip
    return cube


def _tested(effects: tuple[EffectTest | UntestedEffect, ...]) -> dict[str, EffectTest]:
    tested = {e.name: e for e in effects if isinstance(e, EffectTest)}
    assert len(tested) == len(effects)
    return tested


def _table(cube: Cube, outcome: OutcomeKind = "number") -> ResultsTable:
    models = ["opus-5-5", "opus-5-6", "llama"]
    assets = ["no-skill", "skill", "skill-v2"]
    return ResultsTable(
        "table",
        ("model", "asset"),
        outcome,
        "score",
        tuple(
            Observation(f"q{i}", (models[a], assets[b]), None, value)
            for i, case in enumerate(cube)
            for a, row in enumerate(case)
            for b, value in enumerate(row)
        ),
    )


@pytest.mark.parametrize(("n", "a", "b", "seed"), [(12, 3, 2, 1), (15, 2, 3, 2), (20, 2, 2, 3)])
def test_two_way_rm_anova_matches_statsmodels(n: int, a: int, b: int, seed: int) -> None:
    cube = _cube(n, a, b, seed, interaction=0.08)

    effects = _tested(two_way_rm_anova(cube, ("a", "b")))

    expected = oracles.anova_rm_two_way(cube)
    for name in ("a", "b", "a:b"):
        effect = effects[name.replace(":", " x ")]
        f, df1, df2, p = expected[name]
        assert (effect.statistic, effect.df_numerator, effect.df_denominator) == pytest.approx(
            (f, df1, df2)
        )
        assert effect.p_value == pytest.approx(p, rel=1e-6)


def test_each_effects_epsilon_matches_its_contrast_eigenvalues() -> None:
    cube = _cube(14, 3, 3, 4, interaction=0.05)

    effects = _tested(two_way_rm_anova(cube, ("a", "b")))

    expected = oracles.effect_epsilons(cube)
    assert effects["a"].gg_epsilon == pytest.approx(expected["a"])
    assert effects["b"].gg_epsilon == pytest.approx(expected["b"])
    assert effects["a x b"].gg_epsilon == pytest.approx(expected["a:b"])
    assert effects["a x b"].p_gg >= effects["a x b"].p_value


def test_generalized_eta_squared_uses_every_case_related_error_term() -> None:
    cube = _cube(10, 2, 3, 5, interaction=0.1)

    effects = _tested(two_way_rm_anova(cube, ("a", "b")))

    expected = oracles.two_way_generalized_eta_squared(cube)
    for name in ("a", "b", "a:b"):
        assert effects[name.replace(":", " x ")].generalized_eta_squared == pytest.approx(
            expected[name]
        )


def test_a_two_by_two_reports_the_difference_in_differences() -> None:
    cube = _cube(25, 2, 2, 6, interaction=0.15)

    result = analyze_interaction(_table(cube), RepeatedSetup(("model", "asset"), None))

    contrast = result.contrast
    assert contrast is not None
    did = [case[1][1] - case[1][0] - case[0][1] + case[0][0] for case in cube]
    assert contrast.estimate == pytest.approx(sum(did) / len(did))
    t, _, p = oracles.paired_test(did, [0.0] * len(did), 0.95)[:3]
    assert contrast.p_value == pytest.approx(p)
    interaction = _tested(result.effects)["model x asset"]
    assert interaction.statistic == pytest.approx(t**2)


def test_simple_effects_of_the_second_factor_at_each_level_of_the_first() -> None:
    cube = _cube(18, 3, 2, 7, interaction=0.1)

    result = analyze_interaction(_table(cube), RepeatedSetup(("model", "asset"), None))

    assert [item.level for item in result.simple_effects] == ["opus-5-5", "opus-5-6", "llama"]
    raw: list[float] = []
    for level, item in enumerate(result.simple_effects):
        differences = [case[level][1] - case[level][0] for case in cube]
        assert item.difference == pytest.approx(sum(differences) / len(differences))
        raw.append(oracles.paired_test(differences, [0.0] * len(differences), 0.95)[2])
    assert [item.p_value for item in result.simple_effects] == pytest.approx(raw)
    assert [item.adjusted_p for item in result.simple_effects] == pytest.approx(
        oracles.holm_adjusted(raw)
    )


def test_no_simple_effects_when_the_second_factor_has_more_than_two_levels() -> None:
    result = analyze_interaction(
        _table(_cube(12, 2, 3, 8)), RepeatedSetup(("model", "asset"), None)
    )

    assert result.simple_effects == ()
    assert result.contrast is None
    assert any("two levels" in note for note in result.notes)


def test_a_detected_interaction_says_to_read_the_simple_effects() -> None:
    cube = _cube(40, 2, 2, 9, interaction=0.4)

    result = analyze_interaction(_table(cube), RepeatedSetup(("model", "asset"), None))

    assert result.interaction_detected
    assert any("simple effects" in note for note in result.notes)


def test_pass_fail_is_flagged_as_a_linear_probability_approximation() -> None:
    rng = random.Random(11)
    cube = [[[float(rng.random() < 0.5 + 0.1 * a + 0.1 * b) for b in range(2)] for a in range(2)]
            for _ in range(30)]  # fmt: skip

    result = analyze_interaction(_table(cube, "pass-fail"), RepeatedSetup(("model", "asset"), None))

    assert any("linear-probability" in note for note in result.notes)


def test_interaction_needs_exactly_two_factors() -> None:
    with pytest.raises(ValueError, match="two factors"):
        analyze_interaction(_table(_cube(5, 2, 2, 12)), RepeatedSetup(("model",), None))


def test_a_reference_level_is_refused_for_two_factors() -> None:
    with pytest.raises(ValueError, match="--reference"):
        analyze_interaction(
            _table(_cube(5, 2, 2, 12)), RepeatedSetup(("model", "asset"), "opus-5-5")
        )


def test_cli_runs_the_two_factor_analysis(tmp_path: Path) -> None:
    cube = _cube(16, 2, 2, 13, interaction=0.1)
    lines = ["case_id,model,asset,outcome"] + [
        f"q{i},{model},{asset},{cube[i][a][b]}"
        for i in range(16)
        for a, model in enumerate(("opus-5-5", "opus-5-6"))
        for b, asset in enumerate(("no-skill", "skill"))
    ]
    path = tmp_path / "results.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    output = tmp_path / "interaction.md"

    code = main(
        ["repeated-measures", "--data", str(path), "--factor", "model", "--factor", "asset",
         "--outcome", "number", "--metric", "rubric score", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    report = output.read_text(encoding="utf-8")
    assert "`model` × `asset`" in report
    assert "Difference in differences" in report
    assert "The effect of `asset` at each level of `model`" in report


def test_an_effect_without_error_variance_is_untested_and_the_others_stay() -> None:
    rng = random.Random(9)
    # The asset adds exactly 0.1 on every case and model: its effect has no error variance,
    # and so has the interaction; the model effect varies by case and stays testable.
    cube: Cube = []
    for _ in range(12):
        base = rng.gauss(0.5, 0.2)
        shift = rng.gauss(0.05, 0.05)
        cube.append([[base, base + 0.1], [base + shift, base + shift + 0.1]])

    result = analyze_interaction(_table(cube), RepeatedSetup(("model", "asset"), None))

    kinds = {e.name: type(e).__name__ for e in result.effects}
    assert kinds == {
        "model": "EffectTest",
        "asset": "UntestedEffect",
        "model x asset": "UntestedEffect",
    }
    assert result.interaction_detected is None
    assert any("asset effect has no error variance" in note for note in result.notes)


def test_an_all_pass_grid_reports_no_test_instead_of_failing(tmp_path: Path) -> None:
    data = tmp_path / "pass.csv"
    rows = ["case_id,model,asset,outcome"] + [
        f"q{i},{m},{a},pass" for i in range(6) for m in ("old", "new") for a in ("no", "yes")
    ]
    data.write_text("\n".join(rows) + "\n", encoding="utf-8")
    output = tmp_path / "report.md"

    code = main(
        ["repeated-measures", "--data", str(data), "--factor", "model", "--factor", "asset",
         "--outcome", "pass-fail", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    assert "could not be tested" in output.read_text(encoding="utf-8")


def test_reference_names_the_baseline_level_of_the_second_factor() -> None:
    cube = _cube(20, 2, 2, 6, interaction=0.15)
    plain = analyze_interaction(_table(cube), RepeatedSetup(("model", "asset"), None))

    flipped = analyze_interaction(_table(cube), RepeatedSetup(("model", "asset"), "skill"))

    assert flipped.cells.levels[1] == ("skill", "no-skill")
    assert plain.contrast is not None and flipped.contrast is not None
    assert flipped.contrast.estimate == pytest.approx(-plain.contrast.estimate)
    assert [s.difference for s in flipped.simple_effects] == pytest.approx(
        [-s.difference for s in plain.simple_effects]
    )


def test_a_reference_that_is_not_a_level_of_the_second_factor_is_refused() -> None:
    cube = _cube(10, 2, 2, 6)

    with pytest.raises(ValueError, match="baseline level of the second factor"):
        analyze_interaction(_table(cube), RepeatedSetup(("model", "asset"), "opus-5-5"))


def test_the_two_factor_report_gives_runs_and_missing_combinations(tmp_path: Path) -> None:
    data = tmp_path / "runs.csv"
    rng = random.Random(3)
    rows = ["case_id,model,asset,run,outcome"]
    for i in range(10):
        for m in ("old", "new"):
            for a in ("no", "yes"):
                if i == 9 and m == "new" and a == "yes":
                    continue
                for r in range(2):
                    rows.append(f"q{i},{m},{a},{r},{rng.random():.4f}")
    data.write_text("\n".join(rows) + "\n", encoding="utf-8")
    output = tmp_path / "report.md"

    code = main(
        ["repeated-measures", "--data", str(data), "--factor", "model", "--factor", "asset",
         "--outcome", "number", "--output", str(output)]
    )  # fmt: skip

    assert code == 0
    report = output.read_text(encoding="utf-8")
    assert "**Runs per case and combination:** 2, averaged." in report
    assert "**Cases missing each combination:**" in report
