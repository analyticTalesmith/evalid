"""Rater agreement: raw agreement, Cohen's kappa and Krippendorff's alpha (US-12, DR-0014)."""

import random
import re
from collections import Counter, defaultdict
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from math import isfinite, sqrt
from statistics import NormalDist

from evalid.domain.agreement import (
    AgreementResult,
    CaseTypeAgreement,
    DimensionAgreement,
    Estimate,
    RaterCounts,
    Rating,
    RatingSet,
    Scale,
    SkippedDimension,
)
from evalid.statistics.counterfactual import confidence_label
from evalid.statistics.paired import percentile
from evalid.statistics.pass_rate import wilson_interval

NO_CASE_TYPE = "(no case type)"
# Undefined resamples above this share make a percentile interval misleading (DR-0014).
MAX_UNDEFINED_SHARE = 0.10
# Below these, intervals under-cover in simulation (DR-0014): warn rather than refuse.
FEW_CASES = 50
FEW_IN_CATEGORY = 5
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def kappa_with_standard_error(
    first: Sequence[Hashable], second: Sequence[Hashable]
) -> tuple[float, float] | None:
    """Cohen's kappa and its large-sample standard error (Fleiss, Cohen & Everitt 1969).

    None when chance agreement is total (both raters used one and the same category).
    """
    n = len(first)
    if n == 0 or n != len(second):
        raise ValueError("Cohen's kappa needs the same non-empty cases from both raters.")
    joint = Counter(zip(first, second, strict=True))
    rows = Counter(first)
    columns = Counter(second)
    chance_count = sum(rows[category] * columns[category] for category in rows)
    if chance_count == n * n:
        return None
    observed = sum(joint[(category, category)] for category in rows) / n
    chance = chance_count / (n * n)
    kappa = (observed - chance) / (1 - chance)
    row_share = {category: count / n for category, count in rows.items()}
    column_share = {category: count / n for category, count in columns.items()}
    diagonal = sum(
        joint[(category, category)]
        / n
        * (1 - (row_share[category] + column_share.get(category, 0.0)) * (1 - kappa)) ** 2
        for category in rows
    )
    off_diagonal = (1 - kappa) ** 2 * sum(
        count / n * (column_share.get(left, 0.0) + row_share.get(right, 0.0)) ** 2
        for (left, right), count in joint.items()
        if left != right
    )
    variance = (diagonal + off_diagonal - (kappa - chance * (1 - kappa)) ** 2) / (
        n * (1 - chance) ** 2
    )
    return kappa, sqrt(max(0.0, variance))


def krippendorff_alpha(units: Sequence[Sequence[str]], scale: Scale) -> float | None:
    """Krippendorff's alpha for units of ratings (units with fewer than two are ignored).

    None when every pairable rating has the same value.
    """
    coded = _code([[("", value) for value in unit] for unit in units if len(unit) >= 2], scale)
    return _alpha(_coincidences(coded, range(len(coded.units))), scale, coded.numbers)


def analyze_agreement(
    ratings: RatingSet,
    scale: Scale,
    *,
    confidence_level: float = 0.95,
    adjudication: str | None = None,
    iterations: int = 2000,
    seed: int = 0,
) -> AgreementResult:
    """Agreement for each dimension of a rating set; dimensions are never pooled."""
    if not 0 < confidence_level < 1:
        raise ValueError("Confidence level must be greater than zero and less than one.")
    if iterations < 1:
        raise ValueError("Bootstrap iterations must be positive.")
    by_dimension: dict[str | None, list[Rating]] = defaultdict(list)
    for rating in ratings.ratings:
        if scale != "nominal":
            parse_number(rating.value, f"{rating.rater} on {rating.case_id}")
        by_dimension[rating.dimension].append(rating)
    dimensions: list[DimensionAgreement] = []
    skipped: list[SkippedDimension] = []
    for name in sorted(by_dimension, key=lambda name: (name is not None, name or "")):
        pairable = _pairable_count(by_dimension[name])
        if pairable < 2:
            skipped.append(SkippedDimension(name, pairable))
            continue
        dimensions.append(
            _dimension(
                name,
                by_dimension[name],
                scale,
                confidence_level=confidence_level,
                iterations=iterations,
                seed=seed,
            )
        )
    if not dimensions:
        raise ValueError(
            "Agreement needs at least two cases rated by two or more raters in some "
            f"dimension; found at most {max(item.pairable_cases for item in skipped)}."
        )
    return AgreementResult(
        label=ratings.label,
        scale=scale,
        confidence_level=confidence_level,
        adjudication=adjudication,
        blank_ratings=ratings.blank_ratings,
        bootstrap_iterations=iterations,
        seed=seed,
        dimensions=tuple(dimensions),
        skipped=tuple(skipped),
    )


