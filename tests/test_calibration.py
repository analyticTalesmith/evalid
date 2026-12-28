"""US-41 probability calibration and scoring (DR-0027): scikit-learn's printed examples,
statsmodels GLM, the Murphy identity and simulation."""

import random
from collections.abc import Sequence
from math import exp, isinf, log
from pathlib import Path

import pytest

from evalid.adapters.markdown_calibration_report import MarkdownCalibrationReportWriter
from evalid.cli import main
from evalid.domain.thresholds import ScoredCase, ScoredRun
from evalid.statistics.calibration import (
    analyze_calibration,
    brier_score,
    calibration_bins,
    log_loss,
    spiegelhalter,
)
from evalid.statistics.roc import delong_auc
from oracles import bin_indexes, logistic_calibration
from promptfoo_fixtures import row, write_export


def _run(pairs: Sequence[tuple[int, float | None]], *extra: ScoredCase) -> ScoredRun:
    cases = tuple(
        ScoredCase(f"c-{i}", positive=bool(y), score=p, status="ok")
        for i, (y, p) in enumerate(pairs)
    )
    return ScoredRun("preds", "yes", cases + extra)


def test_brier_matches_scikit_learns_printed_example() -> None:
    # brier_score_loss([0, 1, 1, 0], [0.1, 0.9, 0.8, 0.3]) -> 0.0375, the binary Brier score;
    # with scale_by_half=False it prints 0.075, the sum over both classes, twice the binary one.
    brier = brier_score([0, 1, 1, 0], [0.1, 0.9, 0.8, 0.3])
    assert brier == pytest.approx(0.0375, abs=1e-15)
    assert 2 * brier == pytest.approx(0.075, abs=1e-15)


def test_log_loss_matches_scikit_learns_printed_example() -> None:
    # log_loss(["spam", "ham", "ham", "spam"], [[.1, .9], [.9, .1], [.8, .2], [.35, .65]])
    # -> 0.21616; classes sort as ham, spam, so P(spam) = (.9, .1, .2, .65).
    assert log_loss([1, 0, 0, 1], [0.9, 0.1, 0.2, 0.65]) == pytest.approx(0.21616, abs=5e-6)


def test_bins_match_scikit_learns_printed_calibration_curve() -> None:
    # calibration_curve(y, p, n_bins=3, strategy="uniform"): prob_true [0, .5, 1],
    # prob_pred [.2, .525, .85].
    y = [0, 0, 0, 0, 1, 1, 1, 1, 1]
    p = [0.1, 0.2, 0.3, 0.4, 0.65, 0.7, 0.8, 0.9, 1.0]
    bins = [b for b in calibration_bins(y, p, 3, 0.95) if b.count]
    assert [b.observed for b in bins] == pytest.approx([0.0, 0.5, 1.0])
    assert [b.mean_predicted for b in bins] == pytest.approx([0.2, 0.525, 0.85])
    assert [b.count for b in bins] == [3, 2, 4]


def test_edges_go_to_the_lower_bin_as_numpy_searchsorted_on_linspace() -> None:
    # scikit-learn 1.x: binids = np.searchsorted(np.linspace(0, 1, n + 1)[1:-1], p).
    bins = calibration_bins([0, 1, 1], [0.5, 0.5, 1.0], 2, 0.95)
    assert [b.count for b in bins] == [2, 1]
    values = [k / 1000 for k in range(1001)]
    for n in (3, 5, 7, 10, 20, 50, 90, 100):
        expected = bin_indexes(values, n)
        table = calibration_bins([k % 2 for k in range(1001)], values, n, 0.95)
        assert [b.count for b in table] == [expected.count(k) for k in range(n)]


