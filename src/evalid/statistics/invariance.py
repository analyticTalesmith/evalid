"""Measurement invariance as a multi-group 2PL (DR-0026).

Reference ability ~ N(0, 1), focal ability ~ N(mu, sigma^2). Three nested models (configural,
metric, scalar) and, per item, the scalar model with that item free in the focal group; all
by marginal maximum likelihood on the DR-0025 quadrature and optimiser.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import exp, log, sqrt

from evalid.domain.dif import DifSetup
from evalid.domain.invariance import (
    GroupModel,
    InvarianceItem,
    InvarianceResult,
    LevelTest,
)
from evalid.domain.item_analysis import ItemScoreSet
from evalid.statistics.distributions import chi2_survival
from evalid.statistics.irt import (
    POINTS,
    bfgs_maximize,
    central_hessian,
    gauss_hermite_normal,
    invert_matrix,
    log_sigmoid,
    sigmoid,
)
from evalid.statistics.multiplicity import holm_adjusted

MIN_ITEMS = 3
MIN_GROUP = 50
FEW_SUBJECTS = 200
LEVEL = 0.05
MIN_ANCHORS_MEAN = 2  # anchors needed to identify the focal mean and SD
MIN_ANCHORS_TESTS = 3  # anchors needed for stage-2 tests that point at one anchor

Row = tuple[tuple[int, int], ...]  # (item index, response) for each observed item


@dataclass(frozen=True, slots=True)
class _Group:
    rows: tuple[Row, ...]
    counts: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class _Layout:
    """Parameter index of each group's slope and intercept, and of the focal mean and log SD."""

    slope: tuple[tuple[int, ...], tuple[int, ...]]
    intercept: tuple[tuple[int, ...], tuple[int, ...]]
    mean: int | None
    log_sd: int | None
    size: int
    configural: bool


def _layout(level: str, items: int, free: frozenset[int] = frozenset()) -> _Layout:
    """free: items whose slope and intercept are not shared in the scalar model."""
    counter = iter(range(10**6))
    if level == "configural":
        slope = (
            tuple(next(counter) for _ in range(items)),
            tuple(next(counter) for _ in range(items)),
        )
        intercept = (
            tuple(next(counter) for _ in range(items)),
            tuple(next(counter) for _ in range(items)),
        )
        return _Layout(slope, intercept, None, None, 4 * items, True)
    shared_slope = tuple(next(counter) for _ in range(items))
    reference_intercept = tuple(next(counter) for _ in range(items))
    if level == "metric":
        focal_intercept = tuple(next(counter) for _ in range(items))
        log_sd = next(counter)
        return _Layout(
            (shared_slope, shared_slope),
            (reference_intercept, focal_intercept),
            None,
            log_sd,
            log_sd + 1,
            False,
        )
    mean, log_sd = next(counter), next(counter)
    focal_slope, focal_intercept = list(shared_slope), list(reference_intercept)
    size = log_sd + 1
    for item in sorted(free):
        focal_slope[item], focal_intercept[item] = size, size + 1
        size += 2
    return _Layout(
        (shared_slope, tuple(focal_slope)),
        (reference_intercept, tuple(focal_intercept)),
        mean,
        log_sd,
        size,
        False,
    )