class StatisticalAgreementAnalyzer:
    def analyze(
        self,
        ratings: RatingSet,
        scale: Scale,
        *,
        confidence_level: float = 0.95,
        adjudication: str | None = None,
        seed: int = 0,
    ) -> AgreementResult:
        return analyze_agreement(
            ratings, scale, confidence_level=confidence_level, adjudication=adjudication, seed=seed
        )


@dataclass(frozen=True, slots=True)
class _Coded:
    """Pairable units as category indices; categories are sorted, numbers kept for distance."""

    labels: tuple[str, ...]
    numbers: tuple[float, ...]
    units: tuple[tuple[tuple[str, int], ...], ...]


Contribution = tuple[tuple[int, int, float], ...]


def _dimension(
    name: str | None,
    ratings: list[Rating],
    scale: Scale,
    *,
    confidence_level: float,
    iterations: int,
    seed: int,
) -> DimensionAgreement:
    cases: dict[str, list[Rating]] = defaultdict(list)
    for rating in ratings:
        cases[rating.case_id].append(rating)
    pairable_ids = sorted(case for case, items in cases.items() if len(items) >= 2)
    coded = _code(
        [[(item.rater, item.value) for item in cases[case]] for case in pairable_ids], scale
    )
    contributions = [_unit_contribution(unit) for unit in coded.units]
    every = range(len(contributions))
    matrix = _coincidences_from(contributions, every, len(coded.labels))
    alpha = _alpha(matrix, scale, coded.numbers)
    raw = _raw_agreement(matrix)
    two_per_case = all(len(unit) == 2 for unit in coded.units)
    alpha_samples, raw_samples, undefined = (
        _bootstrap(contributions, len(coded.labels), scale, coded.numbers, iterations, seed)
        if alpha is not None or not two_per_case
        else ([], [], 0)
    )
    disagreeing = tuple(
        case
        for case, unit in zip(pairable_ids, coded.units, strict=True)
        if len({index for _, index in unit}) > 1
    )
    raters = tuple(sorted({rater for unit in coded.units for rater, _ in unit}))
    unpaired = tuple(sorted({rating.rater for rating in ratings} - set(raters)))
    level = confidence_label(confidence_level)
    if two_per_case:
        wilson = wilson_interval(
            len(pairable_ids) - len(disagreeing), len(pairable_ids), confidence_level
        )
        raw_estimate = Estimate(
            raw, wilson.lower, wilson.upper, f"Wilson {level} interval over cases"
        )
    else:
        raw_estimate = _percentile_estimate(
            raw, raw_samples, 0, iterations, confidence_level, "raw agreement", seed
        )
    if alpha is None:
        alpha_estimate = None
        alpha_note = (
            "Krippendorff's alpha is undefined: every rating has the same value, so expected "
            "disagreement is zero."
        )
    else:
        alpha_estimate = _percentile_estimate(
            alpha, alpha_samples, undefined, iterations, confidence_level, "alpha", seed
        )
        alpha_note = None
    kappa, kappa_note = _kappa(coded, scale, raters, confidence_level)
    return DimensionAgreement(
        dimension=name,
        raters=raters,
        categories=coded.labels,
        pairable_cases=len(pairable_ids),
        single_rated_cases=len(cases) - len(pairable_ids),
        unpaired_raters=unpaired,
        pairable_ratings=sum(len(unit) for unit in coded.units),
        raw_agreement=raw_estimate,
        alpha=alpha_estimate,
        alpha_note=alpha_note,
        kappa=kappa,
        kappa_note=kappa_note,
        rater_counts=_rater_counts(coded, raters),
        by_case_type=_by_case_type(cases, pairable_ids, coded, contributions),
        disagreements=disagreeing,
        warnings=_warnings(coded, scale, len(pairable_ids)),
    )


def _pairable_count(ratings: list[Rating]) -> int:
    per_case = Counter(rating.case_id for rating in ratings)
    return sum(count >= 2 for count in per_case.values())


def _warnings(coded: _Coded, scale: Scale, cases: int) -> tuple[str, ...]:
    warnings: list[str] = []
    if cases < FEW_CASES:
        warnings.append(
            f"Only {cases} cases: intervals here are rough and can be too narrow (in "
            "simulation the 95% kappa interval covered about 92% at 30 cases)."
        )
    if scale == "nominal":
        counts = Counter(index for unit in coded.units for _, index in unit)
        label, rarest = min(
            ((coded.labels[index], count) for index, count in counts.items()),
            key=lambda item: item[1],
        )
        if rarest < FEW_IN_CATEGORY and len(counts) > 1:
            warnings.append(
                f"The rarest category ({label}) has only {rarest} ratings: kappa and alpha "
                "intervals can be much too narrow (in simulation about 87% coverage for a "
                "95% kappa interval at 30 cases with 10% positives)."
            )
    return tuple(warnings)


