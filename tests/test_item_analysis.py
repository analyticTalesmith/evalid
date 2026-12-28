"""DR-0022 item analysis: pingouin's printed alpha, ICC identities, SciPy, KR-20."""

import random

import pytest

from evalid.domain.item_analysis import ItemScore, ItemScoreSet, ItemSetup
from evalid.statistics.item_analysis import (
    analyze_items,
    cronbach_alpha,
    feldt_interval,
    item_total_correlation,
)
from evalid.statistics.reliability import icc_table
from oracles import corrected_item_total

# pingouin's `cronbach_alpha` dataset (15 subjects x 10 items, item-major in the CSV),
# from src/pingouin/datasets/cronbach_alpha.csv; the docstring prints
# (0.5917188485995826, array([0.195, 0.84 ])).
PINGOUIN_ITEMS = {
    "Q1": [3, 5, 7, 2, 6, 1, 4, 2, 6, 5, 4, 4, 5, 6, 4],
    "Q2": [2, 4, 3, 4, 5, 2, 3, 4, 5, 4, 3, 2, 5, 5, 3],
    "Q3": [4, 6, 5, 3, 6, 3, 5, 4, 5, 6, 5, 3, 6, 5, 5],
    "Q4": [1, 3, 5, 3, 5, 4, 3, 3, 5, 4, 2, 2, 2, 4, 5],
    "Q5": [4, 5, 6, 2, 4, 2, 5, 7, 1, 3, 5, 5, 3, 2, 3],
    "Q6": [5, 1, 4, 2, 4, 5, 2, 2, 6, 5, 3, 3, 3, 2, 1],
    "Q7": [1, 2, 3, 2, 4, 2, 1, 2, 5, 3, 2, 4, 2, 1, 3],
    "Q8": [4, 5, 3, 6, 6, 3, 2, 4, 2, 1, 3, 2, 4, 4, 2],
    "Q9": [3, 5, 6, 6, 7, 5, 4, 6, 3, 7, 4, 3, 4, 6, 3],
    "Q10": [2, 5, 5, 3, 5, 2, 3, 5, 2, 2, 1, 4, 5, 5, 4],
}
MATRIX = [[float(PINGOUIN_ITEMS[item][s]) for item in PINGOUIN_ITEMS] for s in range(15)]


def _v(value: float | None) -> float:
    assert value is not None
    return value


def _scores(matrix: list[list[float]], label: str = "items") -> ItemScoreSet:
    rows = [
        ItemScore(f"s{i}", f"Q{j + 1}", f"{value:g}")
        for i, row in enumerate(matrix)
        for j, value in enumerate(row)
    ]
    return ItemScoreSet(label, tuple(rows), 0)


def test_reproduces_pingouins_printed_alpha_and_interval() -> None:
    alpha = cronbach_alpha(MATRIX)
    assert alpha == pytest.approx(0.5917188485995826, rel=1e-12)
    lower, upper = feldt_interval(alpha, 15, 10, 0.95)
    assert round(lower, 3) == 0.195
    assert round(upper, 3) == 0.84


def test_alpha_and_alpha_if_deleted_are_the_icc_ck() -> None:
    result = analyze_items(_scores(MATRIX), ItemSetup(), 0.95)
    table = icc_table(MATRIX, 0.95)
    assert result.alpha == pytest.approx(_v(table["ICC(C,k)"].estimate), abs=1e-12)
    assert result.alpha_lower == pytest.approx(_v(table["ICC(C,k)"].lower), abs=1e-9)
    assert result.alpha_upper == pytest.approx(_v(table["ICC(C,k)"].upper), abs=1e-9)
    for index, item in enumerate(result.items):
        reduced = [[v for j, v in enumerate(row) if j != index] for row in MATRIX]
        expected = _v(icc_table(reduced, 0.95)["ICC(C,k)"].estimate)
        assert item.alpha_if_deleted == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("confidence", [0.9, 0.95])
def test_item_total_correlations_match_scipy(confidence: float) -> None:
    for index in range(10):
        r, lower, upper = item_total_correlation(MATRIX, index, confidence)
        expected = corrected_item_total(MATRIX, index, confidence)
        assert (r, lower, upper) == pytest.approx(expected, rel=1e-9)


