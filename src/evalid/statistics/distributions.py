"""Standard-library F distribution for interval methods (DR-0006, DR-0018)."""

from math import erfc, exp, isfinite, lgamma, log, sqrt

_TINY = 1e-300


def normal_cdf(z: float) -> float:
    """P(Z <= z) for a standard normal, accurate in the far lower tail. `NormalDist().cdf`
    returns 0 below about -8.3 before Python 3.14."""
    return 0.5 * erfc(-z / sqrt(2))


def regularized_beta(x: float, a: float, b: float) -> float:
    """I_x(a, b) by the continued fraction of Numerical Recipes (Lentz's method)."""
    return _beta_tails(x, 1 - x, a, b)[0]


def _beta_tails(x: float, y: float, a: float, b: float) -> tuple[float, float]:
    """(I_x(a, b), 1 - I_x(a, b)) with y = 1 - x given exactly, so neither tail loses precision."""
    if x <= 0:
        return 0.0, 1.0
    if y <= 0:
        return 1.0, 0.0
    front = exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log(y))
    if x < (a + 1) / (a + b + 2):
        lower = front * _beta_fraction(x, a, b) / a
        return lower, 1 - lower
    upper = front * _beta_fraction(y, b, a) / b
    return 1 - upper, upper


def _beta_fraction(x: float, a: float, b: float) -> float:
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > _TINY else _TINY)
    result = d
    for m in range(1, 3000):
        for numerator in (
            m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
            -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)),
        ):
            d = 1 + numerator * d
            d = 1 / (d if abs(d) > _TINY else _TINY)
            c = 1 + numerator / c
            c = c if abs(c) > _TINY else _TINY
            result *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return result


def f_tails(value: float, numerator_df: float, denominator_df: float) -> tuple[float, float]:
    """(P(F <= value), P(F > value)), each computed without cancellation."""
    if value <= 0:
        return 0.0, 1.0
    scaled = numerator_df * value
    total = scaled + denominator_df
    return _beta_tails(scaled / total, denominator_df / total, numerator_df / 2, denominator_df / 2)


def f_cdf(value: float, numerator_df: float, denominator_df: float) -> float:
    return f_tails(value, numerator_df, denominator_df)[0]


def f_quantile(probability: float, numerator_df: float, denominator_df: float) -> float:
    """The F value with the given lower-tail probability, by bisection on log F.

    Upper quantiles are matched on the upper tail, so tiny tail areas and very large F
    values keep their relative precision. Raises ValueError when no finite answer exists.
    """
    if not 0 < probability < 1:
        raise ValueError("The probability must be between 0 and 1.")
    if not (numerator_df > 0 and denominator_df > 0 and isfinite(numerator_df + denominator_df)):
        raise ValueError("The F distribution needs positive, finite degrees of freedom.")
    use_upper = probability > 0.5
    target = 1 - probability if use_upper else probability
    low, high = log(1e-300), log(1e300)

    def below(log_value: float) -> bool:
        lower, upper = f_tails(exp(log_value), numerator_df, denominator_df)
        return upper > target if use_upper else lower < target

    if below(high) or not below(low):
        raise ValueError("The F quantile is outside the representable range.")
    for _ in range(400):
        middle = (low + high) / 2
        if below(middle):
            low = middle
        else:
            high = middle
        if high - low < 1e-15:
            break
    return exp((low + high) / 2)


def t_quantile(probability: float, df: float) -> float:
    """Student t quantile, from t squared being F with 1 and df degrees of freedom."""
    if probability == 0.5:
        return 0.0
    magnitude = sqrt(f_quantile(abs(2 * probability - 1), 1, df))
    return magnitude if probability > 0.5 else -magnitude


def t_two_sided_p(statistic: float, df: float) -> float:
    """Two-sided p-value of a t statistic."""
    return f_tails(statistic * statistic, 1, df)[1]


LARGE_NONCENTRALITY = 1000.0


def _noncentral_t_normal_approximation(t: float, df: float, ncp: float) -> float:
    """Abramowitz & Stegun 26.7.10."""
    if not isfinite(t * t):
        return 1.0
    z = (t * (1 - 1 / (4 * df)) - ncp) / sqrt(1 + t * t / (2 * df))
    return normal_cdf(z)


