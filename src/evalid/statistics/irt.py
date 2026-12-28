"""Rasch and two-parameter logistic IRT by marginal maximum likelihood (DR-0025).

theta ~ N(0, 1) is integrated by Gauss-Hermite quadrature; the marginal log-likelihood is
maximised by BFGS with an analytic gradient on the slope-intercept scale (a*theta + c,
b = -c/a); standard errors come from a central-difference Hessian of that gradient.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import exp, inf, isfinite, log, log1p, pi, sqrt

from evalid.domain.irt import InformationPoint, IrtResult, IrtSetup, ItemEstimate, ModelFit
from evalid.domain.item_analysis import ItemScoreSet
from evalid.statistics.distributions import chi2_survival

POINTS = 21  # R ltm's default
MIN_ITEMS = 3
MIN_SUBJECTS = 10
FEW_RASCH = 100
FEW_TWO_PL = 200
LOW_DISCRIMINATION = 0.65  # Baker (2001): "low" or below
FAR_DIFFICULTY = 3.0
UNSTABLE_A, UNSTABLE_B = 4.0, 6.0
GRID = (-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0)
GRADIENT_TOLERANCE = 1e-6
STALL_TOLERANCE = 1e-4  # gradient accepted once the log-likelihood stops improving
MAX_ITERATIONS = 1000

Responses = tuple[int | None, ...]


def gauss_hermite_normal(points: int) -> tuple[list[float], list[float]]:
    """Gauss-Hermite nodes and weights for the standard normal density (weights sum to 1).

    Roots of the Hermite polynomials by Newton's method (Press et al., gauher).
    """
    nodes = [0.0] * points
    weights = [0.0] * points
    z = pp = 0.0
    for i in range((points + 1) // 2):
        if i == 0:
            z = sqrt(2 * points + 1) - 1.85575 * (2 * points + 1) ** (-0.16667)
        elif i == 1:
            z -= 1.14 * points**0.426 / z
        elif i == 2:
            z = 1.86 * z - 0.86 * nodes[0]
        elif i == 3:
            z = 1.91 * z - 0.91 * nodes[1]
        else:
            z = 2.0 * z - nodes[i - 2]
        for _ in range(100):
            p1, p2 = pi**-0.25, 0.0
            for j in range(points):
                p1, p2 = z * sqrt(2 / (j + 1)) * p1 - sqrt(j / (j + 1)) * p2, p1
            pp = sqrt(2 * points) * p2
            previous, z = z, z - p1 / pp
            if abs(z - previous) <= 3e-14:
                break
        nodes[i], nodes[points - 1 - i] = z, -z
        weights[i] = weights[points - 1 - i] = 2 / (pp * pp)
    return [x * sqrt(2) for x in nodes], [w / sqrt(pi) for w in weights]


def log_sigmoid(z: float) -> float:
    return -log1p(exp(-z)) if z >= 0 else z - log1p(exp(z))


def sigmoid(z: float) -> float:
    return 1 / (1 + exp(-z)) if z >= 0 else exp(z) / (1 + exp(z))


@dataclass(frozen=True, slots=True)
class _Patterns:
    rows: tuple[tuple[tuple[int, int], ...], ...]  # (item index, response) per observed item
    counts: tuple[int, ...]
    items: int


@dataclass(frozen=True, slots=True)
class _Fit:
    a: list[float]
    c: list[float]
    log_likelihood: float
    covariance: list[list[float]] | None  # of the free parameters
    converged: bool
    max_gradient: float


class _Model:
    """Marginal likelihood for one parameterisation: free (2PL) or common (Rasch) slopes."""

    def __init__(self, data: _Patterns, common: bool, points: int) -> None:
        self.data = data
        self.common = common
        self.nodes, self.weights = gauss_hermite_normal(points)
        self.log_weights = [log(w) for w in self.weights]

    def size(self) -> int:
        return self.data.items + (1 if self.common else self.data.items)

    def unpack(self, params: Sequence[float]) -> tuple[list[float], list[float]]:
        items = self.data.items
        if self.common:
            return [params[0]] * items, list(params[1:])
        return list(params[:items]), list(params[items:])

    def evaluate(self, params: Sequence[float]) -> tuple[float, list[float]]:
        """Log-likelihood and its gradient."""
        a, c = self.unpack(params)
        nodes = self.nodes
        q_range = range(len(nodes))
        log_p = [[log_sigmoid(a[j] * t + c[j]) for t in nodes] for j in range(self.data.items)]
        log_q = [[log_sigmoid(-(a[j] * t + c[j])) for t in nodes] for j in range(self.data.items)]
        expected_n = [[0.0] * len(nodes) for _ in range(self.data.items)]
        expected_s = [[0.0] * len(nodes) for _ in range(self.data.items)]
        loglik = 0.0
        for row, count in zip(self.data.rows, self.data.counts, strict=True):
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
        grad_a = [0.0] * self.data.items
        grad_c = [0.0] * self.data.items
        for j in range(self.data.items):
            for q, t in enumerate(nodes):
                residual = expected_s[j][q] - expected_n[j][q] * exp(log_p[j][q])
                grad_c[j] += residual
                grad_a[j] += residual * t
        slopes = [sum(grad_a)] if self.common else grad_a
        return loglik, slopes + grad_c


def invert_matrix(matrix: list[list[float]]) -> list[list[float]] | None:
    size = len(matrix)
    work = [row[:] + [1.0 if i == j else 0.0 for j in range(size)] for i, row in enumerate(matrix)]
    for col in range(size):
        pivot = max(range(col, size), key=lambda r: abs(work[r][col]))
        if abs(work[pivot][col]) < 1e-12:
            return None
        work[col], work[pivot] = work[pivot], work[col]
        head = work[col][col]
        work[col] = [v / head for v in work[col]]
        for r in range(size):
            if r != col and work[r][col] != 0.0:
                factor = work[r][col]
                work[r] = [v - factor * h for v, h in zip(work[r], work[col], strict=True)]
    return [row[size:] for row in work]


Evaluate = Callable[[list[float]], tuple[float, list[float]]]


def bfgs_maximize(
    evaluate: Evaluate, start: list[float]
) -> tuple[list[float], float, list[float], bool]:
    """Maximise the log-likelihood. Returns parameters, log-likelihood, gradient, converged."""
    x = start[:]
    f, g = evaluate(x)
    size = len(x)
    # First step of length about 0.5, so it cannot leap into the mirror-image basin.
    first = 0.5 / max(1.0, max(abs(v) for v in g))
    h = [[(first if i == j else 0.0) for j in range(size)] for i in range(size)]
    converged = False
    stalled = 0
    for _ in range(MAX_ITERATIONS):
        if max(abs(v) for v in g) < GRADIENT_TOLERANCE:
            converged = True
            break
        direction = [sum(h[i][j] * g[j] for j in range(size)) for i in range(size)]
        slope = sum(d * v for d, v in zip(direction, g, strict=True))
        if slope <= 0:  # not an ascent direction: reset
            first = 0.5 / max(1.0, max(abs(v) for v in g))
            h = [[(first if i == j else 0.0) for j in range(size)] for i in range(size)]
            direction = [first * v for v in g]
            slope = sum(d * v for d, v in zip(direction, g, strict=True))
        step = 1.0
        while True:
            trial = [xi + step * d for xi, d in zip(x, direction, strict=True)]
            f_new, g_new = evaluate(trial)
            if isfinite(f_new) and f_new >= f + 1e-4 * step * slope:
                break
            step /= 2
            if step < 1e-10:
                return x, f, g, max(abs(v) for v in g) < STALL_TOLERANCE
        s = [t - xi for t, xi in zip(trial, x, strict=True)]
        y = [gn - go for gn, go in zip(g_new, g, strict=True)]  # gradient of the log-likelihood
        stalled = stalled + 1 if f_new - f <= 1e-13 * abs(f) else 0
        x, f, g = trial, f_new, g_new
        if stalled >= 3:  # at the floor of floating-point precision
            converged = max(abs(v) for v in g) < STALL_TOLERANCE
            break
        sy = -sum(si * yi for si, yi in zip(s, y, strict=True))  # curvature of -loglik
        if sy > 1e-12:
            neg_y = [-v for v in y]
            hy = [sum(h[i][j] * neg_y[j] for j in range(size)) for i in range(size)]
            yhy = sum(neg_y[i] * hy[i] for i in range(size))
            rho = 1 / sy
            for i in range(size):
                for j in range(size):
                    h[i][j] += (sy + yhy) * rho * rho * s[i] * s[j] - rho * (
                        hy[i] * s[j] + s[i] * hy[j]
                    )
    return x, f, g, converged


def central_hessian(evaluate: Evaluate, x: list[float]) -> list[list[float]]:
    size = len(x)
    columns: list[list[float]] = []
    for k in range(size):
        step = 1e-5 * max(1.0, abs(x[k]))
        up, down = x[:], x[:]
        up[k] += step
        down[k] -= step
        g_up = evaluate(up)[1]
        g_down = evaluate(down)[1]
        columns.append([(u - d) / (2 * step) for u, d in zip(g_up, g_down, strict=True)])
    return [[(columns[i][j] + columns[j][i]) / 2 for j in range(size)] for i in range(size)]


def _fit(data: _Patterns, common: bool, shares: list[float], points: int) -> _Fit:
    model = _Model(data, common, points)
    # Start: slope 1 and intercepts from the logits of the shares, shrunk for theta's spread.
    intercepts = [log(p / (1 - p)) * 0.6 for p in shares]
    start = ([1.0] if common else [1.0] * data.items) + intercepts
    x, loglik, gradient, converged = bfgs_maximize(model.evaluate, start)
    # theta ~ N(0, 1) is symmetric, so (a, c) and (-a, c) fit equally well. Choose the
    # orientation in which a higher ability means a higher chance of scoring 1.
    slopes = x[:1] if common else x[: data.items]
    if sum(slopes) < 0:
        x = [-v for v in slopes] + x[len(slopes) :]
        loglik, gradient = model.evaluate(x)
    covariance = None
    if converged:
        negative = [[-v for v in row] for row in central_hessian(model.evaluate, x)]
        inverse = invert_matrix(negative)
        if inverse is not None and all(inverse[i][i] > 0 for i in range(len(x))):
            covariance = inverse
    a, c = model.unpack(x)
    return _Fit(a, c, loglik, covariance, converged, max(abs(v) for v in gradient))


def _log_posterior(
    theta: float, responses: Responses, a: Sequence[float], b: Sequence[float]
) -> tuple[float, float, float]:
    """Log-posterior under N(0, 1), its derivative and its (negative) second derivative."""
    value, gradient, curvature = -theta * theta / 2, -theta, -1.0
    for x, slope, difficulty in zip(responses, a, b, strict=True):
        if x is None:
            continue
        z = slope * (theta - difficulty)
        p = sigmoid(z)
        value += log_sigmoid(z) if x else log_sigmoid(-z)
        gradient += slope * (x - p)
        curvature -= slope * slope * p * (1 - p)
    return value, gradient, curvature


def map_score(responses: Responses, a: Sequence[float], b: Sequence[float]) -> tuple[float, float]:
    """Empirical Bayes (posterior mode) ability under N(0, 1) and its standard error.

    The log-posterior is strictly concave; Newton steps are halved until it increases.
    """
    theta = 0.0
    value, gradient, curvature = _log_posterior(theta, responses, a, b)
    for _ in range(200):
        step = -gradient / curvature
        while True:
            trial = theta + step
            new = _log_posterior(trial, responses, a, b)
            if new[0] >= value or abs(step) < 1e-14:
                break
            step /= 2
        theta, (value, gradient, curvature) = trial, new
        if abs(step) < 1e-10 and abs(gradient) < 1e-8:
            break
    return theta, sqrt(-1 / curvature)


def pattern_probability(
    responses: Sequence[int], a: Sequence[float], b: Sequence[float], points: int = POINTS
) -> float:
    """Marginal probability of a complete response pattern."""
    nodes, weights = gauss_hermite_normal(points)
    total = 0.0
    for t, w in zip(nodes, weights, strict=True):
        value = w
        for x, slope, difficulty in zip(responses, a, b, strict=True):
            p = sigmoid(slope * (t - difficulty))
            value *= p if x else 1 - p
        total += value
    return total


def _binary(value: str, subject: str, item: str) -> int:
    try:
        number = Fraction(value.strip())
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError(f"Item {item} for {subject} is {value!r}; IRT needs 0 or 1.") from error
    if number not in (0, 1):
        raise ValueError(
            f"Item {item} for {subject} is {value!r}; these IRT models need items scored 0 or 1."
        )
    return int(number)


def analyze_irt(data: ItemScoreSet, setup: IrtSetup, points: int = POINTS) -> IrtResult:
    present = {s.item_id for s in data.scores}
    for name in setup.excluded_items:
        if name not in present:
            raise ValueError(f"--exclude-item {name!r} has no scores in {data.label}.")
    kept = [s for s in data.scores if s.item_id not in setup.excluded_items]
    items = list(dict.fromkeys(s.item_id for s in kept))
    if len(items) < MIN_ITEMS:
        raise ValueError(
            f"{len(items)} item(s) left; the 2PL needs at least {MIN_ITEMS} items to be identified."
        )
    index = {item: j for j, item in enumerate(items)}
    responses: dict[str, list[int | None]] = {}
    for score in kept:
        row = responses.setdefault(score.subject_id, [None] * len(items))
        row[index[score.item_id]] = _binary(score.value, score.subject_id, score.item_id)
    all_subjects = set(responses) | set(data.subjects)
    dropped = len(all_subjects - set(responses))
    if len(responses) < MIN_SUBJECTS:
        raise ValueError(
            f"Only {len(responses)} subjects have scores; IRT needs at least {MIN_SUBJECTS}, "
            "and stable 2PL estimates usually need a few hundred."
        )
    shares: list[float] = []
    for j, item in enumerate(items):
        observed = [row[j] for row in responses.values() if row[j] is not None]
        ones = sum(v for v in observed if v is not None)
        if ones in (0, len(observed)):
            level = "1" if ones else "0"
            raise ValueError(
                f"Item {item} is {level} for all {len(observed)} subjects who have it, so its "
                f"difficulty cannot be estimated; leave it out with --exclude-item {item}."
            )
        shares.append(ones / len(observed))
    grouped: dict[tuple[tuple[int, int], ...], int] = {}
    for row in responses.values():
        key = tuple((j, x) for j, x in enumerate(row) if x is not None)
        grouped[key] = grouped.get(key, 0) + 1
    patterns = _Patterns(tuple(grouped), tuple(grouped.values()), len(items))
    partial = sum(1 for row in responses.values() if any(x is None for x in row))
    n = len(responses)
    rasch_fit = _fit(patterns, True, shares, points)
    two_pl_fit = _fit(patterns, False, shares, points)
    rows = list(responses.values())
    rasch = _model_fit("Rasch", items, shares, rasch_fit, True, n, rows)
    two_pl = _model_fit("2PL", items, shares, two_pl_fit, False, n, rows)
    difference = 2 * (two_pl.log_likelihood - rasch.log_likelihood)
    chi2 = max(difference, 0.0)
    df = len(items) - 1
    trustworthy = (
        difference > -1e-6
        and all(fit.converged and not _unstable(fit) for fit in (rasch, two_pl))
        and rasch.difficulties_defined
    )
    return IrtResult(
        label=data.label,
        subjects=n,
        partial_subjects=partial,
        dropped_subjects=dropped,
        blank_scores=data.blank_scores,
        excluded_scores=len(data.scores) - len(kept),
        rasch=rasch,
        two_pl=two_pl,
        lrt_chi2=chi2,
        lrt_df=df,
        lrt_p=chi2_survival(chi2, df),
        lrt_trustworthy=trustworthy,
        notes=_notes(partial),
        warnings=_warnings(n, rasch, two_pl, difference),
    )


def _model_fit(
    name: str,
    items: list[str],
    shares: list[float],
    fit: _Fit,
    common: bool,
    n: int,
    rows: list[list[int | None]],
) -> ModelFit:
    size = len(items) + (1 if common else len(items))
    estimates: list[ItemEstimate] = []
    for j, item in enumerate(items):
        a, c = fit.a[j], fit.c[j]
        b = -c / a if a != 0 else (inf if c < 0 else -inf)
        a_se = b_se = None
        if fit.covariance is not None:
            ia = 0 if common else j
            ic = (1 if common else len(items)) + j
            var_a, var_c = fit.covariance[ia][ia], fit.covariance[ic][ic]
            cov = fit.covariance[ia][ic]
            a_se = sqrt(var_a)
            variance_b = (var_c + b * b * var_a + 2 * b * cov) / (a * a)
            b_se = sqrt(variance_b) if variance_b > 0 else None
        estimates.append(
            ItemEstimate(item, shares[j], a, a_se, b, b_se, () if common else _flags(a, b))
        )
    a_values = fit.a
    b_values = [e.difficulty for e in estimates]
    information = tuple(_information(theta, a_values, b_values) for theta in GRID)
    scores = [map_score(tuple(row), a_values, b_values) for row in rows]
    thetas = [t for t, _ in scores]
    mean = sum(thetas) / n
    spread = sum((t - mean) ** 2 for t in thetas) / (n - 1)
    error = sum(se * se for _, se in scores) / n
    return ModelFit(
        name=name,
        items=tuple(estimates),
        log_likelihood=fit.log_likelihood,
        parameters=size,
        aic=-2 * fit.log_likelihood + 2 * size,
        bic=-2 * fit.log_likelihood + size * log(n),
        converged=fit.converged,
        max_gradient=fit.max_gradient,
        reliability=spread / (spread + error),
        difficulties_defined=_defined(estimates, common),
        information=information,
    )


def _defined(estimates: Sequence[ItemEstimate], common: bool) -> bool:
    if not common:
        return True
    slope, se = estimates[0].discrimination, estimates[0].discrimination_se
    return abs(slope) > 1e-6 and (se is None or abs(slope) >= 2 * se)


def _information(theta: float, a: Sequence[float], b: Sequence[float]) -> InformationPoint:
    total = 0.0
    for slope, difficulty in zip(a, b, strict=True):
        p = sigmoid(slope * (theta - difficulty))
        total += slope * slope * p * (1 - p)
    return InformationPoint(theta, total, 1 / sqrt(total) if total > 0 else inf)


def _flags(a: float, b: float) -> tuple[str, ...]:
    flags: list[str] = []
    if a < 0:
        flags.append("negative discrimination: scoring 1 goes with lower ability")
    elif a < LOW_DISCRIMINATION:
        flags.append(f"low discrimination (< {LOW_DISCRIMINATION})")
    if abs(b) > FAR_DIFFICULTY:
        flags.append(f"difficulty outside +/-{FAR_DIFFICULTY:g}: little information here")
    return tuple(flags)


def _notes(partial: int) -> tuple[str, ...]:
    notes = [
        "Both models assume one ability explains the items (unidimensionality) and that items "
        "are independent given ability (local independence); neither is tested here.",
        "The ability scale is set by this sample (mean 0, SD 1), so difficulties and scores are "
        "not comparable across runs without linking.",
        "The likelihood-ratio test asks whether items differ in discrimination; it does not "
        "test whether either model fits.",
    ]
    if partial:
        notes.append(
            f"{partial} subjects lack some items; their missing responses are treated as "
            "missing at random and left out of their likelihood."
        )
    return tuple(notes)


def _unstable(fit: ModelFit) -> list[str]:
    return [
        item.item
        for item in fit.items
        if abs(item.discrimination) > UNSTABLE_A
        or (fit.difficulties_defined and abs(item.difficulty) > UNSTABLE_B)
    ]


def _warnings(n: int, rasch: ModelFit, two_pl: ModelFit, difference: float) -> tuple[str, ...]:
    warnings: list[str] = []
    if n < FEW_RASCH:
        warnings.append(
            f"Only {n} subjects: fewer than {FEW_RASCH}, so even Rasch estimates are imprecise."
        )
    if n < FEW_TWO_PL:
        warnings.append(
            f"Only {n} subjects: fewer than {FEW_TWO_PL}, so 2PL discriminations are unstable."
        )
    for fit in (rasch, two_pl):
        if not fit.converged:
            warnings.append(
                f"The {fit.name} fit did not converge (largest gradient "
                f"{fit.max_gradient:.2g}); treat its estimates as unreliable."
            )
        elif any(item.difficulty_se is None for item in fit.items):
            warnings.append(f"The {fit.name} standard errors could not be computed.")
        unstable = _unstable(fit)
        if unstable:
            warnings.append(
                f"{fit.name} estimates for {', '.join(unstable[:10])} are extreme and unstable: "
                "the item is nearly always or never passed, or it splits subjects almost "
                "perfectly at one ability level."
            )
    if not rasch.difficulties_defined:
        warnings.append(
            "The Rasch common discrimination is indistinguishable from zero (less than twice "
            "its standard error), so Rasch difficulties are undefined and not shown; the items "
            "may not measure one ability in the same direction."
        )
    if difference < -1e-6:
        warnings.append(
            "The 2PL log-likelihood is below the Rasch one, which cannot happen at the optimum "
            "because Rasch is a special case: the 2PL fit failed, so the comparison is not shown."
        )
    return tuple(warnings)


class StatisticalIrtAnalyzer:
    def analyze(self, data: ItemScoreSet, setup: IrtSetup) -> IrtResult:
        return analyze_irt(data, setup)
