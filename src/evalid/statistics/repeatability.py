"""Run-to-run repeatability of one configuration (US-45, DR-0048).

Nominal outcomes: the share of cases whose runs all agree (Wilson interval) and Fleiss' (1971)
kappa across runs with a seeded case-bootstrap interval. Numeric outcomes: a one-way
random-effects ANOVA giving the within-case SD, ICC(1) with Shrout and Fleiss's (1979) F
interval (with Searle's n0 in place of the runs per case when cases have different numbers of
runs, an approximation), and Bland and Altman's (1996) repeatability coefficient.
"""

import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil, sqrt
from statistics import fmean

from evalid.domain.repeatability import (
    CaseRuns,
    NominalRepeatability,
    NumericRepeatability,
    OutcomeCount,
    RepeatabilityResult,
    RepeatabilitySetup,
    RepeatedRuns,
    UnstableCase,
)
from evalid.statistics.counterfactual import confidence_label
from evalid.statistics.distributions import chi2_quantile, f_quantile
from evalid.statistics.paired import percentile
from evalid.statistics.pass_rate import wilson_interval

FEW_CASES = 30
EXTREME_SHARE = 0.9
MAX_UNDEFINED_SHARE = 0.10
REPEATABILITY_FACTOR = 1.96 * sqrt(2)  # Bland and Altman (1996): 2.77
MAX_MAGNITUDE = 1e150  # squares of larger values overflow a float
DOMINANT_SHARE = 0.5  # one case holding more of the within-case spread than this is warned about
DOMINANCE_MIN_CASES = 5


def fleiss_kappa(table: Sequence[Sequence[int]]) -> float | None:
    """Fleiss' kappa for a cases-by-categories table of counts, each row summing to the same
    number of ratings. None when chance agreement is total (one category only)."""
    rows = len(table)
    ratings = sum(table[0])
    totals = [sum(row[j] for row in table) for j in range(len(table[0]))]
    shares = [total / (rows * ratings) for total in totals]
    expected = sum(share * share for share in shares)
    if expected >= 1 - 1e-15:
        return None
    observed = fmean(_row_agreement(row, ratings) for row in table)
    return (observed - expected) / (1 - expected)


@dataclass(frozen=True, slots=True)
class OneWay:
    cases: int
    values: int
    between_ms: float
    within_ms: float
    within_df: int
    n0: float


def one_way(groups: Sequence[Sequence[float]]) -> OneWay:
    """One-way ANOVA mean squares for groups of any sizes (each at least one value)."""
    a = len(groups)
    sizes = [len(group) for group in groups]
    n = sum(sizes)
    # Constant groups and equal means are detected exactly, so float rounding in a mean is
    # never reported as variance, and real variance of any size is never discarded.
    means = [group[0] if _constant(group) else fmean(group) for group in groups]
    if _constant(means):
        between = 0.0
    else:
        grand = fmean(value for group in groups for value in group)
        between = sum(size * (mean - grand) ** 2 for size, mean in zip(sizes, means, strict=True))
    within = sum(_within_ss(group, mean) for group, mean in zip(groups, means, strict=True))
    return OneWay(
        a,
        n,
        between / (a - 1),
        within / (n - a),
        n - a,
        (n - sum(size * size for size in sizes) / n) / (a - 1),
    )


def _constant(values: Sequence[float]) -> bool:
    return all(value == values[0] for value in values)


def _within_ss(group: Sequence[float], mean: float) -> float:
    return 0.0 if _constant(group) else sum((value - mean) ** 2 for value in group)


class StatisticalRepeatabilityAnalyzer:
    def analyze(self, runs: RepeatedRuns, setup: RepeatabilitySetup) -> RepeatabilityResult:
        if runs.scale == "nominal":
            nominal, notes, warnings = _nominal(runs.cases, setup, runs.metric == "outcome")
            numeric = None
        else:
            numeric, notes, warnings = _numeric(runs.cases, setup)
            nominal = None
        if len(runs.cases) < FEW_CASES:
            warnings.append(
                f"Only {len(runs.cases)} cases: the intervals are wide, and a few unusual "
                "cases can move the estimates."
            )
        return RepeatabilityResult(
            runs.label,
            runs.metric,
            runs.scale,
            setup,
            nominal,
            numeric,
            runs.left_out,
            tuple(notes),
            tuple(warnings),
        )