def test_binary_items_alpha_is_kr20() -> None:
    rng = random.Random(4)
    ability = [rng.gauss(0, 1) for _ in range(60)]
    matrix = [[float(a + rng.gauss(0, 1) > d) for d in (-1, -0.5, 0, 0.5, 1)] for a in ability]
    k, n = 5, 60
    p = [sum(row[j] for row in matrix) / n for j in range(k)]
    totals = [sum(row) for row in matrix]
    mean = sum(totals) / n
    variance = sum((t - mean) ** 2 for t in totals) / n  # KR-20 uses population variances
    kr20 = k / (k - 1) * (1 - sum(q * (1 - q) for q in p) / variance)
    assert cronbach_alpha(matrix) == pytest.approx(kr20, abs=1e-12)
    result = analyze_items(_scores(matrix), ItemSetup(), 0.95)
    assert all(item.binary for item in result.items)


def test_report_values_for_pingouin_items() -> None:
    result = analyze_items(_scores(MATRIX), ItemSetup(), 0.95)
    assert (result.subjects, len(result.items)) == (15, 10)
    first = result.items[0]
    assert first.item == "Q1"
    assert first.mean == pytest.approx(sum(PINGOUIN_ITEMS["Q1"]) / 15)
    assert any("fewer than 30" in warning for warning in result.warnings)
    negative = [item.item for item in result.items if "negative" in item.flags]
    raises = [item.item for item in result.items if "raises alpha" in item.flags]
    for item in result.items:
        assert ("negative" in item.flags) == (_v(item.item_total) < 0)
        assert ("raises alpha" in item.flags) == (_v(item.alpha_if_deleted) > result.alpha)
    assert negative and raises


def test_flags_for_ceiling_and_constant_items() -> None:
    rng = random.Random(7)
    matrix: list[list[float]] = []
    for _ in range(100):
        a = rng.gauss(0, 1)
        matrix.append([a + rng.gauss(0, 0.5), a + rng.gauss(0, 0.5), a + rng.gauss(0, 0.5), 3.0])
    for row, value in zip(matrix, [1.0] * 99 + [0.0], strict=True):
        row.append(value)
    result = analyze_items(_scores(matrix), ItemSetup(), 0.95)
    constant, ceiling = result.items[3], result.items[4]
    assert "zero variance" in constant.flags
    assert constant.item_total is None and constant.lower is None
    assert ceiling.binary and "near ceiling" in ceiling.flags
    assert all(item.flags == () for item in result.items[:3])


def test_incomplete_subjects_and_excluded_items() -> None:
    data = _scores(MATRIX)
    kept = tuple(s for s in data.scores if not (s.subject_id == "s0" and s.item_id == "Q3"))
    result = analyze_items(ItemScoreSet("items", kept, 2), ItemSetup(), 0.95)
    assert (result.subjects, result.dropped_subjects, result.blank_scores) == (14, 1, 2)
    excluded = analyze_items(ItemScoreSet("items", kept, 2), ItemSetup(("Q3",)), 0.95)
    assert excluded.subjects == 15 and [i.item for i in excluded.items][2] == "Q4"
    reduced = [[v for j, v in enumerate(row) if j != 2] for row in MATRIX]
    assert excluded.alpha == pytest.approx(cronbach_alpha(reduced))


@pytest.mark.parametrize(
    ("rows", "message"),
    [
        ([("a", "Q1", "1"), ("b", "Q1", "2"), ("c", "Q1", "3")], "1 item left; .* at least 2"),
        (
            [("a", "Q1", "1"), ("a", "Q2", "2"), ("b", "Q1", "2"), ("b", "Q2", "1")],
            "Only 2 subjects have .* at least 3",
        ),
        (
            [(s, "Q1", str(i)) for i, s in enumerate("abcd")] + [("a", "Q2", "1")],
            "Only 1 subject has .* least-scored items are 'Q2'.*--exclude-item",
        ),
        # Equal totals from decimals that do not add up to equal floats: 0.7 + 0.1 != 0.8.
        (
            [
                ("a", "Q1", "0.7"),
                ("a", "Q2", "0.1"),
                ("b", "Q1", "0.1"),
                ("b", "Q2", "0.7"),
                ("c", "Q1", "0.4"),
                ("c", "Q2", "0.4"),
                ("d", "Q1", "0.5"),
                ("d", "Q2", "0.3"),
            ],
            "no variance",
        ),
        ([(s, q, "2") for s in "abcd" for q in ("Q1", "Q2")], "no variance"),
        ([("a", "Q1", "x"), ("a", "Q2", "1")], "'x'"),
    ],
)
def test_refusals(rows: list[tuple[str, str, str]], message: str) -> None:
    data = ItemScoreSet("s", tuple(ItemScore(*row) for row in rows), 0)
    with pytest.raises(ValueError, match=message):
        analyze_items(data, ItemSetup(), 0.95)


