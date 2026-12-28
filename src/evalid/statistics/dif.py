"""Mantel-Haenszel differential item functioning with ETS categories (DR-0024)."""

from collections.abc import Mapping, Sequence
from fractions import Fraction
from math import log, sqrt
from statistics import NormalDist, fmean

from evalid.domain.dif import DifItem, DifResult, DifSetup, MantelHaenszel
from evalid.domain.item_analysis import ItemScoreSet
from evalid.statistics.distributions import chi2_survival
from evalid.statistics.multiplicity import holm_adjusted

Stratum = tuple[float, float, float, float]  # reference 1s, reference 0s, focal 1s, focal 0s
DELTA_SCALE = 2.35
MIN_GROUP = 5
FEW_SUBJECTS = 100
FEW_ITEMS = 10
FEW_STRATA = 5
ETS_LEVEL = 0.05
ETS_ONE_SIDED_Z = NormalDist().inv_cdf(1 - ETS_LEVEL)
SMALL, LARGE = 1.0, 1.5


def mantel_haenszel(strata: Sequence[Stratum]) -> MantelHaenszel:
    """Common odds ratio, RBG standard error of its log, and the corrected MH chi-square.

    Strata without both groups, or without both a 1 and a 0, carry no information. The
    continuity correction is applied only when |O - E| >= 0.5, as in R's mantelhaen.test.
    """
    r_sum = s_sum = 0.0
    pr = ps_qr = qs = 0.0
    observed = expected = variance = 0.0
    informative = 0
    for a, b, c, d in strata:
        total = a + b + c + d
        reference, focal = a + b, c + d
        if reference == 0 or focal == 0:
            continue
        p, q = (a + d) / total, (b + c) / total
        r, s = a * d / total, b * c / total
        r_sum += r
        s_sum += s
        pr += p * r
        ps_qr += p * s + q * r
        qs += q * s
        ones, zeros = a + c, b + d
        informative += ones > 0 and zeros > 0
        observed += a
        expected += reference * ones / total
        variance += reference * focal * ones * zeros / (total**2 * (total - 1))
    difference = abs(observed - expected)
    correction = 0.5 if difference >= 0.5 else 0.0
    chi2 = (difference - correction) ** 2 / variance if variance > 0 else 0.0
    p_value = chi2_survival(chi2, 1) if variance > 0 else 1.0
    if r_sum == 0 or s_sum == 0:
        return MantelHaenszel(None, None, chi2, p_value, informative, r_sum, s_sum)
    log_variance = pr / (2 * r_sum**2) + ps_qr / (2 * r_sum * s_sum) + qs / (2 * s_sum**2)
    return MantelHaenszel(
        r_sum / s_sum, sqrt(log_variance), chi2, p_value, informative, r_sum, s_sum
    )


def _favours(mh: MantelHaenszel) -> str | None:
    if mh.concordant > mh.discordant:
        return "reference"
    if mh.discordant > mh.concordant:
        return "focal"
    return None


def ets_category(delta: float, delta_se: float, p_value: float) -> str:
    """Zieky (1993): A negligible, B moderate, C large; fixed 0.05 levels."""
    size = abs(delta)
    if size < SMALL or p_value >= ETS_LEVEL:
        return "A"
    if size >= LARGE and (size - SMALL) / delta_se > ETS_ONE_SIDED_Z:
        return "C"
    return "B"