class _MultiGroupModel:
    def __init__(self, groups: tuple[_Group, _Group], items: int, layout: _Layout) -> None:
        self.groups = groups
        self.items = items
        self.layout = layout
        self.nodes, self.weights = gauss_hermite_normal(POINTS)
        self.log_weights = [log(w) for w in self.weights]

    def ability(self, params: Sequence[float], group: int) -> tuple[float, float]:
        layout = self.layout
        if group == 0:
            return 0.0, 1.0
        mean = params[layout.mean] if layout.mean is not None else 0.0
        sd = exp(params[layout.log_sd]) if layout.log_sd is not None else 1.0
        return mean, sd

    def evaluate(self, params: list[float]) -> tuple[float, list[float]]:
        layout = self.layout
        gradient = [0.0] * layout.size
        loglik = 0.0
        q_range = range(len(self.nodes))
        for g, group in enumerate(self.groups):
            mean, sd = self.ability(params, g)
            thetas = [mean + sd * z for z in self.nodes]
            a = [params[k] for k in layout.slope[g]]
            c = [params[k] for k in layout.intercept[g]]
            log_p = [[log_sigmoid(a[j] * t + c[j]) for t in thetas] for j in range(self.items)]
            log_q = [[log_sigmoid(-(a[j] * t + c[j])) for t in thetas] for j in range(self.items)]
            expected_n = [[0.0] * len(thetas) for _ in range(self.items)]
            expected_s = [[0.0] * len(thetas) for _ in range(self.items)]
            for row, count in zip(group.rows, group.counts, strict=True):
                terms = list(self.log_weights)
                for j, x in row:
                    source = log_p[j] if x else log_q[j]
                    for q in q_range:
                        terms[q] += source[q]
                top = max(terms)
                likes = [exp(t - top) for t in terms]
                total = sum(likes)
                loglik += count * (log(total) + top)
                scale = count / total
                posterior = [v * scale for v in likes]
                for j, x in row:
                    n_row = expected_n[j]
                    for q in q_range:
                        n_row[q] += posterior[q]
                    if x:
                        s_row = expected_s[j]
                        for q in q_range:
                            s_row[q] += posterior[q]
            for j in range(self.items):
                by_intercept = by_slope = by_spread = 0.0
                for q in q_range:
                    residual = expected_s[j][q] - expected_n[j][q] * exp(log_p[j][q])
                    by_intercept += residual
                    by_slope += residual * thetas[q]
                    by_spread += residual * sd * self.nodes[q]
                gradient[layout.intercept[g][j]] += by_intercept
                gradient[layout.slope[g][j]] += by_slope
                if g == 1 and layout.mean is not None:
                    gradient[layout.mean] += a[j] * by_intercept
                if g == 1 and layout.log_sd is not None:
                    gradient[layout.log_sd] += a[j] * by_spread
        return loglik, gradient


@dataclass(frozen=True, slots=True)
class _Fit:
    params: list[float]
    log_likelihood: float
    converged: bool
    covariance: list[list[float]] | None


def _start(
    layout: _Layout,
    slopes: Sequence[Sequence[float]],
    intercepts: Sequence[Sequence[float]],
    mean: float,
    log_sd: float,
) -> list[float]:
    """Parameters from per-group values, averaging where the layout shares an index."""
    totals = [0.0] * layout.size
    counts = [0] * layout.size
    for g in (0, 1):
        for j, k in enumerate(layout.slope[g]):
            totals[k] += slopes[g][j]
            counts[k] += 1
        for j, k in enumerate(layout.intercept[g]):
            totals[k] += intercepts[g][j]
            counts[k] += 1
    if layout.mean is not None:
        totals[layout.mean], counts[layout.mean] = mean, 1
    if layout.log_sd is not None:
        totals[layout.log_sd], counts[layout.log_sd] = log_sd, 1
    return [t / n for t, n in zip(totals, counts, strict=True)]


def _orient(layout: _Layout, params: list[float]) -> list[float]:
    """Ability ~ N(mu, sigma^2) is symmetric up to mu: (a, c, mu) and (-a, c, -mu) fit
    equally well. Choose the orientation whose reference slopes sum to a positive value; in
    the configural model each group is oriented on its own slopes."""
    result = params[:]
    both = set(layout.slope[0]) | set(layout.slope[1])
    sets = [(set(layout.slope[0]), both)]
    if layout.configural:
        sets = [(set(layout.slope[g]), set(layout.slope[g])) for g in (0, 1)]
    for decide, indexes in sets:
        if sum(result[k] for k in decide) < 0:
            for k in indexes:
                result[k] = -result[k]
            if layout.mean is not None and not layout.configural:
                result[layout.mean] = -result[layout.mean]
    return result


def _fit(
    groups: tuple[_Group, _Group], items: int, layout: _Layout, start: list[float], covariance: bool
) -> _Fit:
    model = _MultiGroupModel(groups, items, layout)
    params, loglik, _, converged = bfgs_maximize(model.evaluate, start)
    params = _orient(layout, params)
    loglik = model.evaluate(params)[0]
    inverse = None
    if covariance and converged:
        hessian = central_hessian(model.evaluate, params)
        inverse = invert_matrix([[-v for v in row] for row in hessian])
        if inverse is not None and any(inverse[i][i] <= 0 for i in range(len(params))):
            inverse = None
    return _Fit(params, loglik, converged, inverse)


def _values(layout: _Layout, fit: _Fit) -> tuple[list[list[float]], list[list[float]]]:
    slopes = [[fit.params[k] for k in layout.slope[g]] for g in (0, 1)]
    intercepts = [[fit.params[k] for k in layout.intercept[g]] for g in (0, 1)]
    return slopes, intercepts