def _code(units: list[list[tuple[str, str]]], scale: Scale) -> _Coded:
    """Map rating text to sorted category indices; numeric scales compare by value."""
    if scale == "nominal":
        labels = sorted({value for unit in units for _, value in unit})
        index = {label: position for position, label in enumerate(labels)}
        return _Coded(
            tuple(labels),
            tuple(float(position) for position in range(len(labels))),
            tuple(tuple((rater, index[value]) for rater, value in unit) for unit in units),
        )
    parsed = [[(rater, parse_number(value, rater)) for rater, value in unit] for unit in units]
    numbers = sorted({value for unit in parsed for _, value in unit})
    index = {number: position for position, number in enumerate(numbers)}
    return _Coded(
        tuple(_number_label(number) for number in numbers),
        tuple(numbers),
        tuple(tuple((rater, index[value]) for rater, value in unit) for unit in parsed),
    )


def parse_number(text: str, rater: str) -> float:
    """A plain finite decimal number, or ValueError naming the rater (DR-0014)."""
    value = float(text) if _NUMBER.fullmatch(text) else None
    if value is None or not isfinite(value):
        who = f" by {rater}" if rater else ""
        raise ValueError(
            f"Rating {text!r}{who} is not a plain decimal number; ordinal and interval "
            "scales need numeric ratings."
        )
    return value


def _number_label(number: float) -> str:
    return str(int(number)) if number.is_integer() and abs(number) < 1e15 else repr(number)


def _unit_contribution(unit: tuple[tuple[str, int], ...]) -> Contribution:
    counts = Counter(index for _, index in unit)
    weight = 1 / (len(unit) - 1)
    return tuple(
        (left, right, weight * left_count * (right_count - (left == right)))
        for left, left_count in counts.items()
        for right, right_count in counts.items()
        if left != right or left_count > 1
    )


def _coincidences(coded: _Coded, chosen: Sequence[int]) -> list[list[float]]:
    contributions = [_unit_contribution(unit) for unit in coded.units]
    return _coincidences_from(contributions, chosen, len(coded.labels))


def _coincidences_from(
    contributions: Sequence[Contribution], chosen: Sequence[int], categories: int
) -> list[list[float]]:
    matrix = [[0.0] * categories for _ in range(categories)]
    for position in chosen:
        for left, right, weight in contributions[position]:
            matrix[left][right] += weight
    return matrix


def _alpha(matrix: list[list[float]], scale: Scale, numbers: Sequence[float]) -> float | None:
    totals = [sum(row) for row in matrix]
    size = sum(totals)
    distance = _distances(scale, totals, numbers)
    categories = range(len(totals))
    observed = sum(matrix[c][k] * distance[c][k] for c in categories for k in categories)
    expected = sum(totals[c] * totals[k] * distance[c][k] for c in categories for k in categories)
    if expected == 0:
        return None
    return 1 - (size - 1) * observed / expected


def _distances(scale: Scale, totals: list[float], numbers: Sequence[float]) -> list[list[float]]:
    categories = range(len(totals))
    if scale == "nominal":
        return [[float(c != k) for k in categories] for c in categories]
    if scale == "interval":
        return [[(numbers[c] - numbers[k]) ** 2 for k in categories] for c in categories]
    cumulative = [0.0]
    for total in totals:
        cumulative.append(cumulative[-1] + total)
    return [
        [
            (cumulative[max(c, k) + 1] - cumulative[min(c, k)] - (totals[c] + totals[k]) / 2) ** 2
            if c != k
            else 0.0
            for k in categories
        ]
        for c in categories
    ]


def _raw_agreement(matrix: list[list[float]]) -> float:
    total = sum(sum(row) for row in matrix)
    return sum(matrix[index][index] for index in range(len(matrix))) / total


def _bootstrap(
    contributions: Sequence[Contribution],
    categories: int,
    scale: Scale,
    numbers: Sequence[float],
    iterations: int,
    seed: int,
) -> tuple[list[float], list[float], int]:
    """Resample cases with replacement; returns sorted alphas, raw agreements, undefined count."""
    rng = random.Random(seed)  # noqa: S311 - seeded statistical resampling, not security (DR-0042)
    size = len(contributions)
    alphas: list[float] = []
    raws: list[float] = []
    undefined = 0
    for _ in range(iterations):
        chosen = [rng.randrange(size) for _ in range(size)]
        matrix = _coincidences_from(contributions, chosen, categories)
        raws.append(_raw_agreement(matrix))
        alpha = _alpha(matrix, scale, numbers)
        if alpha is None:
            undefined += 1
        else:
            alphas.append(alpha)
    return sorted(alphas), sorted(raws), undefined