def _nominal(
    cases: Sequence[CaseRuns], setup: RepeatabilitySetup, outcomes: bool
) -> tuple[NominalRepeatability, list[str], list[str]]:
    _require_repeats([len(case.labels) for case in cases])
    sizes = Counter(len(case.labels) for case in cases)
    if len(sizes) > 1:
        listed = "; ".join(
            f"{runs} runs: {count} case{'s' if count != 1 else ''}"
            for runs, count in sorted(sizes.items())
        )
        raise ValueError(
            "Fleiss' kappa needs the same number of runs for every case, and the share of "
            f"cases whose runs agree depends on that number. This data has {listed}. Keep "
            "the same number of runs per case (rerun or drop the extra runs) and try again."
        )
    runs = next(iter(sizes))
    pooled = Counter(label for case in cases for label in case.labels)
    categories = sorted(pooled)
    table = [[case.labels.count(label) for label in categories] for case in cases]
    agreeing = sum(1 for row in table if max(row) == runs)
    kappa = fleiss_kappa(table)
    lower, upper, method, undefined, interval_note = _bootstrap_kappa(table, runs, setup)
    unstable = tuple(
        UnstableCase(
            case.case_id,
            tuple(
                OutcomeCount(label, count) for label, count in Counter(case.labels).most_common()
            ),
        )
        for case, row in zip(cases, table, strict=True)
        if max(row) < runs
    )
    notes = [
        f"Each case was run {runs} times. The share of cases whose runs all agree can never "
        "rise as the number of runs grows, so it describes this number of runs.",
    ]
    if kappa is None:
        notes.append(
            "Fleiss' kappa is undefined: every run of every case gave the same outcome, so "
            "agreement by chance is total. The runs agree completely."
        )
    elif max(pooled.values()) > EXTREME_SHARE * runs * len(cases):
        common = max(pooled, key=lambda label: pooled[label])
        notes.append(
            f"{pooled[common] / (runs * len(cases)):.0%} of all runs gave '{common}'. Kappa "
            "falls at such extreme base rates even when the runs agree well (Feinstein and "
            "Cicchetti 1990), so read the share of agreeing cases first."
        )
    if outcomes and "error" in pooled:
        notes.append(
            f"{pooled['error']} of {runs * len(cases)} runs errored. An error counts as an "
            "outcome here, so a case that errors on some runs and not others is unstable."
        )
    if interval_note:
        notes.append(interval_note)
    result = NominalRepeatability(
        runs,
        len(cases),
        tuple(OutcomeCount(label, pooled[label]) for label in categories),
        wilson_interval(agreeing, len(cases), setup.confidence_level),
        kappa,
        lower,
        upper,
        method,
        undefined,
        unstable,
    )
    return result, notes, []


def _bootstrap_kappa(
    table: list[list[int]], runs: int, setup: RepeatabilitySetup
) -> tuple[float | None, float | None, str, int, str | None]:
    level = confidence_label(setup.confidence_level)
    iterations = setup.bootstrap_iterations
    method = (
        f"case-bootstrap {level} percentile interval ({iterations} resamples, seed {setup.seed})"
    )
    agreement = [_row_agreement(row, runs) for row in table]
    size, categories = len(table), len(table[0])
    rng = random.Random(setup.seed)  # noqa: S311 - seeded statistical resampling (DR-0042)
    samples: list[float] = []
    undefined = 0
    for _ in range(iterations):
        chosen = [rng.randrange(size) for _ in range(size)]
        totals = [0] * categories
        for index in chosen:
            for j, count in enumerate(table[index]):
                totals[j] += count
        expected = sum((total / (size * runs)) ** 2 for total in totals)
        if expected >= 1 - 1e-15:
            undefined += 1
            continue
        observed = fmean(agreement[index] for index in chosen)
        samples.append((observed - expected) / (1 - expected))
    samples.sort()
    if undefined > MAX_UNDEFINED_SHARE * iterations or not samples:
        return (
            None,
            None,
            method,
            undefined,
            (
                f"No interval for kappa: it was undefined in {undefined} of {iterations} resamples "
                "(every run in one outcome), too many for a percentile interval."
            ),
        )
    if samples[0] == samples[-1]:
        return (
            None,
            None,
            method,
            undefined,
            (
                "No interval for kappa: every resample gives the same value, which shows no "
                "uncertainty; that does not mean there is none."
            ),
        )
    tail = (1 - setup.confidence_level) / 2
    note = (
        f"Kappa was undefined in {undefined} of {iterations} resamples; they were dropped, so "
        "the interval is conditional on kappa being defined. The dropped resamples are ones "
        "where every run agreed, so the interval leans low."
        if undefined
        else None
    )
    return percentile(samples, tail), percentile(samples, 1 - tail), method, undefined, note


