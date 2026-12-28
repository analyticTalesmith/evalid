"""DR-0024 Mantel-Haenszel DIF: R's printed rabbits example, statsmodels, simulation."""

import random
from math import exp, log
from pathlib import Path

import pytest

from evalid.adapters.markdown_dif_report import MarkdownDifReportWriter
from evalid.adapters.subject_groups_csv import CsvSubjectGroupsReader
from evalid.cli import main
from evalid.domain.dif import DifSetup
from evalid.domain.item_analysis import ItemScore, ItemScoreSet
from evalid.statistics.dif import analyze_dif, ets_category, mantel_haenszel
from oracles import mantel_haenszel as statsmodels_mh
from oracles import mantel_haenszel_uncorrected

# R `mantelhaen.test` documentation, Penicillin and Rabbits (Cochran 1954; Agresti 1990,
# pp. 231-237): per penicillin level, (immediate cured, immediate died, delayed cured,
# delayed died). The documentation prints p = 0.047 for the classical test.
RABBITS = [(0, 6, 0, 5), (3, 3, 0, 6), (6, 0, 2, 4), (5, 1, 6, 0), (2, 0, 5, 0)]


def _v(value: float | None) -> float:
    assert value is not None
    return value


def test_reproduces_rs_printed_rabbits_p_value() -> None:
    result = mantel_haenszel(RABBITS)
    assert round(result.p_value, 3) == 0.047


def test_rabbits_matches_statsmodels() -> None:
    result = mantel_haenszel(RABBITS)
    alpha, se, chi2, p = statsmodels_mh(RABBITS)
    assert _v(result.odds_ratio) == pytest.approx(alpha, rel=1e-12)
    assert _v(result.log_se) == pytest.approx(se, rel=1e-12)
    assert result.chi2 == pytest.approx(chi2, rel=1e-12)
    assert result.p_value == pytest.approx(p, rel=1e-9)


@pytest.mark.parametrize("seed", range(8))
def test_random_strata_match_statsmodels(seed: int) -> None:
    rng = random.Random(seed)
    strata = [
        (rng.randint(1, 30), rng.randint(1, 30), rng.randint(1, 30), rng.randint(1, 30))
        for _ in range(rng.randint(1, 12))
    ]
    result = mantel_haenszel(strata)
    alpha, se, chi2, p = statsmodels_mh(strata)
    assert _v(result.odds_ratio) == pytest.approx(alpha, rel=1e-12)
    assert _v(result.log_se) == pytest.approx(se, rel=1e-10)
    assert result.chi2 == pytest.approx(chi2, rel=1e-10)
    assert result.p_value == pytest.approx(p, rel=1e-8)


def test_uninformative_strata_are_ignored_and_zero_sums_are_not_estimable() -> None:
    with_noise = [*RABBITS, (1, 0, 0, 0), (0, 0, 3, 2), (4, 1, 0, 0)]
    assert mantel_haenszel(with_noise) == mantel_haenszel(RABBITS)
    one_sided = mantel_haenszel([(3, 0, 2, 2), (5, 0, 1, 3)])  # no reference 0s
    assert one_sided.odds_ratio is None and one_sided.log_se is None
    assert one_sided.chi2 > 0


@pytest.mark.parametrize(
    ("delta", "se", "p", "category"),
    [
        (-0.99, 0.1, 0.001, "A"),
        (-1.2, 0.1, 0.20, "A"),  # large enough but not significant
        (-1.2, 0.1, 0.001, "B"),
        (1.6, 0.5, 0.001, "B"),  # |delta| >= 1.5 but not significantly above 1
        (1.6, 0.3, 0.001, "C"),  # (1.6 - 1) / 0.3 = 2 > 1.645
        (-1.5, 0.2, 0.001, "C"),  # 0.5 / 0.2 = 2.5
        (-1.49, 0.01, 0.001, "B"),
    ],
)
def test_ets_categories(delta: float, se: float, p: float, category: str) -> None:
    assert ets_category(delta, se, p) == category


