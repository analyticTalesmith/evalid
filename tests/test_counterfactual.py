"""US-42: counterfactual pairs analysed variant by variant against a declared reference."""

import pytest

from evalid.domain.evaluation import ResultStatus
from evalid.domain.fairness import CounterfactualRun, VariantCase
from evalid.statistics.counterfactual import analyze_counterfactual
from oracles import exact_mcnemar_p_value, holm_adjusted, newcombe_method_10, wilson_bounds


def _run(outcomes: dict[str, list[ResultStatus]], attribute: str = "name") -> CounterfactualRun:
    cases = tuple(
        VariantCase(base_case_id=f"base-{index:03d}", variant=variant, status=status)
        for variant, statuses in outcomes.items()
        for index, status in enumerate(statuses)
    )
    return CounterfactualRun(label="fairness", attribute=attribute, cases=cases)


def _statuses(pattern: list[bool]) -> list[ResultStatus]:
    return ["pass" if passed else "fail" for passed in pattern]


# 60 bases. Reference vs "b": 30 both pass, 12 reference only, 3 variant only, 15 neither.
REFERENCE = [True] * 30 + [True] * 12 + [False] * 3 + [False] * 15
VARIANT_B = [True] * 30 + [False] * 12 + [True] * 3 + [False] * 15
VARIANT_C = list(REFERENCE)  # identical outcomes
VARIANT_D = [True] * 30 + [False] * 6 + [True] * 6 + [True] * 6 + [False] * 12  # 6 each way


def test_counts_intervals_and_tests_match_reference_implementations() -> None:
    result = analyze_counterfactual(
        _run({"a": _statuses(REFERENCE), "b": _statuses(VARIANT_B)}), reference="a"
    )

    (variant,) = result.variants
    assert variant.variant == "b"
    assert variant.pairs == 60
    assert (variant.both_pass, variant.reference_only_pass) == (30, 12)
    assert (variant.variant_only_pass, variant.neither_pass) == (3, 15)
    assert variant.flip_rate.successes == 15
    lower, upper = wilson_bounds(15, 60, 0.95)
    assert (variant.flip_rate.lower, variant.flip_rate.upper) == pytest.approx(
        (lower, upper), abs=1e-9
    )
    low, high = newcombe_method_10(30, 3, 12, 15, 0.95)
    assert (variant.difference.lower, variant.difference.upper) == pytest.approx(
        (low, high), abs=1e-12
    )
    assert variant.difference.estimate == pytest.approx((33 - 42) / 60)
    assert variant.mcnemar.p_value == pytest.approx(
        exact_mcnemar_p_value([[30, 12], [3, 15]]), abs=1e-9
    )


def test_p_values_are_holm_adjusted_across_the_variants() -> None:
    result = analyze_counterfactual(
        _run(
            {
                "a": _statuses(REFERENCE),
                "b": _statuses(VARIANT_B),
                "c": _statuses(VARIANT_C),
                "d": _statuses(VARIANT_D),
            }
        ),
        reference="a",
    )

    raw = [variant.mcnemar.p_value for variant in result.variants]
    expected = holm_adjusted(raw)
    assert [variant.adjusted_p_value for variant in result.variants] == pytest.approx(expected)
    assert result.adjustment == "Holm"


def test_a_detected_difference_names_its_direction() -> None:
    result = analyze_counterfactual(
        _run({"a": _statuses(REFERENCE), "b": _statuses(VARIANT_B)}), reference="a"
    )

    assert "fails more often" in result.variants[0].explanation


def test_a_null_result_never_claims_fairness_and_gives_the_largest_consistent_flip_rate() -> None:
    result = analyze_counterfactual(
        _run({"a": _statuses(REFERENCE), "c": _statuses(VARIANT_C)}), reference="a"
    )

    explanation = result.variants[0].explanation
    assert "not detected" in explanation
    assert "not evidence" in explanation
    assert f"{result.variants[0].flip_rate.upper:.1%}" in explanation
    assert "is fair" not in explanation.lower()


def test_balanced_flips_are_called_out_even_when_the_net_difference_is_zero() -> None:
    result = analyze_counterfactual(
        _run({"a": _statuses(REFERENCE), "d": _statuses(VARIANT_D)}), reference="a"
    )

    variant = result.variants[0]
    assert variant.difference.estimate == pytest.approx(0.0)
    assert variant.flip_rate.successes == 12
    assert "both directions" in variant.explanation