def _numeric(
    cases: Sequence[CaseRuns], setup: RepeatabilitySetup
) -> tuple[NumericRepeatability, list[str], list[str]]:
    _require_repeats([len(case.values) for case in cases])
    present = [case for case in cases if case.values]
    groups = [case.values for case in present]
    if any(abs(value) > MAX_MAGNITUDE for group in groups for value in group):
        raise ValueError(
            f"Some values are too large to analyze (beyond ±{MAX_MAGNITUDE:g}); rescale the "
            "metric, for example to thousands, and try again."
        )
    fit = one_way(groups)
    sw = sqrt(fit.within_ms)
    df = fit.within_df
    alpha = 1 - setup.confidence_level
    sw_lower = sqrt(df * fit.within_ms / chi2_quantile(1 - alpha / 2, df))
    sw_upper = sqrt(df * fit.within_ms / chi2_quantile(alpha / 2, df))
    icc, icc_lower, icc_upper, f_value = _icc1(fit, alpha)
    coefficient = REPEATABILITY_FACTOR * sw
    differences = [
        abs(x - y) for group in groups for i, x in enumerate(group) for y in group[i + 1 :]
    ]
    inside = sum(1 for difference in differences if difference < coefficient)
    largest, share = _largest_case(present)
    warnings: list[str] = []
    if len({value for group in groups for value in group}) == 2:
        warnings.append(
            "The metric takes only two values, so run-to-run differences are far from normal "
            "and the repeatability coefficient misstates them. For a pass/fail score, use "
            "--metric outcome (or --scale nominal) instead."
        )
    repeated = sum(1 for group in groups if len(group) >= 2)
    if largest is not None and share > DOMINANT_SHARE and repeated >= DOMINANCE_MIN_CASES:
        warnings.append(
            f"One case, {largest}, holds {_share(share)} of the run-to-run variation. Check it for "
            "a warm-up, caching or timeout effect: the within-case SD, the coefficient and the "
            "runs needed assume the same spread in every case, which this breaks."
        )
    notes = [
        "ICC(1) is the share of the variance that lies between cases. It depends on how much "
        "the cases in this suite differ from each other, so compare it only within one suite; "
        "the within-case SD is in the metric's own units and can be compared anywhere.",
    ]
    if fit.within_ms == 0:
        notes.append("The metric did not vary between runs of any case: the within-case SD is 0.")
    single = sum(1 for case in cases if len(case.values) == 1)
    if single:
        notes.append(
            f"{single} case{'s' if single != 1 else ''} had one usable run: "
            f"{'they count' if single != 1 else 'it counts'} toward the spread between cases, "
            "not the spread within them."
        )
    target = setup.target_se
    result = NumericRepeatability(
        fit.cases,
        fit.values,
        single,
        sw,
        sw_lower,
        sw_upper,
        df,
        fit.between_ms,
        fit.within_ms,
        fit.n0,
        icc,
        icc_lower,
        icc_upper,
        f_value,
        coefficient,
        REPEATABILITY_FACTOR * sw_lower,
        REPEATABILITY_FACTOR * sw_upper,
        None if target is None else max(1, ceil((sw / target) ** 2)),
        None if target is None else max(1, ceil((sw_upper / target) ** 2)),
        len(differences),
        inside,
        largest,
        share,
    )
    return result, notes, warnings


def _share(share: float) -> str:
    return "over 99%" if share > 0.995 else f"{share:.0%}"


def _largest_case(cases: Sequence[CaseRuns]) -> tuple[str | None, float]:
    """The case with the largest within-case sum of squares, and its share of the total."""
    sums = [(_within_ss(case.values, fmean(case.values)), case.case_id) for case in cases]
    total = sum(value for value, _ in sums)
    if total == 0:
        return None, 0.0
    value, case_id = max(sums)
    return case_id, value / total


def _icc1(
    fit: OneWay, alpha: float
) -> tuple[float | None, float | None, float | None, float | None]:
    """ICC(1) and its F interval; with unequal runs, Searle's n0 stands in for k, which makes
    the interval approximate (Donner 1986)."""
    msb, msw, n0 = fit.between_ms, fit.within_ms, fit.n0
    if msw == 0:
        return (1.0 if msb > 0 else None), None, None, None
    f_value = msb / msw
    df1, df2 = fit.cases - 1, fit.within_df
    lower_f = f_value / f_quantile(1 - alpha / 2, df1, df2)
    upper_f = f_value * f_quantile(1 - alpha / 2, df2, df1)
    return (
        (msb - msw) / (msb + (n0 - 1) * msw),
        (lower_f - 1) / (lower_f + n0 - 1),
        (upper_f - 1) / (upper_f + n0 - 1),
        f_value,
    )


def _require_repeats(counts: Sequence[int]) -> None:
    if not any(count >= 2 for count in counts):
        raise ValueError(
            "Repeatability needs repeated runs of the same cases, and every case here has at "
            "most one. Run the suite several times: Promptfoo's --repeat, Inspect's --epochs, "
            "or a JSONL or CSV file that repeats each case_id once per run."
        )
    repeated = sum(1 for count in counts if count >= 2)
    if repeated < 2:
        raise ValueError(
            "Repeatability needs at least 2 cases with 2 or more runs each; this data has "
            f"{repeated}. One case shows its own noise, not the configuration's."
        )


def _row_agreement(row: Sequence[int], ratings: int) -> float:
    """The share of agreeing pairs among one case's runs (Fleiss's P_i)."""
    return sum(count * (count - 1) for count in row) / (ratings * (ratings - 1))
