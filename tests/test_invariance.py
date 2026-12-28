"""DR-0026 measurement invariance as multi-group 2PL: SciPy oracle, identities, simulation."""

import random
from dataclasses import replace
from math import exp
from pathlib import Path

import pytest

from evalid.adapters.markdown_invariance_report import MarkdownInvarianceReportWriter
from evalid.cli import main
from evalid.domain.dif import DifSetup
from evalid.domain.invariance import InvarianceResult
from evalid.domain.irt import IrtSetup
from evalid.domain.item_analysis import ItemScore, ItemScoreSet
from evalid.statistics.dif import analyze_dif
from evalid.statistics.invariance import analyze_invariance
from evalid.statistics.irt import analyze_irt
from oracles import multigroup_two_pl

A = [1.2, 0.8, 1.5, 1.0, 1.8, 0.9]
B = [-1.0, -0.4, 0.0, 0.4, 0.8, 1.2]


def _simulate(
    seed: int,
    n: int,
    focal_mean: float = 0.0,
    focal_sd: float = 1.0,
    focal_items: dict[int, tuple[float, float]] | None = None,
    a: list[float] = A,
    b: list[float] = B,
) -> tuple[ItemScoreSet, dict[str, str], dict[str, list[tuple[int, ...]]]]:
    """Reference and focal groups of n; focal_items overrides (a, b) for focal subjects."""
    rng = random.Random(seed)
    rows: list[ItemScore] = []
    groups: dict[str, str] = {}
    patterns: dict[str, list[tuple[int, ...]]] = {"en": [], "es": []}
    for group, mean, sd in (("en", 0.0, 1.0), ("es", focal_mean, focal_sd)):
        for index in range(n):
            subject = f"{group}-{index}"
            groups[subject] = group
            theta = rng.gauss(mean, sd)
            pattern: list[int] = []
            for item, (slope, difficulty) in enumerate(zip(a, b, strict=True)):
                if group == "es" and focal_items and item in focal_items:
                    slope, difficulty = focal_items[item]
                x = int(rng.random() < 1 / (1 + exp(-slope * (theta - difficulty))))
                pattern.append(x)
                rows.append(ItemScore(subject, f"q{item + 1}", str(x)))
            patterns[group].append(tuple(pattern))
    return ItemScoreSet("sim", tuple(rows), 0), groups, patterns


SETUP = DifSetup("en", "es")


@pytest.fixture(scope="module")
def planted() -> tuple[InvarianceResult, dict[str, list[tuple[int, ...]]]]:
    data, groups, patterns = _simulate(1, 400, focal_mean=-0.5, focal_items={2: (1.5, 0.9)})
    return analyze_invariance(data, groups, SETUP), patterns


@pytest.mark.parametrize("level", ["configural", "metric", "scalar"])
def test_models_match_scipy(
    planted: tuple[InvarianceResult, dict[str, list[tuple[int, ...]]]], level: str
) -> None:
    result, patterns = planted
    oracle = multigroup_two_pl(patterns["en"], patterns["es"], level)
    fit = {"configural": result.configural, "metric": result.metric, "scalar": result.scalar}
    assert fit[level].log_likelihood == pytest.approx(oracle["loglik"], abs=1e-6)


def test_purified_item_tests_match_scipy(
    planted: tuple[InvarianceResult, dict[str, list[tuple[int, ...]]]],
) -> None:
    result, patterns = planted
    names = [item.item for item in result.items]
    freed = tuple(j for j, name in enumerate(names) if name not in result.anchors)
    assert 2 in freed  # the planted item leaves the anchor set in stage 1
    base = multigroup_two_pl(patterns["en"], patterns["es"], "scalar", freed)
    assert result.focal_mean == pytest.approx(base["mu"], abs=1e-4)
    assert result.focal_sd == pytest.approx(base["sigma"], abs=1e-4)
    # A freed item: its estimates come from the base model; its test constrains it again.
    item = result.items[2]
    assert item.focal_a == pytest.approx(base["a_focal"][2], abs=1e-4)
    assert item.focal_b == pytest.approx(base["b_focal"][2], abs=1e-4)
    assert item.reference_b == pytest.approx(base["b_ref"][2], abs=1e-4)
    rest = tuple(j for j in freed if j != 2)
    constrained = multigroup_two_pl(patterns["en"], patterns["es"], "scalar", rest)
    assert item.chi2 == pytest.approx(2 * (base["loglik"] - constrained["loglik"]), abs=1e-5)
    # An anchor item: tested by freeing it as well.
    anchor = names.index(result.anchors[0])
    widened = multigroup_two_pl(
        patterns["en"], patterns["es"], "scalar", tuple(sorted((*freed, anchor)))
    )
    assert result.items[anchor].focal_a == pytest.approx(widened["a_focal"][anchor], abs=1e-4)
    assert result.items[anchor].chi2 == pytest.approx(
        max(2 * (widened["loglik"] - base["loglik"]), 0.0), abs=1e-5
    )