def test_bad_confidence_and_unknown_excluded_item() -> None:
    with pytest.raises(ValueError, match="confidence"):
        analyze_items(_scores(MATRIX), ItemSetup(), 1)
    with pytest.raises(ValueError, match="'Q99'"):
        analyze_items(_scores(MATRIX), ItemSetup(("Q99",)), 0.95)


def test_feldt_interval_covers_in_simulation() -> None:
    rng = random.Random(12)
    k, n = 6, 40
    # Parallel items: true score variance 1, error variance 1 -> alpha = k/(k+1).
    true_alpha = k / (k + 1)
    covered = 0
    replicates = 400
    for _ in range(replicates):
        matrix: list[list[float]] = []
        for _ in range(n):
            t = rng.gauss(0, 1)
            matrix.append([t + rng.gauss(0, 1) for _ in range(k)])
        lower, upper = feldt_interval(cronbach_alpha(matrix), n, k, 0.95)
        covered += lower <= true_alpha <= upper
    assert 0.92 <= covered / replicates <= 0.98


def test_excluding_down_to_one_item_says_so() -> None:
    data = ItemScoreSet(
        "s", tuple(ItemScore(s, q, str(i)) for i, s in enumerate("abc") for q in ("x", "y")), 0
    )
    with pytest.raises(ValueError, match="1 item left after --exclude-item"):
        analyze_items(data, ItemSetup(("y",)), 0.95)


@pytest.mark.parametrize("count", [3, 6, 12, 41])
def test_constant_decimal_item_is_flagged_zero_variance(count: int) -> None:
    rng = random.Random(count)
    matrix: list[list[float]] = []
    for _ in range(count):
        a = rng.gauss(0, 1)
        matrix.append([round(a + rng.gauss(0, 0.3), 2), round(a + rng.gauss(0, 0.3), 2), 0.1])
    rows = [
        ItemScore(f"s{i}", f"Q{j + 1}", repr(value))
        for i, row in enumerate(matrix)
        for j, value in enumerate(row)
    ]
    result = analyze_items(ItemScoreSet("items", tuple(rows), 0), ItemSetup(), 0.95)
    constant = result.items[2]
    assert constant.flags[0] == "zero variance" and "weak" not in constant.flags
    assert constant.item_total is None and constant.sd == 0


def test_negative_alpha_gets_a_note() -> None:
    matrix = [[float(i), float(10 - i), float((i * 7) % 5)] for i in range(10)]
    result = analyze_items(_scores(matrix), ItemSetup(), 0.95)
    assert result.alpha < 0
    assert result.alpha_lower < result.alpha < result.alpha_upper
    assert any(note.startswith("α is negative") for note in result.notes)
    assert any("negative" in item.flags for item in result.items)


def test_weak_and_near_floor_flags_and_the_dropped_warning() -> None:
    rng = random.Random(3)
    rows: list[ItemScore] = []
    for i in range(100):
        a = rng.gauss(0, 1)
        values = [a + rng.gauss(0, 0.5) for _ in range(3)]
        values.append(a * 0.15 + rng.gauss(0, 1))  # weak
        values.append(1.0 if i == 0 else 0.0)  # near floor
        rows += [ItemScore(f"s{i}", f"Q{j + 1}", f"{v:.6f}") for j, v in enumerate(values)]
    rows = [
        r
        for r in rows
        if not (r.subject_id in {f"s{i}" for i in range(90, 100)} and r.item_id == "Q1")
    ]
    result = analyze_items(ItemScoreSet("items", tuple(rows), 0), ItemSetup(), 0.95)
    weak, floor = result.items[3], result.items[4]
    assert "weak" in weak.flags and _v(weak.item_total) > 0
    assert floor.binary and "near floor" in floor.flags
    assert result.dropped_subjects == 10
    assert not any("dropped" in w for w in result.warnings)  # exactly 10% is not over
    fewer = tuple(r for r in rows if not (r.subject_id == "s89" and r.item_id == "Q2"))
    again = analyze_items(ItemScoreSet("items", fewer, 0), ItemSetup(), 0.95)
    assert any("11 of 100 subjects (11.0%)" in w for w in again.warnings)


def test_item_total_correlation_edge_branches() -> None:
    three = [[1.0, 2.0, 4.0], [2.0, 1.0, 3.0], [3.0, 5.0, 1.0]]
    r, lower, upper = item_total_correlation(three, 0, 0.95)
    assert r is not None and lower is None and upper is None
    perfect = [[float(i), float(i), float(2 * i)] for i in range(6)]
    assert item_total_correlation(perfect, 0, 0.95) == (1.0, 1.0, 1.0)