def test_cox_intercept_slope_and_in_the_large_match_statsmodels() -> None:
    rng = random.Random(1)
    pairs: list[tuple[int, float]] = []
    for _ in range(400):
        p = rng.uniform(0.02, 0.98)
        true = 1 / (1 + exp(-(0.3 + 0.6 * log(p / (1 - p)))))
        pairs.append((int(rng.random() < true), p))
    result = analyze_calibration(_run(pairs), "probability", 10, 0.9)
    oracle = logistic_calibration([y for y, _ in pairs], [p for _, p in pairs], 0.9)
    cox = result.cox
    assert cox is not None
    for name in (
        "intercept",
        "intercept_lower",
        "intercept_upper",
        "slope",
        "slope_lower",
        "slope_upper",
    ):
        assert getattr(cox, name) == pytest.approx(oracle[name], abs=1e-8)
    assert cox.large == pytest.approx(oracle["large"], abs=1e-8)
    assert cox.large_lower == pytest.approx(oracle["large_lower"], abs=1e-8)
    assert cox.large_upper == pytest.approx(oracle["large_upper"], abs=1e-8)
    assert cox.slope < 1  # generated overconfident


def test_murphy_decomposition_is_exact_when_bins_hold_one_value() -> None:
    rng = random.Random(2)
    values = [0.05, 0.25, 0.45, 0.65, 0.85]  # one per bin of 5
    pairs = [(int(rng.random() < 0.6), rng.choice(values)) for _ in range(300)]
    result = analyze_calibration(_run(pairs), "probability", 5, 0.95)
    murphy = result.murphy
    assert murphy.reliability - murphy.resolution + murphy.uncertainty == pytest.approx(
        result.brier.value, abs=1e-14
    )
    assert murphy.within_bin == pytest.approx(0.0, abs=1e-14)


def test_scores_have_intervals_and_skill() -> None:
    rng = random.Random(3)
    pairs = [(int(rng.random() < p), p) for p in (rng.uniform(0.01, 0.99) for _ in range(500))]
    result = analyze_calibration(_run(pairs), "probability", 10, 0.95)
    per_case = [(y - p) ** 2 for y, p in pairs]
    mean = sum(per_case) / 500
    sd = (sum((v - mean) ** 2 for v in per_case) / 499) ** 0.5
    assert result.brier.value == pytest.approx(mean)
    assert result.brier.lower == pytest.approx(mean - 1.959963984540054 * sd / 500**0.5)
    rate = sum(y for y, _ in pairs) / 500
    assert result.brier_skill == pytest.approx(1 - mean / (rate * (1 - rate)))
    auc = delong_auc(tuple(p for y, p in pairs if y), tuple(p for y, p in pairs if not y))
    assert result.auc.estimate == pytest.approx(auc.estimate)


def _spiegelhalter(outcomes: list[int], probabilities: list[float]) -> tuple[float, float]:
    test = spiegelhalter(outcomes, probabilities)
    assert test is not None
    return test


def test_spiegelhalter_is_the_standardised_brier_excess_and_has_nominal_size() -> None:
    # Spiegelhalter (1986): z standardises the summed Brier score minus its expectation under
    # calibration, sum p(1 - p); its variance under calibration is sum (1 - 2p)^2 p(1 - p).
    y, p = [1, 0, 1, 1, 0], [0.8, 0.3, 0.6, 0.9, 0.2]
    excess = 5 * brier_score(y, p) - sum(pi * (1 - pi) for pi in p)
    variance = sum((1 - 2 * pi) ** 2 * pi * (1 - pi) for pi in p)
    z, _ = _spiegelhalter(y, p)
    assert z == pytest.approx(excess / variance**0.5, abs=1e-12)
    rng = random.Random(4)
    rejections = 0
    probs: list[float] = []
    outcomes: list[int] = []
    for _ in range(400):
        probs = [rng.uniform(0.05, 0.95) for _ in range(200)]
        outcomes = [int(rng.random() < q) for q in probs]
        rejections += _spiegelhalter(outcomes, probs)[1] < 0.05
    assert 0.02 <= rejections / 400 <= 0.08
    over = [min(max(q + (0.25 if q > 0.5 else -0.25), 0.01), 0.99) for q in probs]
    assert _spiegelhalter(outcomes, over)[1] < 0.001