def _binary(value: str, subject: str, item: str) -> int:
    try:
        number = Fraction(value.strip())
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError(f"Item {item} for {subject} is {value!r}; it must be 0 or 1.") from error
    if number not in (0, 1):
        raise ValueError(
            f"Item {item} for {subject} is {value!r}; these models need items scored 0 or 1."
        )
    return int(number)


def analyze_invariance(
    data: ItemScoreSet, groups: Mapping[str, str], setup: DifSetup
) -> InvarianceResult:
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
    if len(items) < MIN_ITEMS:
        raise ValueError(
            f"{len(items)} item(s) left; a 2PL needs at least {MIN_ITEMS} items to be identified."
        )
    index = {item: j for j, item in enumerate(items)}
    responses: dict[str, list[int | None]] = {}
    for score in kept:
        row = responses.setdefault(score.subject_id, [None] * len(items))
        row[index[score.item_id]] = _binary(score.value, score.subject_id, score.item_id)
    wanted = (setup.reference, setup.focal)
    scored = set(responses) | set(data.subjects)
    without_group = sum(1 for s in scored if s not in groups)
    other = sum(1 for s in scored if s in groups and groups[s] not in wanted)
    without_scores = sum(1 for s, g in groups.items() if g in wanted and s not in responses)
    members = [[s for s in responses if groups.get(s) == name] for name in wanted]
    for name, subjects in zip(wanted, members, strict=True):
        if len(subjects) < MIN_GROUP:
            raise ValueError(
                f"Only {len(subjects)} subjects with scores in group {name!r}; at least "
                f"{MIN_GROUP} are needed, and stable 2PL estimates usually need a few hundred."
            )
    shares: list[list[float]] = []
    for name, subjects in zip(wanted, members, strict=True):
        group_shares: list[float] = []
        for j, item in enumerate(items):
            observed = [responses[s][j] for s in subjects if responses[s][j] is not None]
            ones = sum(v for v in observed if v is not None)
            if not observed:
                raise ValueError(
                    f"Item {item} has no scores in group {name!r}, so it cannot be fitted "
                    f"there; leave it out with --exclude-item {item}."
                )
            if ones in (0, len(observed)):
                level = "1" if ones else "0"
                raise ValueError(
                    f"Item {item} is {level} for every {name} subject who has it, so it cannot "
                    f"be fitted in that group; leave it out with --exclude-item {item}."
                )
            group_shares.append(ones / len(observed))
        shares.append(group_shares)
    built: list[_Group] = []
    for subjects in members:
        grouped: dict[Row, int] = {}
        for s in subjects:
            key = tuple((j, x) for j, x in enumerate(responses[s]) if x is not None)
            grouped[key] = grouped.get(key, 0) + 1
        built.append(_Group(tuple(grouped), tuple(grouped.values())))
    two = (built[0], built[1])
    n_items = len(items)
    n_subjects = len(members[0]) + len(members[1])
    partial = sum(1 for subjects in members for s in subjects if None in responses[s])

    configural_layout = _layout("configural", n_items)
    starts = [[log(p / (1 - p)) * 0.6 for p in group_shares] for group_shares in shares]
    configural = _fit(
        two,
        n_items,
        configural_layout,
        _start(configural_layout, [[1.0] * n_items] * 2, starts, 0.0, 0.0),
        False,
    )
    slopes, intercepts = _values(configural_layout, configural)
    metric_layout = _layout("metric", n_items)
    metric = _fit(
        two, n_items, metric_layout, _start(metric_layout, slopes, intercepts, 0.0, 0.0), False
    )
    slopes, intercepts = _values(metric_layout, metric)
    scalar_layout = _layout("scalar", n_items)
    scalar = _fit(
        two, n_items, scalar_layout, _start(scalar_layout, slopes, intercepts, 0.0, 0.0), True
    )
    assert scalar_layout.mean is not None and scalar_layout.log_sd is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
    mean = scalar.params[scalar_layout.mean]
    log_sd = scalar.params[scalar_layout.log_sd]
    slopes, intercepts = _values(scalar_layout, scalar)

    def refit(free: frozenset[int], covariance: bool = False) -> tuple[_Layout, _Fit]:
        layout = _layout("scalar", n_items, free)
        start = _start(layout, slopes, intercepts, mean, log_sd)
        return layout, _fit(two, n_items, layout, start, covariance)

    # Stage 1: each item against all others as anchors.
    first = [refit(frozenset({j})) for j in range(n_items)]
    first_p = holm_adjusted(
        tuple(
            chi2_survival(max(2 * (fit.log_likelihood - scalar.log_likelihood), 0.0), 2)
            for _, fit in first
        )
    )
    flagged = frozenset(j for j, p in enumerate(first_p) if p < LEVEL)
    anchor_count = n_items - len(flagged)
    # The base model frees the flagged items; with fewer than 2 anchors, mu and sigma are not
    # identified. Stage 2 (one purification step) needs 3 anchors: freeing one of only 2
    # anchors leaves a model as general as the configural one, so its test cannot single
    # out either anchor.
    base: tuple[_Layout, _Fit] | None = None
    if not flagged:
        base = (scalar_layout, scalar)
    elif anchor_count >= MIN_ANCHORS_MEAN:
        base = refit(flagged, True)
    purified = bool(flagged) and anchor_count >= MIN_ANCHORS_TESTS
    tested: list[tuple[_Layout, _Fit, float]] = []
    for j in range(n_items):
        if not purified or base is None:
            layout, fit = first[j]
            tested.append((layout, fit, 2 * (fit.log_likelihood - scalar.log_likelihood)))
            continue
        base_layout, base_fit = base
        if j in flagged:
            constrained = refit(flagged - {j})[1]
            tested.append(
                (
                    base_layout,
                    base_fit,
                    2 * (base_fit.log_likelihood - constrained.log_likelihood),
                )
            )
        else:
            layout, fit = refit(flagged | {j})
            tested.append((layout, fit, 2 * (fit.log_likelihood - base_fit.log_likelihood)))
    tests = [t for _, _, t in tested]
    p_values = [chi2_survival(max(t, 0.0), 2) for t in tests]
    adjusted = holm_adjusted(tuple(p_values))
    results: list[InvarianceItem] = []
    for j, ((layout, fit, chi2), p, p_holm) in enumerate(
        zip(tested, p_values, adjusted, strict=True)
    ):
        item_slopes, item_intercepts = _values(layout, fit)
        ref_a, ref_c = item_slopes[0][j], item_intercepts[0][j]
        foc_a, foc_c = item_slopes[1][j], item_intercepts[1][j]
        assert layout.mean is not None and layout.log_sd is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
        signed, unsigned = _differences(
            (ref_a, ref_c), (foc_a, foc_c), fit.params[layout.mean], exp(fit.params[layout.log_sd])
        )
        results.append(
            InvarianceItem(
                item=items[j],
                reference_share=shares[0][j],
                focal_share=shares[1][j],
                reference_a=ref_a,
                reference_b=-ref_c / ref_a,
                focal_a=foc_a,
                focal_b=-foc_c / foc_a,
                chi2=max(chi2, 0.0),
                p_value=p,
                p_holm=p_holm,
                signed_difference=signed,
                unsigned_difference=unsigned,
                converged=fit.converged,
            )
        )

    models = [
        _model("Configural (a and b free)", configural, configural_layout.size, n_subjects),
        _model("Metric (equal a)", metric, metric_layout.size, n_subjects),
        _model("Scalar (equal a and b)", scalar, scalar_layout.size, n_subjects),
    ]
    df = n_items - 1
    metric_chi2 = 2 * (configural.log_likelihood - metric.log_likelihood)
    scalar_chi2 = 2 * (metric.log_likelihood - scalar.log_likelihood)
    metric_test = LevelTest(
        "Metric against configural",
        max(metric_chi2, 0.0),
        df,
        chi2_survival(max(metric_chi2, 0.0), df),
    )
    scalar_test = LevelTest(
        "Scalar against metric",
        max(scalar_chi2, 0.0),
        df,
        chi2_survival(max(scalar_chi2, 0.0), df),
    )
    converged = (
        all(m.converged for m in models)
        and (base is None or base[1].converged)
        and all(i.converged for i in results)
    )
    comparable = (
        converged
        and metric_test.p_value >= LEVEL
        and scalar_test.p_value >= LEVEL
        and all(i.p_holm >= LEVEL for i in results)
    )
    # The group comparison uses the anchor items only.
    focal_mean = focal_sd = mean_se = sd_se = None
    if base is not None and base[1].converged:
        base_layout, base_fit = base
        assert base_layout.mean is not None and base_layout.log_sd is not None  # noqa: S101 - type narrowing of a checked invariant, not input validation (DR-0042)
        focal_mean = base_fit.params[base_layout.mean]
        log_sd = base_fit.params[base_layout.log_sd]
        focal_sd = exp(log_sd)
        if base_fit.covariance is not None:
            covariance = base_fit.covariance
            mean_se = sqrt(covariance[base_layout.mean][base_layout.mean])
            sd_se = focal_sd * sqrt(covariance[base_layout.log_sd][base_layout.log_sd])
    return InvarianceResult(
        label=data.label,
        setup=setup,
        reference_subjects=len(members[0]),
        focal_subjects=len(members[1]),
        other_group=other,
        without_group=without_group,
        without_scores=without_scores,
        partial_subjects=partial,
        blank_scores=data.blank_scores,
        configural=models[0],
        metric=models[1],
        scalar=models[2],
        metric_test=metric_test,
        scalar_test=scalar_test,
        focal_mean=focal_mean,
        focal_mean_se=mean_se,
        focal_sd=focal_sd,
        focal_sd_se=sd_se,
        converged=converged,
        comparable=comparable,
        anchors=tuple(item for j, item in enumerate(items) if j not in flagged),
        purified=purified,
        items=tuple(results),
        notes=_notes(partial),
        warnings=_warnings(
            setup,
            len(members[0]),
            len(members[1]),
            models,
            results,
            (metric_chi2, scalar_chi2, *tests),
            anchor_count if flagged else None,
        ),
    )