@pytest.mark.parametrize(
    ("variant", "margin", "verdict"),
    [
        (VARIANT_C, 0.20, "within_margin"),
        (VARIANT_B, 0.02, "beyond_margin"),
        (VARIANT_B, 0.10, "inconclusive"),
    ],
)
def test_declared_margin_gives_an_equivalence_style_verdict(
    variant: list[bool], margin: float, verdict: str
) -> None:
    result = analyze_counterfactual(
        _run({"a": _statuses(REFERENCE), "v": _statuses(variant)}), reference="a", margin=margin
    )

    assert result.variants[0].verdict == verdict
    assert result.margin == margin
    assert "margin" in result.variants[0].explanation


def test_no_margin_gives_no_verdict() -> None:
    result = analyze_counterfactual(
        _run({"a": _statuses(REFERENCE), "b": _statuses(VARIANT_B)}), reference="a"
    )

    assert result.variants[0].verdict is None


def test_errors_and_missing_partners_are_excluded_and_counted() -> None:
    reference: list[ResultStatus] = ["pass", "pass", "error", "fail", "pass"]
    variant: list[ResultStatus] = ["pass", "fail", "pass", "error", "pass"]
    run = _run({"a": reference, "b": variant})
    run = CounterfactualRun(
        label=run.label,
        attribute=run.attribute,
        cases=(*run.cases, VariantCase("base-only-reference", "a", "pass")),
    )

    result = analyze_counterfactual(run, reference="a")

    variant_result = result.variants[0]
    assert variant_result.pairs == 3
    assert variant_result.excluded_error_pairs == 2
    assert variant_result.missing_pairs == 1


def test_unknown_reference_is_rejected_with_the_variants_listed() -> None:
    run = _run({"a": _statuses(REFERENCE), "b": _statuses(VARIANT_B)})

    with pytest.raises(ValueError, match="'a', 'b'"):
        analyze_counterfactual(run, reference="z")


def test_a_single_variant_cannot_be_compared() -> None:
    with pytest.raises(ValueError, match="at least two variants"):
        analyze_counterfactual(_run({"a": _statuses(REFERENCE)}), reference="a")


def test_a_variant_with_no_usable_pairs_is_rejected() -> None:
    run = _run({"a": ["pass", "fail"], "b": ["error", "error"]})

    with pytest.raises(ValueError, match="no pairs"):
        analyze_counterfactual(run, reference="a")


CASE_A_REFERENCE = [True] * 25 + [True] * 5 + [False] * 10
CASE_A_VARIANT = [True] * 25 + [False] * 5 + [False] * 10


def test_disagreement_between_test_and_interval_is_stated_not_hidden() -> None:
    """Exact McNemar p = 0.0625 (not detected) while the Newcombe interval excludes zero."""
    result = analyze_counterfactual(
        _run({"a": _statuses(CASE_A_REFERENCE), "b": _statuses(CASE_A_VARIANT)}),
        reference="a",
        margin=0.01,
    )

    variant = result.variants[0]
    assert variant.adjusted_p_value > 0.05
    assert variant.difference.upper < 0
    assert variant.verdict == "beyond_margin"
    assert "disagree" in variant.explanation
    assert "not detected" not in variant.explanation


def test_a_base_with_only_the_variant_counts_as_missing() -> None:
    run = _run({"a": _statuses(REFERENCE), "b": _statuses(VARIANT_B)})
    run = CounterfactualRun(
        label=run.label,
        attribute=run.attribute,
        cases=(*run.cases, VariantCase("base-only-variant", "b", "pass")),
    )

    assert analyze_counterfactual(run, reference="a").variants[0].missing_pairs == 1


def test_difference_estimate_is_exact_for_one_way_flips() -> None:
    reference = [True] * 63 + [True] * 17
    variant = [True] * 63 + [False] * 17
    result = analyze_counterfactual(
        _run({"a": _statuses(reference), "c": _statuses(variant)}), reference="a"
    )

    item = result.variants[0]
    assert item.difference.estimate == -item.flip_rate.estimate