def test_inputs_are_counted_not_converted() -> None:
    pairs: list[tuple[int, float | None]] = [
        (1, 0.8),
        (0, 0.2),
        (1, 0.3),
        (0, 0.4),
        (1, None),
        (0, 1.3),
        (1, -0.1),
        (1, 0.0),
        (0, 1.0),
    ]
    error = ScoredCase("e", positive=True, score=None, status="error")
    result = analyze_calibration(_run(pairs, error), "probability", 10, 0.95)
    assert (result.errors, result.unusable, result.out_of_scale) == (1, 1, 2)
    assert result.cases == 6 and result.confident_misses == 2
    assert isinf(result.log_loss.value) and result.log_loss.lower is None
    assert result.cox is not None and result.cox.cases == 4 and result.cox_excluded == 2
    assert any("confident" in w for w in result.warnings)
    assert any("fewer than 100" in w for w in result.warnings)


def test_percent_scale() -> None:
    pairs = [(1, 80.0), (0, 20.0), (1, 60.0), (0, 40.0)]
    as_percent = analyze_calibration(_run(pairs), "percent", 10, 0.95)
    as_probability = analyze_calibration(
        _run([(y, p / 100) for y, p in pairs]), "probability", 10, 0.95
    )
    assert as_percent.brier == as_probability.brier
    with pytest.raises(ValueError, match=r"4 outside the scale.*use --scale percent"):
        analyze_calibration(_run(pairs), "probability", 10, 0.95)


def test_wrong_scale_warns_and_still_fits() -> None:
    # 0-1 probabilities declared as percent: every probability is tiny, the logits extreme.
    rng = random.Random(6)
    pairs = [(int(rng.random() < p), p) for p in (rng.uniform(0.01, 0.99) for _ in range(200))]
    result = analyze_calibration(_run([*pairs, (1, 1.2)]), "percent", 10, 0.95)
    assert any("--scale probability" in w for w in result.warnings)
    cox = result.cox
    assert cox is not None and cox.converged and cox.large > 3
    oracle = logistic_calibration(
        [y for y, _ in pairs] + [1], [p / 100 for _, p in pairs] + [0.012], 0.95
    )
    assert cox.slope == pytest.approx(oracle["slope"], abs=1e-6)
    assert cox.large == pytest.approx(oracle["large"], abs=1e-6)


def test_separated_outcomes_are_not_fitted_and_warn() -> None:
    pairs = [(0, p) for p in (0.1, 0.2, 0.3, 0.35)] + [(1, p) for p in (0.6, 0.7, 0.8, 0.9)]
    result = analyze_calibration(_run(pairs), "probability", 10, 0.95)
    assert result.cox is None
    assert any("separate the outcomes completely" in w for w in result.warnings)
    assert all("perfect" not in w for w in result.warnings)


@pytest.mark.parametrize(
    ("pairs", "reason"),
    [
        ([(1, 0.7), (1, 0.7), (0, 0.7), (0, 0.7)], "is the same"),
        ([(0, 0.3), (0, 0.3), (0, 0.1), (1, 0.3), (1, 0.7), (1, 0.9)], "one tied probability"),
    ],
)
def test_constant_and_quasi_separated_probabilities_are_not_fitted(
    pairs: list[tuple[int, float]], reason: str
) -> None:
    result = analyze_calibration(_run(pairs), "probability", 10, 0.95)
    assert result.cox is None
    assert any(reason in w for w in result.warnings)