def _differences(
    reference: tuple[float, float], focal: tuple[float, float], mean: float, sd: float
) -> tuple[float, float]:
    """Focal minus reference P(1) at the same ability, averaged over focal abilities."""
    nodes, weights = gauss_hermite_normal(POINTS)
    signed = unsigned = 0.0
    for z, w in zip(nodes, weights, strict=True):
        theta = mean + sd * z
        gap = sigmoid(focal[0] * theta + focal[1]) - sigmoid(reference[0] * theta + reference[1])
        signed += w * gap
        unsigned += w * abs(gap)
    return signed, unsigned


def _model(name: str, fit: _Fit, size: int, n: int) -> GroupModel:
    return GroupModel(
        name=name,
        parameters=size,
        log_likelihood=fit.log_likelihood,
        aic=-2 * fit.log_likelihood + 2 * size,
        bic=-2 * fit.log_likelihood + size * log(n),
        converged=fit.converged,
    )


def _notes(partial: int) -> tuple[str, ...]:
    notes = [
        "Items are tested in two stages: first each against all others as anchors, then, "
        "after items flagged in the first stage are freed, each against the remaining "
        "anchors. One purification step reduces, but does not remove, the risk that DIF in "
        "some items masks or mimics DIF in others.",
        "A test that does not reject is not proof of invariance: with few subjects, real "
        "differences go undetected.",
        "Both groups are assumed to share one ability dimension with items independent given "
        "ability; neither is tested here.",
    ]
    if partial:
        notes.append(
            f"{partial} subjects lack some items; their missing responses are treated as "
            "missing at random."
        )
    return tuple(notes)


