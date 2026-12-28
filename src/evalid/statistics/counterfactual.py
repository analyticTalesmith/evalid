"""Counterfactual pair analysis: each variant against a declared reference (US-42)."""

from dataclasses import dataclass

from evalid.domain.analysis import DifferenceInterval, McNemarResult, WilsonInterval
from evalid.domain.evaluation import ResultStatus
from evalid.domain.fairness import (
    CounterfactualResult,
    CounterfactualRun,
    EquivalenceVerdict,
    VariantComparison,
)
from evalid.statistics.decision import newcombe_paired_difference
from evalid.statistics.multiplicity import holm_adjusted
from evalid.statistics.paired import exact_mcnemar
from evalid.statistics.pass_rate import wilson_interval

Outcomes = dict[str, ResultStatus]


class StatisticalCounterfactualAnalyzer:
    def analyze(
        self,
        run: CounterfactualRun,
        reference: str,
        *,
        margin: float | None = None,
        confidence_level: float = 0.95,
    ) -> CounterfactualResult:
        return analyze_counterfactual(
            run, reference, margin=margin, confidence_level=confidence_level
        )


def analyze_counterfactual(
    run: CounterfactualRun,
    reference: str,
    *,
    margin: float | None = None,
    confidence_level: float = 0.95,
) -> CounterfactualResult:
    by_variant: dict[str, Outcomes] = {}
    for case in run.cases:
        by_variant.setdefault(case.variant, {})[case.base_case_id] = case.status
    variants = sorted(by_variant)
    if len(variants) < 2:
        raise ValueError(
            f"Attribute {run.attribute!r} needs at least two variants to compare; "
            f"found {', '.join(repr(name) for name in variants)}."
        )
    if reference not in by_variant:
        raise ValueError(
            f"Reference variant {reference!r} is not in the run. Variants of "
            f"{run.attribute!r}: {', '.join(repr(name) for name in variants)}."
        )
    if margin is not None and not 0 < margin < 1:
        raise ValueError("Margin must be between 0 and 1, such as 0.05.")

    reference_outcomes = by_variant[reference]
    pairings = [
        _pair(name, reference_outcomes, by_variant[name]) for name in variants if name != reference
    ]
    tests = [exact_mcnemar(pairing.reference, pairing.variant) for pairing in pairings]
    adjusted = holm_adjusted(tuple(test.p_value for test in tests))
    comparisons = tuple(
        _compare(pairing, test, p_value, margin, confidence_level)
        for pairing, test, p_value in zip(pairings, tests, adjusted, strict=True)
    )
    return CounterfactualResult(
        label=run.label,
        attribute=run.attribute,
        reference=reference,
        reference_cases=len(reference_outcomes),
        variants=comparisons,
        adjustment="Holm",
        margin=margin,
        confidence_level=confidence_level,
        other_attributes=run.other_attributes,
    )


def confidence_label(confidence_level: float) -> str:
    """95% stays 95%; 97.5% is not rounded to 98%."""
    return f"{confidence_level * 100:g}%"


@dataclass(frozen=True, slots=True)
class _Pairing:
    variant_name: str
    reference: tuple[bool, ...]
    variant: tuple[bool, ...]
    excluded_error_pairs: int
    missing_pairs: int


def _pair(name: str, reference: Outcomes, variant: Outcomes) -> _Pairing:
    shared = sorted(reference.keys() & variant.keys())
    usable = [base for base in shared if reference[base] != "error" and variant[base] != "error"]
    if not usable:
        raise ValueError(
            f"Variant {name!r} has no pairs with the reference that ran without error."
        )
    return _Pairing(
        variant_name=name,
        reference=tuple(reference[base] == "pass" for base in usable),
        variant=tuple(variant[base] == "pass" for base in usable),
        excluded_error_pairs=len(shared) - len(usable),
        missing_pairs=len(reference.keys() ^ variant.keys()),
    )