def noncentral_t_cdf(t: float, df: float, ncp: float) -> float:
    """P(T <= t) for the noncentral t distribution: Lenth's (1989, AS 243) series,

        F = Phi(-ncp) + 1/2 sum_j [P_j I_x(j + 1/2, df/2) + Q_j I_x(j + 1, df/2)],

    with x = t^2 / (t^2 + df), P_j Poisson(ncp^2 / 2) weights and Q_j their half-integer
    counterparts. It is summed outward from the Poisson mode, with the incomplete-beta
    recurrence I_x(a + 1, b) = I_x(a, b) - x^a (1 - x)^b / (a B(a, b)), so large
    noncentralities lose nothing to underflow. Negative t uses F(t) = 1 - F(-t; -ncp).

    The series needs work in proportion to |ncp|. Beyond LARGE_NONCENTRALITY, or when t^2
    overflows, the normal approximation of Abramowitz & Stegun 26.7.10 is used instead. There
    its CDF error is up to about 0.02 at 5 df, 0.003 at 300 df and 1e-4 at 100,000 df, which
    moves an interval bound for a noncentrality of 1000 or more by about 2% at most.
    """
    if t < 0:
        return 1.0 - noncentral_t_cdf(-t, df, -ncp)
    normal = normal_cdf(-ncp)
    if t * t == 0:
        return normal
    if abs(ncp) > LARGE_NONCENTRALITY or not isfinite(t * t):
        return _noncentral_t_normal_approximation(t, df, ncp)
    x, y = t * t / (t * t + df), df / (t * t + df)
    b = df / 2
    half = ncp * ncp / 2
    if half == 0:
        return min(1.0, normal + 0.5 * _beta_tails(x, y, 0.5, b)[0])
    log_x, log_y, log_half = log(x), log(y), log(half)
    q_scale = ncp / sqrt(2)

    def step(a: float) -> float:
        """x^a (1 - x)^b / (a B(a, b)): the drop from I_x(a, b) to I_x(a + 1, b)."""
        return exp(a * log_x + b * log_y - log(a) + lgamma(a + b) - lgamma(a) - lgamma(b))

    def term(j: int, p_beta: float, q_beta: float) -> tuple[float, float]:
        p_weight = exp(-half + j * log_half - lgamma(j + 1))
        q_weight = abs(q_scale) * exp(-half + j * log_half - lgamma(j + 1.5))
        value = p_weight * p_beta + (q_weight if q_scale > 0 else -q_weight) * q_beta
        return value, p_weight + q_weight

    mode = int(half)
    start_p = _beta_tails(x, y, mode + 0.5, b)[0]
    start_q = _beta_tails(x, y, mode + 1.0, b)[0]
    total, _ = term(mode, start_p, start_q)
    p_beta, q_beta, j = start_p, start_q, mode
    while True:
        p_beta = max(0.0, p_beta - step(j + 0.5))
        q_beta = max(0.0, q_beta - step(j + 1.0))
        j += 1
        value, weight = term(j, p_beta, q_beta)
        total += value
        if weight < 1e-18 or (p_beta == 0 and q_beta == 0):
            break
    p_beta, q_beta, j = start_p, start_q, mode
    while j > 0:
        j -= 1
        p_beta = min(1.0, p_beta + step(j + 0.5))
        q_beta = min(1.0, q_beta + step(j + 1.0))
        value, weight = term(j, p_beta, q_beta)
        total += value
        if weight < 1e-18:
            break
    return min(1.0, max(0.0, normal + 0.5 * total))


LARGE_F_NONCENTRALITY = 1e4


def _noncentral_f_normal_approximation(
    value: float, numerator_df: float, denominator_df: float, ncp: float
) -> float:
    """Abramowitz & Stegun 26.6.27 (a cube-root normal approximation)."""
    shifted = numerator_df + ncp
    b = 2 * (numerator_df + 2 * ncp) / (9 * shifted * shifted)
    c = 2 / (9 * denominator_df)
    root = (numerator_df * value / shifted) ** (1 / 3)
    return normal_cdf((root * (1 - c) - (1 - b)) / sqrt(b + root * root * c))