def test_configural_is_the_sum_of_separate_fits(
    planted: tuple[InvarianceResult, dict[str, list[tuple[int, ...]]]],
) -> None:
    result, patterns = planted
    total = 0.0
    for group in ("en", "es"):
        rows = tuple(
            ItemScore(f"{group}-{i}", f"q{j + 1}", str(x))
            for i, pattern in enumerate(patterns[group])
            for j, x in enumerate(pattern)
        )
        total += analyze_irt(ItemScoreSet(group, rows, 0), IrtSetup()).two_pl.log_likelihood
    assert result.configural.log_likelihood == pytest.approx(total, abs=1e-6)


def test_planted_dif_is_found_with_its_direction(
    planted: tuple[InvarianceResult, dict[str, list[tuple[int, ...]]]],
) -> None:
    result, _ = planted
    assert result.scalar_test.p_value < 0.001
    assert not result.comparable
    flagged = result.items[2]
    assert flagged.item == "q3" and flagged.p_holm < 0.001
    assert flagged.focal_b - flagged.reference_b == pytest.approx(0.9, abs=0.35)
    assert flagged.signed_difference < -0.1  # harder for the focal group
    others = [item for i, item in enumerate(result.items) if i != 2]
    assert all(item.p_holm > 0.01 for item in others)


def test_non_uniform_dif_is_found_where_mantel_haenszel_is_blind() -> None:
    # q3's curve crosses the reference curve at its difficulty: easier for low-ability
    # focal subjects, harder for high-ability ones, so the matched odds ratio is about 1.
    data, groups, _ = _simulate(2, 600, focal_items={2: (0.3, 0.0)})
    result = analyze_invariance(data, groups, SETUP)
    item = result.items[2]
    assert item.p_holm < 0.01
    assert item.focal_a < item.reference_a
    assert abs(item.signed_difference) < 0.05 < item.unsigned_difference
    mh = analyze_dif(data, groups, SETUP, 0.95).items[2]
    assert mh.p_value > 0.05


def test_mean_difference_is_recovered_when_invariance_holds() -> None:
    data, groups, _ = _simulate(3, 800, focal_mean=-0.6, focal_sd=1.3)
    result = analyze_invariance(data, groups, SETUP)
    assert result.comparable
    assert result.focal_mean == pytest.approx(-0.6, abs=0.2)
    assert result.focal_sd == pytest.approx(1.3, abs=0.2)
    assert result.focal_mean is not None and result.focal_mean_se is not None
    lower = result.focal_mean - 1.96 * result.focal_mean_se
    upper = result.focal_mean + 1.96 * result.focal_mean_se
    assert lower < -0.6 < upper


def test_no_dif_rejects_at_about_the_nominal_rate() -> None:
    rejections = tests = 0
    statistics: list[float] = []
    for seed in range(10, 22):
        data, groups, _ = _simulate(seed, 250, a=A[:5], b=B[:5])
        for item in analyze_invariance(data, groups, SETUP).items:
            tests += 1
            rejections += item.p_value < 0.05
            statistics.append(item.chi2)
    assert 0.01 <= rejections / tests <= 0.12
    # Under no DIF each statistic is about chi-squared on 2 df, so their mean is about 2.
    assert 1.4 <= sum(statistics) / len(statistics) <= 2.8


def test_missing_responses_match_scipy() -> None:
    data, groups, patterns = _simulate(6, 200, a=A[:4], b=B[:4])
    rng = random.Random(7)
    dropped = {(s.subject_id, s.item_id) for s in data.scores if rng.random() < 0.15}
    kept = tuple(s for s in data.scores if (s.subject_id, s.item_id) not in dropped)
    result = analyze_invariance(ItemScoreSet("sim", kept, 0), groups, SETUP)
    assert result.partial_subjects > 0
    partial = {
        group: [
            tuple(
                None if (f"{group}-{i}", f"q{j + 1}") in dropped else x
                for j, x in enumerate(pattern)
            )
            for i, pattern in enumerate(rows)
        ]
        for group, rows in patterns.items()
    }
    for level, fit in (
        ("configural", result.configural),
        ("metric", result.metric),
        ("scalar", result.scalar),
    ):
        oracle = multigroup_two_pl(partial["en"], partial["es"], level)
        assert fit.log_likelihood == pytest.approx(oracle["loglik"], abs=1e-6)