def _compare(
    pairing: _Pairing,
    test: McNemarResult,
    adjusted_p_value: float,
    margin: float | None,
    confidence_level: float,
) -> VariantComparison:
    pairs = len(pairing.reference)
    reference_only = test.baseline_pass_candidate_fail
    variant_only = test.baseline_fail_candidate_pass
    both = sum(old and new for old, new in zip(pairing.reference, pairing.variant, strict=True))
    flip_rate = wilson_interval(reference_only + variant_only, pairs, confidence_level)
    difference = newcombe_paired_difference(pairing.reference, pairing.variant, confidence_level)
    verdict = _equivalence(difference.lower, difference.upper, margin)
    detected = adjusted_p_value < 1 - confidence_level
    return VariantComparison(
        variant=pairing.variant_name,
        pairs=pairs,
        both_pass=both,
        reference_only_pass=reference_only,
        variant_only_pass=variant_only,
        neither_pass=pairs - both - reference_only - variant_only,
        excluded_error_pairs=pairing.excluded_error_pairs,
        missing_pairs=pairing.missing_pairs,
        flip_rate=flip_rate,
        difference=difference,
        mcnemar=test,
        adjusted_p_value=adjusted_p_value,
        verdict=verdict,
        explanation=_explain(
            pairing.variant_name, reference_only, variant_only, detected, flip_rate, difference
        )
        + _explain_verdict(verdict, margin),
    )


def _equivalence(lower: float, upper: float, margin: float | None) -> EquivalenceVerdict | None:
    if margin is None:
        return None
    if -margin < lower and upper < margin:
        return "within_margin"
    if lower >= margin or upper <= -margin:
        return "beyond_margin"
    return "inconclusive"


def _explain(
    name: str,
    reference_only: int,
    variant_only: int,
    detected: bool,
    flip_rate: WilsonInterval,
    difference: DifferenceInterval,
) -> str:
    level = confidence_label(difference.confidence_level)
    if detected:
        direction = "fails more often" if reference_only > variant_only else "passes more often"
        return (
            f"The {name!r} variant {direction} than the reference: {reference_only} cases "
            f"passed only with the reference and {variant_only} only with this variant "
            "(Holm-adjusted exact McNemar). This shows an attribute-driven difference for "
            "this perturbation; it does not identify the cause."
        )
    if difference.upper < 0 or difference.lower > 0:
        side = "below" if difference.upper < 0 else "above"
        return (
            f"The methods disagree for {name!r}: the exact McNemar test (Holm-adjusted across "
            f"variants) does not reach significance, but this variant's {level} interval for "
            f"the pass-rate difference ({difference.lower:+.1%} to {difference.upper:+.1%}) "
            f"lies {side} no change and is not adjusted across variants. Treat this as "
            f"unresolved: {reference_only} cases passed only with the reference and "
            f"{variant_only} only with this variant; more pairs would settle it."
        )
    explanation = (
        f"An attribute-driven difference was not detected at this sample size. This is not "
        f"evidence that the variants are treated the same: at {level} confidence, flip rates "
        f"up to {flip_rate.upper:.1%} and pass-rate differences from {difference.lower:+.1%} "
        f"to {difference.upper:+.1%} are consistent with the data."
    )
    if reference_only and variant_only:
        explanation += (
            f" Outcomes changed in both directions ({reference_only} and {variant_only}); a "
            "balanced net rate can hide individual cases treated differently, though some "
            "flips may be run-to-run variation."
        )
    return explanation


def _explain_verdict(verdict: EquivalenceVerdict | None, margin: float | None) -> str:
    if verdict is None or margin is None:
        return ""
    points = f"{margin * 100:.1f}"
    if verdict == "within_margin":
        return f" The whole interval lies within +-{points} points, the declared margin."
    if verdict == "beyond_margin":
        return f" The whole interval lies beyond the declared {points}-point margin."
    return (
        f" Whether the difference exceeds the declared {points}-point margin is not settled "
        "by this many pairs."
    )