def _rasch(
    rng: random.Random, n_per_group: int, difficulties: list[float], dif: dict[int, float]
) -> tuple[ItemScoreSet, dict[str, str]]:
    """Two groups with different ability; `dif` makes items harder for the focal group."""
    rows: list[ItemScore] = []
    groups: dict[str, str] = {}
    for group, shift in (("en", 0.0), ("es", -0.4)):
        for index in range(n_per_group):
            subject = f"{group}-{index}"
            groups[subject] = group
            theta = rng.gauss(shift, 1)
            for item, b in enumerate(difficulties):
                extra = dif.get(item, 0.0) if group == "es" else 0.0
                p = 1 / (1 + exp(-(theta - b - extra)))
                rows.append(ItemScore(subject, f"q{item + 1}", "1" if rng.random() < p else "0"))
    return ItemScoreSet("items", tuple(rows), 0), groups


DIFFICULTIES = [-1.5, -1.0, -0.6, -0.3, 0.0, 0.2, 0.5, 0.8, 1.2, 1.6, -0.8, 0.9]


def test_planted_dif_is_found_with_its_sign() -> None:
    rng = random.Random(5)
    data, groups = _rasch(rng, 600, DIFFICULTIES, {4: 1.0})
    result = analyze_dif(data, groups, DifSetup("en", "es"), 0.95)
    planted = result.items[4]
    assert planted.item == "q5"
    assert _v(planted.delta) < -1.5 and planted.favours == "reference"
    assert planted.category in ("B", "C")
    assert planted.p_holm is not None and planted.p_holm < 0.001
    others = [item for i, item in enumerate(result.items) if i != 4]
    assert sum(item.category == "C" for item in others) == 0


def test_no_dif_rejects_at_about_the_nominal_rate() -> None:
    rng = random.Random(9)
    rejections = tests = 0
    for _ in range(40):
        data, groups = _rasch(rng, 150, DIFFICULTIES, {})
        for item in analyze_dif(data, groups, DifSetup("en", "es"), 0.95).items:
            tests += 1
            rejections += item.p_value < 0.05
    assert 0.02 <= rejections / tests <= 0.08


def test_delta_interval_is_on_the_ets_scale() -> None:
    rng = random.Random(2)
    data, groups = _rasch(rng, 200, DIFFICULTIES, {})
    item = analyze_dif(data, groups, DifSetup("en", "es"), 0.9).items[0]
    assert _v(item.delta) == pytest.approx(-2.35 * log(_v(item.odds_ratio)))
    half = 1.6448536269514722 * _v(item.delta_se)
    assert _v(item.delta_lower) == pytest.approx(_v(item.delta) - half)
    assert _v(item.delta_upper) == pytest.approx(_v(item.delta) + half)


def test_counts_and_warnings() -> None:
    rng = random.Random(3)
    data, groups = _rasch(rng, 40, DIFFICULTIES[:6], {})
    groups = {**groups, "en-0": "fr"}
    del groups["en-1"]
    kept = tuple(s for s in data.scores if not (s.subject_id == "en-2" and s.item_id == "q1"))
    result = analyze_dif(ItemScoreSet("items", kept, 0), groups, DifSetup("en", "es"), 0.95)
    assert (result.reference_subjects, result.focal_subjects) == (37, 40)
    assert (result.other_group, result.without_group, result.incomplete) == (1, 1, 1)
    assert any("fewer than 100" in w for w in result.warnings)
    assert any("fewer than 10 items" in n for n in result.notes)


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        (DifSetup("en", "en"), "different groups"),
        (DifSetup("en", "de"), "'de'"),
        (DifSetup("en", "es", ("q1", "q2", "q3", "q4", "q5")), "at least 2 items"),
        (DifSetup("en", "es", ("q9",)), "'q9'"),
    ],
)
def test_refusals(setup: DifSetup, message: str) -> None:
    rng = random.Random(4)
    data, groups = _rasch(rng, 10, DIFFICULTIES[:6], {})
    with pytest.raises(ValueError, match=message):
        analyze_dif(data, groups, setup, 0.95)