def noncentral_f_cdf(value: float, numerator_df: float, denominator_df: float, ncp: float) -> float:
    """P(F <= value) for the noncentral F distribution: the Poisson mixture

        F = sum_j Pois(j; ncp / 2) I_x(d1 / 2 + j, d2 / 2),  x = d1 value / (d1 value + d2),

    summed outward from the Poisson mode with the incomplete-beta recurrence
    I_x(a + 1, b) = I_x(a, b) - x^a (1 - x)^b / (a B(a, b)), as for the noncentral t. Its work
    grows with the square root of the noncentrality, so beyond LARGE_F_NONCENTRALITY the
    normal approximation of Abramowitz & Stegun 26.6.27 is used instead; its CDF error there
    is below 0.003 (checked against SciPy for 1 to 8 and 5 to 10,000 df). The series is
    accurate to about 1e-11 in absolute terms, not relative: values far in a tail (below
    about 1e-12) are not reliable digits.
    """
    if value <= 0:
        return 0.0
    half = ncp / 2
    if half == 0:
        return f_cdf(value, numerator_df, denominator_df)
    if ncp > LARGE_F_NONCENTRALITY:
        return _noncentral_f_normal_approximation(value, numerator_df, denominator_df, ncp)
    scaled = numerator_df * value
    total = scaled + denominator_df
    x, y = scaled / total, denominator_df / total
    a, b = numerator_df / 2, denominator_df / 2
    log_x, log_y, log_half = log(x), log(y), log(half)

    def step(shape: float) -> float:
        """x^a (1 - x)^b / (a B(a, b)) at a = shape: the drop from I_x(a, b) to I_x(a + 1, b)."""
        return exp(
            shape * log_x + b * log_y - log(shape) + lgamma(shape + b) - lgamma(shape) - lgamma(b)
        )

    def weight(j: int) -> float:
        return exp(-half + j * log_half - lgamma(j + 1))

    mode = int(half)
    start = _beta_tails(x, y, a + mode, b)[0]
    result = weight(mode) * start
    beta, j = start, mode
    while True:
        beta = max(0.0, beta - step(a + j))
        j += 1
        found = weight(j)
        result += found * beta
        if found < 1e-18 or beta == 0:
            break
    beta, j = start, mode
    while j > 0:
        j -= 1
        beta = min(1.0, beta + step(a + j))
        found = weight(j)
        result += found * beta
        if found < 1e-18:
            break
    return min(1.0, max(0.0, result))


def chi2_survival(value: float, df: float) -> float:
    """P(chi-square with df degrees of freedom > value): the regularized upper gamma Q."""
    if value <= 0:
        return 1.0
    a, x = df / 2, value / 2
    front = exp(a * log(x) - x - lgamma(a))
    if x < a + 1:
        # Series for the lower tail P (Numerical Recipes gser).
        term = total = 1 / a
        denominator = a
        for _ in range(10_000):
            denominator += 1
            term *= x / denominator
            total += term
            if abs(term) < abs(total) * 1e-16:
                break
        return max(0.0, 1 - front * total)
    # Continued fraction for the upper tail Q (Lentz; Numerical Recipes gcf).
    b = x + 1 - a
    c = 1 / _TINY
    d = 1 / b
    result = d
    for i in range(1, 10_000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1 / (d if abs(d) > _TINY else _TINY)
        c = b + an / c
        c = c if abs(c) > _TINY else _TINY
        result *= d * c
        if abs(d * c - 1) < 1e-16:
            break
    return front * result


def chi2_quantile(probability: float, df: float) -> float:
    """Chi-square quantile by bisection on log x, matching the smaller tail for precision."""
    if not 0 < probability < 1:
        raise ValueError("The probability must be between 0 and 1.")
    use_upper = probability > 0.5
    target = 1 - probability if use_upper else probability
    low, high = log(1e-300), log(1e300)
    if not use_upper and 1 - chi2_survival(exp(low), df) >= target:
        return 0.0  # below the smallest positive double we search: the quantile underflows

    def below(log_value: float) -> bool:
        upper = chi2_survival(exp(log_value), df)
        return upper > target if use_upper else 1 - upper < target

    for _ in range(400):
        middle = (low + high) / 2
        if below(middle):
            low = middle
        else:
            high = middle
        if high - low < 1e-14:
            break
    return exp((low + high) / 2)