def _warnings(
    setup: DifSetup,
    reference: int,
    focal: int,
    models: Sequence[GroupModel],
    items: Sequence[InvarianceItem],
    statistics: Sequence[float],
    anchors_left: int | None,
) -> tuple[str, ...]:
    warnings: list[str] = []
    if anchors_left is not None and anchors_left < MIN_ANCHORS_TESTS:
        mean = (
            " and the groups' mean and SD cannot be estimated"
            if anchors_left < MIN_ANCHORS_MEAN
            else ""
        )
        warnings.append(
            f"Only {anchors_left} items were not flagged in the first stage, too few anchors "
            "to test items against: the item results are first-stage tests, each against all "
            f"other items as anchors, which are themselves suspect{mean}. Differences this "
            "widespread may reflect a difference in what the items measure rather than in "
            "single items."
        )
    for name, count in ((setup.reference, reference), (setup.focal, focal)):
        if count < FEW_SUBJECTS:
            warnings.append(
                f"Only {count} subjects in group {name!r}: fewer than {FEW_SUBJECTS}, so 2PL "
                "estimates are unstable and the tests have little power."
            )
    failed = [m.name for m in models if not m.converged]
    failed += [f"item {i.item}" for i in items if not i.converged]
    if failed:
        warnings.append(
            "These fits did not converge: "
            + ", ".join(failed[:10])
            + "; the group comparison is not treated as supported."
        )
    if any(value < -1e-6 for value in statistics):
        warnings.append(
            "A more general model fitted worse than the model nested in it, which cannot "
            "happen at the optimum: a fit failed, so treat the tests with caution."
        )
    return tuple(warnings)


class StatisticalInvarianceAnalyzer:
    def analyze(
        self, data: ItemScoreSet, groups: Mapping[str, str], setup: DifSetup
    ) -> InvarianceResult:
        return analyze_invariance(data, groups, setup)