def test_non_binary_scores_and_small_groups_are_refused() -> None:
    rng = random.Random(4)
    data, groups = _rasch(rng, 10, DIFFICULTIES[:3], {})
    bad = (*data.scores[1:], ItemScore("en-0", "q1", "2"))
    with pytest.raises(ValueError, match="0 or 1"):
        analyze_dif(ItemScoreSet("items", bad, 0), groups, DifSetup("en", "es"), 0.95)
    small = {s: g for s, g in groups.items() if g == "es" or s in ("en-0", "en-1")}
    with pytest.raises(ValueError, match="at least 5"):
        analyze_dif(data, small, DifSetup("en", "es"), 0.95)
    with pytest.raises(ValueError, match="confidence"):
        analyze_dif(data, groups, DifSetup("en", "es"), 1.0)


def _csv(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_groups_reader_reads_and_tolerates_bom_and_crlf(tmp_path: Path) -> None:
    path = tmp_path / "g.csv"
    path.write_bytes("\ufeffgroup,subject_id\r\nen, s1 \r\n\r\nes,s2\r\n".encode())
    assert CsvSubjectGroupsReader().read(path) == {"s1": "en", "s2": "es"}


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no header"),
        ("subject_id,group,extra\ns1,en,x\n", "exactly the columns"),
        ("subject_id\ns1\n", "exactly the columns"),
        ("subject_id,group\ns1,\n", "line 2: group is blank"),
        ("subject_id,group\n,en\n", "line 2: subject_id is blank"),
        ("subject_id,group\ns1,en\ns1,es\n", "line 3: subject 's1' already has a group on line 2"),
        ("subject_id,group\ns1,en,x\n", "line 2 has 3 fields"),
        ("subject_id,group\n", "no subjects"),
    ],
)
def test_groups_reader_refusals(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        CsvSubjectGroupsReader().read(_csv(tmp_path, "g.csv", text))


def _write_rasch(tmp_path: Path, n: int, dif: dict[int, float]) -> tuple[Path, Path]:
    data, groups = _rasch(random.Random(11), n, DIFFICULTIES, dif)
    scores = ["subject_id,item_id,score"] + [
        f"{s.subject_id},{s.item_id},{s.value}" for s in data.scores
    ]
    rows = ["subject_id,group"] + [f"{s},{g}" for s, g in groups.items()]
    return (
        _csv(tmp_path, "scores.csv", "\n".join(scores) + "\n"),
        _csv(tmp_path, "groups.csv", "\n".join(rows) + "\n"),
    )


def test_cli_writes_report_and_names_flagged_items(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    scores, groups = _write_rasch(tmp_path, 400, {4: 1.2})
    output = tmp_path / "out" / "dif.md"
    code = main(
        [
            "dif",
            "--scores",
            str(scores),
            "--groups",
            str(groups),
            "--reference",
            "en",
            "--focal",
            "es",
            "--output",
            str(output),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "12 items; 400 en and 400 es complete subjects." in out
    assert "q5: ETS C" in out
    report = output.read_text(encoding="utf-8")
    assert "- **q5:** C (large)" in report and "harder for es" in report
    assert "| Item | en share 1 | es share 1 |" in report
    assert "not proof of bias" in report


def test_cli_refusals_exit_2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    scores, groups = _write_rasch(tmp_path, 20, {})
    code = main(
        [
            "dif",
            "--scores",
            str(scores),
            "--groups",
            str(groups),
            "--reference",
            "en",
            "--focal",
            "fr",
            "--output",
            str(tmp_path / "x.md"),
        ]
    )
    assert code == 2
    assert "'fr'" in capsys.readouterr().err
    assert not (tmp_path / "x.md").exists()


def test_report_escapes_names_and_handles_no_flags() -> None:
    data, groups = _rasch(random.Random(6), 30, DIFFICULTIES[:4], {})
    groups = {s: ("a|b" if g == "en" else "<c>") for s, g in groups.items()}
    result = analyze_dif(data, groups, DifSetup("a|b", "<c>"), 0.95)
    report = MarkdownDifReportWriter().render(result)
    assert "a\\|b" in report and "&lt;c&gt;" in report
    assert "a|b" not in report.replace("a\\|b", "")
    assert all(i.category == "A" for i in result.items)
    assert "No item shows moderate or large DIF" in report


def test_no_continuity_correction_when_the_difference_is_under_a_half() -> None:
    # R's mantelhaen.test applies the 0.5 correction only when |O - E| >= 0.5.
    strata = [(2, 1, 2, 2), (1, 1, 1, 1)]  # O - E = 2 - 12/7 = 2/7
    result = mantel_haenszel(strata)
    assert result.chi2 == pytest.approx(mantel_haenszel_uncorrected(strata), rel=1e-12)
    assert result.chi2 > 0


def test_informative_strata_need_both_a_one_and_a_zero() -> None:
    # Totals 0 and 4 are all 0s or all 1s: no information.
    assert mantel_haenszel([(0, 3, 0, 2), (2, 1, 1, 2), (3, 0, 2, 0)]).informative_strata == 1
    data, groups = _rasch(random.Random(8), 200, DIFFICULTIES[:4], {})
    result = analyze_dif(data, groups, DifSetup("en", "es"), 0.95)
    assert all(item.informative_strata <= 3 for item in result.items)
    assert any("Fewer than 5 informative score levels" in w for w in result.warnings)


def _always_passing_focal(item: int = 2) -> tuple[ItemScoreSet, dict[str, str]]:
    data, groups = _rasch(random.Random(13), 200, DIFFICULTIES, {})
    rows = tuple(
        ItemScore(s.subject_id, s.item_id, "1")
        if groups[s.subject_id] == "es" and s.item_id == f"q{item + 1}"
        else s
        for s in data.scores
    )
    return ItemScoreSet("items", rows, 0), groups


def test_significant_items_that_cannot_be_estimated_are_shown_with_direction(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data, groups = _always_passing_focal()
    result = analyze_dif(data, groups, DifSetup("en", "es"), 0.95)
    item = result.items[2]
    assert item.category is None and item.favours == "focal" and item.p_value < 1e-10
    report = MarkdownDifReportWriter().render(result)
    assert "- **q3:** not estimable, easier for es" in report
    scores = ["subject_id,item_id,score"] + [
        f"{s.subject_id},{s.item_id},{s.value}" for s in data.scores
    ]
    rows = ["subject_id,group"] + [f"{s},{g}" for s, g in groups.items()]
    code = main(
        [
            "dif",
            "--scores",
            str(_csv(tmp_path, "s.csv", "\n".join(scores))),
            "--groups",
            str(_csv(tmp_path, "g.csv", "\n".join(rows))),
            "--reference",
            "en",
            "--focal",
            "es",
            "--output",
            str(tmp_path / "r.md"),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "q3: not estimable (easier for es" in out
    assert "not proof of bias" in out


def test_uniform_dif_limit_is_noted() -> None:
    data, groups = _rasch(random.Random(1), 30, DIFFICULTIES, {})
    notes = analyze_dif(data, groups, DifSetup("en", "es"), 0.95).notes
    assert any("reverses with ability" in note for note in notes)


@pytest.mark.parametrize("spelling", ["1.00", "+1", "1e0", "01", " 1 "])
def test_binary_scores_accept_any_plain_spelling(spelling: str) -> None:
    data, groups = _rasch(random.Random(4), 10, DIFFICULTIES[:3], {})
    rows = tuple(
        ItemScore(s.subject_id, s.item_id, spelling if s.value == "1" else s.value)
        for s in data.scores
    )
    reference = analyze_dif(data, groups, DifSetup("en", "es"), 0.95)
    respelled = analyze_dif(ItemScoreSet("items", rows, 0), groups, DifSetup("en", "es"), 0.95)
    assert respelled == reference


def test_group_members_without_scores_are_counted() -> None:
    data, groups = _rasch(random.Random(4), 10, DIFFICULTIES[:3], {})
    ghosts = {f"ghost-{i}": "es" for i in range(7)} | {"other-ghost": "fr"}
    result = analyze_dif(data, {**groups, **ghosts}, DifSetup("en", "es"), 0.95)
    assert result.without_scores == 7
    report = MarkdownDifReportWriter().render(result)
    assert "7 in either group with no scores at all" in report