def _percentile_estimate(
    estimate: float,
    samples: list[float],
    undefined: int,
    iterations: int,
    confidence_level: float,
    measure: str,
    seed: int,
) -> Estimate:
    level = confidence_label(confidence_level)
    method = f"case-bootstrap {level} percentile interval ({iterations} resamples, seed {seed})"
    if undefined > MAX_UNDEFINED_SHARE * iterations:
        return Estimate(
            estimate,
            None,
            None,
            method,
            f"No interval: {measure} was undefined in {undefined} of {iterations} resamples "
            "(they held a single rating value), too many for a percentile interval. Too few "
            "cases show disagreement or variety to estimate its uncertainty.",
        )
    if samples[0] == samples[-1]:
        return Estimate(
            estimate,
            None,
            None,
            method,
            f"No interval: every resample gives the same {measure}, which shows no "
            "uncertainty; that does not mean there is none.",
        )
    tail = (1 - confidence_level) / 2
    note = (
        f"{measure} was undefined in {undefined} of {iterations} resamples (a single rating "
        "value, which arises from agreeing cases); they were dropped, so the interval may sit "
        "slightly low."
        if undefined
        else None
    )
    return Estimate(
        estimate, percentile(samples, tail), percentile(samples, 1 - tail), method, note
    )


def _kappa(
    coded: _Coded, scale: Scale, raters: tuple[str, ...], confidence_level: float
) -> tuple[Estimate | None, str | None]:
    if scale != "nominal":
        return None, (
            "Cohen's kappa is shown only for nominal scales; Krippendorff's alpha uses this "
            "scale's distances."
        )
    if len(raters) != 2:
        return None, (
            f"Cohen's kappa needs exactly two raters; this dimension has {len(raters)}. "
            "Krippendorff's alpha covers any number of raters and missing ratings."
        )
    first = [dict(unit)[raters[0]] for unit in coded.units]
    second = [dict(unit)[raters[1]] for unit in coded.units]
    return kappa_estimate(first, second, confidence_level)


def kappa_estimate(
    first: Sequence[Hashable], second: Sequence[Hashable], confidence_level: float
) -> tuple[Estimate | None, str | None]:
    """Cohen's kappa with its clipped large-sample interval, or None and the reason."""
    fit = kappa_with_standard_error(first, second)
    if fit is None:
        return None, (
            "Cohen's kappa is undefined: both raters used one and the same category, so "
            "chance agreement is total."
        )
    kappa, error = fit
    level = confidence_label(confidence_level)
    method = (
        f"{level} large-sample interval (Fleiss, Cohen & Everitt 1969 standard error), "
        "clipped to [-1, 1]"
    )
    if error <= 1e-12:
        return Estimate(
            kappa,
            None,
            None,
            method,
            "No interval: the large-sample standard error is zero here (for example, perfect "
            "agreement). Zero variance is not zero uncertainty.",
        ), None
    z = NormalDist().inv_cdf(0.5 + confidence_level / 2)
    return Estimate(kappa, max(-1.0, kappa - z * error), min(1.0, kappa + z * error), method), None


def _rater_counts(coded: _Coded, raters: tuple[str, ...]) -> tuple[RaterCounts, ...]:
    tallies: dict[str, Counter[int]] = {rater: Counter() for rater in raters}
    for unit in coded.units:
        for rater, index in unit:
            tallies[rater][index] += 1
    return tuple(
        RaterCounts(
            rater,
            tuple(
                (coded.labels[index], tallies[rater][index])
                for index in range(len(coded.labels))
                if tallies[rater][index]
            ),
        )
        for rater in raters
    )


def _by_case_type(
    cases: dict[str, list[Rating]],
    pairable_ids: list[str],
    coded: _Coded,
    contributions: Sequence[Contribution],
) -> tuple[CaseTypeAgreement, ...]:
    if all(rating.case_type is None for items in cases.values() for rating in items):
        return ()
    groups: dict[str, list[int]] = defaultdict(list)
    for position, case in enumerate(pairable_ids):
        groups[cases[case][0].case_type or NO_CASE_TYPE].append(position)
    rows: list[CaseTypeAgreement] = []
    for case_type in sorted(groups, key=lambda name: (name == NO_CASE_TYPE, name)):
        members = groups[case_type]
        matrix = _coincidences_from(contributions, members, len(coded.labels))
        rows.append(
            CaseTypeAgreement(
                case_type,
                len(members),
                sum(len({index for _, index in coded.units[m]}) > 1 for m in members),
                _raw_agreement(matrix),
            )
        )
    return tuple(rows)