def analyze_dif(
    data: ItemScoreSet,
    groups: Mapping[str, str],
    setup: DifSetup,
    confidence_level: float = 0.95,
) -> DifResult:
    if not 0 < confidence_level < 1:
        raise ValueError("The confidence level must be between 0 and 1.")
    if setup.reference == setup.focal:
        raise ValueError("--reference and --focal must name different groups.")
    known = set(groups.values())
    for name in (setup.reference, setup.focal):
        if name not in known:
            listed = ", ".join(repr(g) for g in sorted(known)[:10])
            raise ValueError(f"Group {name!r} is not in the groups file; it has {listed}.")
    present = {s.item_id for s in data.scores}
    for name in setup.excluded_items:
        if name not in present:
            raise ValueError(f"--exclude-item {name!r} has no scores in {data.label}.")
    kept = [s for s in data.scores if s.item_id not in setup.excluded_items]
    items = list(dict.fromkeys(s.item_id for s in kept))
    if len(items) < 2:
        raise ValueError(
            f"{len(items)} item(s) left; DIF matches on a total, so it needs at least 2 items."
        )
    values: dict[str, dict[str, int]] = {}
    for score in kept:
        value = Fraction(score.value.strip())
        if value not in (0, 1):
            raise ValueError(
                f"Item {score.item_id} for {score.subject_id} is {score.value!r}; Mantel-Haenszel "
                "DIF needs items scored 0 or 1."
            )
        values.setdefault(score.subject_id, {})[score.item_id] = int(value)
    subjects = list(values) + [s for s in data.subjects if s not in values]
    scored = set(subjects)
    wanted = (setup.reference, setup.focal)
    without_scores = sum(1 for s, g in groups.items() if g in wanted and s not in scored)
    without = sum(1 for s in subjects if s not in groups)
    other = sum(1 for s in subjects if s in groups and groups[s] not in wanted)
    in_groups = [s for s in subjects if groups.get(s) in wanted]
    complete = [s for s in in_groups if s in values and all(i in values[s] for i in items)]
    incomplete = len(in_groups) - len(complete)
    reference = [s for s in complete if groups[s] == setup.reference]
    focal = [s for s in complete if groups[s] == setup.focal]
    for name, members in ((setup.reference, reference), (setup.focal, focal)):
        if len(members) < MIN_GROUP:
            raise ValueError(
                f"Only {len(members)} complete subjects in group {name!r}; at least "
                f"{MIN_GROUP} are needed, and DIF studies usually want a few hundred."
            )
    totals = {s: sum(values[s].values()) for s in complete}
    z = NormalDist().inv_cdf(1 - (1 - confidence_level) / 2)
    raw: list[tuple[str, MantelHaenszel]] = []
    for item in items:
        strata: dict[int, list[float]] = {}
        for subject in complete:
            cell = strata.setdefault(totals[subject], [0.0, 0.0, 0.0, 0.0])
            offset = 0 if groups[subject] == setup.reference else 2
            cell[offset + (0 if values[subject][item] == 1 else 1)] += 1
        raw.append((item, mantel_haenszel([(a, b, c, d) for a, b, c, d in strata.values()])))
    adjusted = holm_adjusted(tuple(mh.p_value for _, mh in raw))
    results: list[DifItem] = []
    for (item, mh), p_holm in zip(raw, adjusted, strict=True):
        delta = delta_se = lower = upper = None
        category = favours = None
        if mh.odds_ratio is not None and mh.log_se is not None:
            delta = -DELTA_SCALE * log(mh.odds_ratio)
            delta_se = DELTA_SCALE * mh.log_se
            lower, upper = delta - z * delta_se, delta + z * delta_se
            category = ets_category(delta, delta_se, mh.p_value)
        favours = _favours(mh)
        results.append(
            DifItem(
                item=item,
                reference_share=fmean(values[s][item] for s in reference),
                focal_share=fmean(values[s][item] for s in focal),
                odds_ratio=mh.odds_ratio,
                delta=delta,
                delta_se=delta_se,
                delta_lower=lower,
                delta_upper=upper,
                chi2=mh.chi2,
                p_value=mh.p_value,
                p_holm=p_holm,
                category=category,
                favours=favours,
                informative_strata=mh.informative_strata,
            )
        )
    return DifResult(
        label=data.label,
        setup=setup,
        confidence_level=confidence_level,
        reference_subjects=len(reference),
        focal_subjects=len(focal),
        other_group=other,
        without_group=without,
        incomplete=incomplete,
        without_scores=without_scores,
        items=tuple(results),
        notes=_notes(len(items)),
        warnings=_warnings(setup, len(reference), len(focal), results),
    )


def _notes(items: int) -> tuple[str, ...]:
    notes = [
        "DIF means an item behaves differently for the two groups at the same total score. "
        "It is not proof of bias: the cause, such as wording, content the groups really "
        "differ on, or a judge treating one group's outputs differently, must be judged on "
        "the item's content.",
        "Subjects are matched on the total over all analysed items, including the studied "
        "item; an item with large DIF can make others look as if they have DIF in the "
        "opposite direction.",
        "Mantel-Haenszel detects DIF in the same direction at every total score; DIF that "
        "reverses with ability can cancel out and look negligible (non-uniform DIF is not "
        "tested here).",
        "ETS categories use each item's own test at 0.05, as ETS does; with many items some "
        "B flags arise by chance, so check the Holm-adjusted p before acting on one.",
    ]
    if items < FEW_ITEMS:
        notes.append(
            f"Only {items} items: with fewer than {FEW_ITEMS} items the total matches ability "
            "only roughly, so treat the categories with extra caution."
        )
    return tuple(notes)


def _warnings(
    setup: DifSetup, reference: int, focal: int, items: Sequence[DifItem]
) -> tuple[str, ...]:
    warnings: list[str] = []
    for name, count in ((setup.reference, reference), (setup.focal, focal)):
        if count < FEW_SUBJECTS:
            warnings.append(
                f"Only {count} complete subjects in group {name!r}: fewer than {FEW_SUBJECTS}, "
                "so the test has little power and moderate DIF can go undetected."
            )
    sparse = [item.item for item in items if item.informative_strata < FEW_STRATA]
    if sparse:
        warnings.append(
            "Fewer than 5 informative score levels for "
            + ", ".join(sparse[:10])
            + ("" if len(sparse) <= 10 else f" and {len(sparse) - 10} more")
            + "; their estimates rest on little matching."
        )
    return tuple(warnings)


class StatisticalDifAnalyzer:
    def analyze(
        self,
        data: ItemScoreSet,
        groups: Mapping[str, str],
        setup: DifSetup,
        confidence_level: float = 0.95,
    ) -> DifResult:
        return analyze_dif(data, groups, setup, confidence_level)