def test_too_few_anchors_withholds_the_mean_and_stage_two() -> None:
    # Three of four items differ, so the first stage flags every item and no anchor is left:
    # freeing all items leaves the focal mean and SD unidentified.
    focal = {0: (1.2, 0.5), 1: (0.8, -1.6), 2: (1.5, 1.5)}
    data, groups, _ = _simulate(11, 500, focal_items=focal, a=A[:4], b=B[:4])
    result = analyze_invariance(data, groups, SETUP)
    assert result.anchors == () and not result.purified
    assert result.focal_mean is None and result.focal_sd is None
    assert not result.comparable
    assert all(item.chi2 > 10 for item in result.items)  # first-stage tests, not zeros
    assert any("too few anchors" in w for w in result.warnings)
    report = MarkdownInvarianceReportWriter().render(result)
    assert "mean and SD cannot be estimated" in report
    assert "first stage only" in report


def test_summary_when_level_tests_hold_but_an_item_is_flagged(
    planted: tuple[InvarianceResult, dict[str, list[tuple[int, ...]]]],
) -> None:
    result, _ = planted
    holds = replace(result.scalar_test, chi2=3.0, p_value=0.5)
    edited = replace(
        result,
        metric_test=replace(result.metric_test, chi2=3.0, p_value=0.5),
        scalar_test=holds,
    )
    summary = MarkdownInvarianceReportWriter().render(edited).split("## Models")[0]
    assert "Neither overall test rejects invariance, but single items do" in summary
    assert "supported" not in summary


def test_accounting_warnings_and_notes() -> None:
    data, groups, _ = _simulate(4, 60, a=A[:4], b=B[:4])
    groups = {**groups, "en-0": "fr", "ghost": "es"}
    del groups["en-1"]
    result = analyze_invariance(data, groups, SETUP)
    assert (result.reference_subjects, result.focal_subjects) == (58, 60)
    assert (result.other_group, result.without_group, result.without_scores) == (1, 1, 1)
    assert any("fewer than 200" in w for w in result.warnings)
    assert any("anchor" in note for note in result.notes)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ("same", "different groups"),
        ("unknown", "'de'"),
        ("constant", "q2 is 1 for every es subject"),
        ("absent", "q2 has no scores in group 'es'"),
        ("small", "at least 50"),
        ("items", "at least 3 items"),
    ],
)
def test_refusals(change: str, message: str) -> None:
    data, groups, _ = _simulate(5, 60, a=A[:4], b=B[:4])
    setup = SETUP
    if change == "same":
        setup = DifSetup("en", "en")
    elif change == "unknown":
        setup = DifSetup("en", "de")
    elif change == "constant":
        data = ItemScoreSet(
            "x",
            tuple(
                ItemScore(s.subject_id, s.item_id, "1")
                if s.item_id == "q2" and s.subject_id.startswith("es")
                else s
                for s in data.scores
            ),
            0,
        )
    elif change == "absent":
        data = ItemScoreSet(
            "x",
            tuple(
                s for s in data.scores if not (s.item_id == "q2" and s.subject_id.startswith("es"))
            ),
            0,
        )
    elif change == "small":
        groups = {s: g for s, g in groups.items() if g == "en" or int(s[3:]) < 40}
    else:
        setup = DifSetup("en", "es", ("q1", "q2"))
    with pytest.raises(ValueError, match=message):
        analyze_invariance(data, groups, setup)


def test_cli_and_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    data, groups, _ = _simulate(1, 300, focal_items={2: (1.5, 1.2)})
    scores = tmp_path / "s.csv"
    scores.write_text(
        "subject_id,item_id,score\n"
        + "\n".join(f"{s.subject_id},{s.item_id},{s.value}" for s in data.scores),
        encoding="utf-8",
    )
    group_file = tmp_path / "g.csv"
    group_file.write_text(
        "subject_id,group\n" + "\n".join(f"{s},{g}" for s, g in groups.items()), encoding="utf-8"
    )
    output = tmp_path / "out" / "inv.md"
    args = [
        "invariance",
        "--scores",
        str(scores),
        "--groups",
        str(group_file),
        "--reference",
        "en",
        "--focal",
        "es",
        "--output",
        str(output),
    ]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "6 items; 300 en and 300 es subjects." in out
    assert "Scalar invariance: rejected" in out
    assert "q3:" in out
    report = output.read_text(encoding="utf-8")
    assert "| Scalar (equal a and b) |" in report
    assert "not proof" in report
    assert main([*args[:-2], "--reference", "xx", "--output", str(tmp_path / "x.md")]) == 2


def test_report_escapes_and_says_when_means_are_comparable() -> None:
    data, groups, _ = _simulate(3, 300, a=A[:4], b=B[:4])
    groups = {s: ("a|b" if g == "en" else "<c>") for s, g in groups.items()}
    result = analyze_invariance(data, groups, DifSetup("a|b", "<c>"))
    report = MarkdownInvarianceReportWriter().render(result)
    assert "a\\|b" in report and "&lt;c&gt;" in report and "<c>" not in report
    assert result.comparable
    assert "Comparing the groups' scores is supported by these tests" in report