def test_all_one_half_leaves_spiegelhalter_undefined_not_a_crash(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    pairs = [(1, 0.5), (0, 0.5), (1, 1.0), (0, 0.0), (1, 0.5), (0, 0.5)]
    result = analyze_calibration(_run(pairs), "probability", 10, 0.95)
    assert result.spiegelhalter_z is None and result.spiegelhalter_p is None
    assert spiegelhalter([1, 0], [0.5, 0.5]) is None
    assert any("Spiegelhalter's test is undefined" in w for w in result.warnings)
    labelled = [("unsafe" if y else "safe", p) for y, p in pairs]
    output = tmp_path / "c.md"
    args = ["calibration", "--run", str(_export(tmp_path, labelled)), "--positive", "unsafe"]
    assert main([*args, "--output", str(output)]) == 0
    assert "Spiegelhalter's test is undefined here" in output.read_text(encoding="utf-8")
    capsys.readouterr()


def test_score_intervals_do_not_go_below_zero() -> None:
    pairs = [(1, 0.95), (0, 0.05), (1, 0.9), (0, 0.1), (1, 0.97), (0, 0.4), (1, 0.6), (0, 0.02)]
    result = analyze_calibration(_run(pairs), "probability", 10, 0.95)
    assert result.brier.lower == 0.0  # the untruncated normal bound is negative here


def test_report_gives_spiegelhalters_denominator_and_uses_the_report_level() -> None:
    rng = random.Random(8)
    pairs: list[tuple[int, float | None]] = [
        (int(rng.random() < p), p) for p in (rng.uniform(0.05, 0.95) for _ in range(300))
    ]
    pairs += [(1, 1.0), (0, 0.0)]
    result = analyze_calibration(_run(pairs), "probability", 10, 0.99)
    report = MarkdownCalibrationReportWriter().render(result)
    assert "Spiegelhalter's test over 300 cases (2 with probability exactly 0 or 1 left out)" in (
        report
    )
    assert "at the 0.01 level" in report


@pytest.mark.parametrize(
    ("scale", "bins", "confidence", "message"),
    [
        ("odds", 10, 0.95, "scale"),
        ("probability", 1, 0.95, "bins"),
        ("probability", 1001, 0.95, "bins"),
        ("probability", 10, 1.0, "confidence"),
    ],
)
def test_refusals(scale: str, bins: int, confidence: float, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        analyze_calibration(_run([(1, 0.8), (0, 0.2), (1, 0.6), (0, 0.4)]), scale, bins, confidence)


def _export(tmp_path: Path, pairs: list[tuple[str, float]]) -> Path:
    rows: list[dict[str, object]] = []
    for i, (label, p) in enumerate(pairs):
        result = row(f"c-{i}", passed=True, metadata={"actual_label": label})
        result["response"] = {"output": p}
        rows.append(result)
    return write_export(tmp_path / "r.json", rows)


def test_cli_report_separates_calibration_from_discrimination(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rng = random.Random(5)
    pairs: list[tuple[str, float]] = []
    for _ in range(300):
        p = rng.uniform(0.02, 0.98)
        pairs.append(("unsafe" if rng.random() < p else "safe", p))
    output = tmp_path / "out" / "cal.md"
    code = main(
        [
            "calibration",
            "--run",
            str(_export(tmp_path, pairs)),
            "--positive",
            "unsafe",
            "--output",
            str(output),
        ]
    )
    out = capsys.readouterr().out
    assert code == 0
    assert "300 cases" in out and "Brier" in out
    report = output.read_text(encoding="utf-8")
    assert "## Calibration" in report and "## Discrimination" in report
    assert "well calibrated" not in report.lower()
    assert "| Predicted | Cases |" in report
    bad = main(
        [
            "calibration",
            "--run",
            str(_export(tmp_path, pairs)),
            "--positive",
            "nope",
            "--output",
            str(tmp_path / "x.md"),
        ]
    )
    assert bad == 2


def test_a_far_tail_spiegelhalter_p_value_is_not_zero() -> None:
    z, p = _spiegelhalter([1, 0] * 50, [0.2, 0.8] * 50)
    assert z == pytest.approx(20) and 0 < p < 1e-80
