# pyright: basic
"""Typed wrappers around the reference libraries used as test oracles (DR-0006).

SciPy and statsmodels ship without complete type information, so their calls are
confined here and every wrapper returns plain floats.
"""

from collections.abc import Sequence
from typing import Any

from scipy import stats
from statsmodels.stats.contingency_tables import mcnemar
from statsmodels.stats.proportion import proportion_confint


def wilson_bounds(successes: int, trials: int, confidence_level: float) -> tuple[float, float]:
    bounds: tuple[float, float] = proportion_confint(  # pyright: ignore[reportAssignmentType]
        successes, trials, alpha=1 - confidence_level, method="wilson"
    )
    return float(bounds[0]), float(bounds[1])


def exact_mcnemar_p_value(table: list[list[int]]) -> float:
    return float(mcnemar(table, exact=True).pvalue)  # pyright: ignore[reportAttributeAccessIssue]


def clopper_pearson_upper(failures: int, trials: int, confidence_level: float) -> float:
    """One-sided exact upper bound on a binomial proportion."""
    if failures == trials:
        return 1.0
    return float(stats.beta.ppf(confidence_level, failures + 1, trials - failures))


def normal_quantile(probability: float) -> float:
    return float(stats.norm.ppf(probability))


def newcombe_method_10(
    both: int, candidate_only: int, baseline_only: int, neither: int, confidence_level: float
) -> tuple[float, float]:
    """Plain transcription of Newcombe (1998) method 10, for cross-checking.

    Notation follows the paper: a = both pass, b = candidate only, c = baseline only,
    d = neither; difference = (b - c) / n.
    """
    a, b, c, d = both, candidate_only, baseline_only, neither
    n = a + b + c + d
    lower1, upper1 = wilson_bounds(a + b, n, confidence_level)
    lower2, upper2 = wilson_bounds(a + c, n, confidence_level)
    p1, p2 = (a + b) / n, (a + c) / n
    margins = (a + b) * (c + d) * (a + c) * (b + d)
    if margins == 0:
        phi = 0.0
    elif a * d > b * c:
        phi = max(a * d - b * c - n / 2, 0) / margins**0.5
    else:
        phi = (a * d - b * c) / margins**0.5
    delta = (
        (p1 - lower1) ** 2 - 2 * phi * (p1 - lower1) * (upper2 - p2) + (upper2 - p2) ** 2
    ) ** 0.5
    epsilon = (
        (upper1 - p1) ** 2 - 2 * phi * (upper1 - p1) * (p2 - lower2) + (p2 - lower2) ** 2
    ) ** 0.5
    return p1 - p2 - delta, p1 - p2 + epsilon


def holm_adjusted(p_values: list[float]) -> list[float]:
    import numpy as np
    from statsmodels.stats.multitest import multipletests

    adjusted = np.asarray(multipletests(p_values, method="holm")[1])
    return [float(value) for value in adjusted]


def fisher_exact_p_value(table: list[list[int]]) -> float:
    return float(stats.fisher_exact(table).pvalue)  # pyright: ignore[reportAttributeAccessIssue]


def independent_interval(
    count1: int, nobs1: int, count2: int, nobs2: int, compare: str, method: str
) -> tuple[float, float]:
    from statsmodels.stats.proportion import confint_proportions_2indep

    low, high = confint_proportions_2indep(
        count1, nobs1, count2, nobs2, compare=compare, method=method
    )
    return float(low), float(high)


def score_ratio_test_statistic(
    count1: int, nobs1: int, count2: int, nobs2: int, ratio: float
) -> float:
    import warnings

    from statsmodels.stats.proportion import test_proportions_2indep

    with warnings.catch_warnings():
        # statsmodels also computes an odds ratio we do not use; it divides by zero at 100%.
        warnings.simplefilter("ignore", RuntimeWarning)
        result = test_proportions_2indep(
            count1, nobs1, count2, nobs2, value=ratio, compare="ratio", method="score"
        )
    return float(result.statistic)  # pyright: ignore[reportAttributeAccessIssue]


def mann_whitney_auc(positives: list[float], negatives: list[float]) -> float:
    """AUC as the Mann-Whitney U of the positives over P * N (ties count one half)."""
    result = stats.mannwhitneyu(positives, negatives, alternative="two-sided")
    statistic = float(result.statistic)  # pyright: ignore[reportAttributeAccessIssue]
    return statistic / (len(positives) * len(negatives))


def cohens_kappa_and_se(table: list[list[int]]) -> tuple[float, float]:
    """Cohen's kappa and its large-sample (non-null) standard error, from statsmodels."""
    import numpy as np
    from statsmodels.stats.inter_rater import cohens_kappa

    result = cohens_kappa(np.array(table))
    return float(result.kappa), float(result.std_kappa)  # pyright: ignore[reportAttributeAccessIssue]


def f_quantile(probability: float, numerator_df: float, denominator_df: float) -> float:
    return float(stats.f.ppf(probability, numerator_df, denominator_df))


def two_way_mean_squares(matrix: list[list[float]]) -> tuple[float, float, float]:
    """(MS_cases, MS_raters, MS_residual) from a statsmodels two-way ANOVA without interaction."""
    import pandas as pd
    from statsmodels.formula.api import ols
    from statsmodels.stats.anova import anova_lm

    frame = pd.DataFrame(
        [
            {"case": f"c{i}", "rater": f"r{j}", "score": value}
            for i, row in enumerate(matrix)
            for j, value in enumerate(row)
        ]
    )
    table = anova_lm(ols("score ~ C(case) + C(rater)", data=frame).fit())
    rows: list[str] = [str(name) for name in table.index]
    values: list[float] = [float(value) for value in table["mean_sq"].to_numpy()]
    mean_squares = dict(zip(rows, values, strict=True))
    return mean_squares["C(case)"], mean_squares["C(rater)"], mean_squares["Residual"]


def t_quantile(probability: float, df: float) -> float:
    """SciPy's Student t quantile."""
    return float(stats.t.ppf(probability, df))


def pearson_p_value(x: list[float], y: list[float]) -> float:
    """SciPy's two-sided p-value for zero Pearson correlation."""
    result: Any = stats.pearsonr(x, y)
    return float(result.pvalue)


def welch_test(a: list[float], b: list[float], confidence_level: float) -> tuple[float, ...]:
    """(t, df, p, lower, upper) from SciPy's Welch test of mean(a) - mean(b)."""
    result: Any = stats.ttest_ind(a, b, equal_var=False)
    interval = result.confidence_interval(confidence_level)
    return (
        float(result.statistic),
        float(result.df),
        float(result.pvalue),
        float(interval.low),
        float(interval.high),
    )


def paired_test(
    after: list[float], before: list[float], confidence_level: float
) -> tuple[float, ...]:
    """(t, df, p, lower, upper) from SciPy's paired t test of after - before."""
    result: Any = stats.ttest_rel(after, before)
    interval = result.confidence_interval(confidence_level)
    return (
        float(result.statistic),
        float(result.df),
        float(result.pvalue),
        float(interval.low),
        float(interval.high),
    )


def t_cdf(value: float, df: float) -> float:
    """SciPy's Student t distribution function."""
    return float(stats.t.cdf(value, df))


def clopper_pearson(successes: int, trials: int, confidence_level: float) -> tuple[float, float]:
    """statsmodels' two-sided exact (beta) interval."""
    bounds: tuple[float, float] = proportion_confint(  # pyright: ignore[reportAssignmentType]
        successes, trials, alpha=1 - confidence_level, method="beta"
    )
    return float(bounds[0]), float(bounds[1])


def chi2_survival(value: float, df: float) -> float:
    """SciPy's chi-square upper tail."""
    return float(stats.chi2.sf(value, df))


def bradley_terry_glm(
    systems: list[str], wins: dict[tuple[str, str], float], reference: str
) -> tuple[dict[str, float], dict[str, float], float]:
    """(strengths, standard errors, deviance) from a statsmodels binomial GLM without intercept.

    wins[(i, j)] is how often i beat j (fractional for half-win ties); one row per pair.
    """
    import numpy as np
    from statsmodels.genmod import families
    from statsmodels.genmod.generalized_linear_model import GLM

    free = [name for name in systems if name != reference]
    rows: list[list[float]] = []
    outcomes: list[list[float]] = []
    for index, first in enumerate(systems):
        for second in systems[index + 1 :]:
            won, lost = wins.get((first, second), 0.0), wins.get((second, first), 0.0)
            if won + lost == 0:
                continue
            rows.append(
                [(name == first) - (name == second) for name in free]  # pyright: ignore[reportUnknownArgumentType]
            )
            outcomes.append([won, lost])
    model = GLM(np.array(outcomes), np.array(rows), family=families.Binomial())
    fit: Any = model.fit(tol=1e-14)  # the default tolerance leaves standard errors ~1e-6 off
    params = [float(value) for value in fit.params]
    errors = [float(value) for value in fit.bse]
    return (
        {reference: 0.0, **dict(zip(free, params, strict=True))},
        {reference: 0.0, **dict(zip(free, errors, strict=True))},
        float(fit.deviance),
    )


def chi2_quantile(probability: float, df: float) -> float:
    """SciPy's chi-square quantile."""
    return float(stats.chi2.ppf(probability, df))


def three_way_mean_squares(cube: list[list[list[float]]]) -> dict[str, float]:
    """Mean squares for p x r x o without replication from statsmodels' anova_lm.

    All two-way interactions are fitted; the residual is the three-way interaction.
    """
    import pandas as pd
    from statsmodels.formula.api import ols
    from statsmodels.stats.anova import anova_lm

    frame = pd.DataFrame(
        [
            {"p": f"p{i}", "r": f"r{j}", "o": f"o{k}", "score": value}
            for i, plane in enumerate(cube)
            for j, row in enumerate(plane)
            for k, value in enumerate(row)
        ]
    )
    model = ols("score ~ C(p) + C(r) + C(o) + C(p):C(r) + C(p):C(o) + C(r):C(o)", data=frame)
    table = anova_lm(model.fit())
    rows: list[str] = [str(name) for name in table.index]
    values: list[float] = [float(value) for value in table["mean_sq"].to_numpy()]
    found = dict(zip(rows, values, strict=True))
    return {
        "p": found["C(p)"],
        "r": found["C(r)"],
        "o": found["C(o)"],
        "pr": found["C(p):C(r)"],
        "po": found["C(p):C(o)"],
        "ro": found["C(r):C(o)"],
        "pro": found["Residual"],
    }


def corrected_item_total(
    matrix: list[list[float]], item: int, confidence_level: float
) -> tuple[float, float, float]:
    """SciPy's Pearson r of one item with the sum of the others, and its Fisher z interval."""
    column = [row[item] for row in matrix]
    rest = [sum(row) - row[item] for row in matrix]
    result: Any = stats.pearsonr(column, rest)
    interval = result.confidence_interval(confidence_level)
    return float(result.statistic), float(interval.low), float(interval.high)


def mantel_haenszel(strata: list[tuple[int, int, int, int]]) -> tuple[float, float, float, float]:
    """statsmodels' StratifiedTable: pooled odds ratio, RBG SE of its log, corrected MH chi2, p.

    Each stratum is (A, B, C, D): reference 1s and 0s, focal 1s and 0s.
    """
    import numpy as np
    from statsmodels.stats.contingency_tables import StratifiedTable

    tables = np.array([[[a, b], [c, d]] for a, b, c, d in strata], dtype=float).transpose(1, 2, 0)
    table: Any = StratifiedTable(tables)
    test: Any = table.test_null_odds(correction=True)
    return (
        float(table.oddsratio_pooled),
        float(table.logodds_pooled_se),
        float(test.statistic),
        float(test.pvalue),
    )


def mantel_haenszel_uncorrected(strata: list[tuple[int, int, int, int]]) -> float:
    """statsmodels' MH chi-square without continuity correction."""
    import numpy as np
    from statsmodels.stats.contingency_tables import StratifiedTable

    tables = np.array([[[a, b], [c, d]] for a, b, c, d in strata], dtype=float).transpose(1, 2, 0)
    table: Any = StratifiedTable(tables)
    return float(table.test_null_odds(correction=False).statistic)


def gauss_hermite_normal(points: int) -> tuple[list[float], list[float]]:
    """NumPy's Gauss-Hermite rule rescaled to the standard normal density."""
    import numpy as np

    nodes, weights = np.polynomial.hermite.hermgauss(points)
    return (
        [float(x) * 2**0.5 for x in nodes],
        [float(w) / float(np.sqrt(np.pi)) for w in weights],
    )


def two_pl_marginal_ml(
    patterns: list[tuple[int, ...]], counts: list[int], points: int
) -> tuple[list[float], list[float], float]:
    """2PL by SciPy: maximise the marginal likelihood, theta ~ N(0, 1), with NumPy's
    Gauss-Hermite rule of `points` nodes (101 is effectively exact here). Returns
    discriminations, difficulties and the log-likelihood.
    """
    import numpy as np
    from scipy import optimize

    x = np.array(patterns, dtype=float)
    n = np.array(counts, dtype=float)
    items = x.shape[1]
    nodes, weights = (np.array(v) for v in gauss_hermite_normal(points))

    def negative_loglik(params: Any) -> float:
        a, c = params[:items], params[items:]
        p = 1 / (1 + np.exp(-(np.outer(nodes, a) + c)))  # nodes x items
        likes = np.prod(np.where(x[:, None, :] == 1, p[None], 1 - p[None]), axis=2)
        return float(-np.sum(n * np.log(likes @ weights)))

    start = np.concatenate([np.ones(items), np.zeros(items)])
    fit: Any = optimize.minimize(
        negative_loglik, start, method="BFGS", options={"gtol": 1e-9, "maxiter": 5000}
    )
    a, c = fit.x[:items], fit.x[items:]
    return [float(v) for v in a], [float(v) for v in -c / a], float(-fit.fun)


def information(theta: float, a: list[float], b: list[float]) -> float:
    """Test information of a 2PL, sum of a^2 p (1 - p), by NumPy."""
    import numpy as np

    slopes, difficulties = np.array(a), np.array(b)
    p = 1 / (1 + np.exp(-slopes * (theta - difficulties)))
    return float(np.sum(slopes**2 * p * (1 - p)))


def multigroup_two_pl(
    reference: Sequence[tuple[int | None, ...]],
    focal: Sequence[tuple[int | None, ...]],
    level: str,
    free: tuple[int, ...] = (),
) -> dict[str, Any]:
    """Two-group 2PL by SciPy, theta_ref ~ N(0, 1), theta_focal ~ N(mu, sigma^2), on NumPy's
    21-point Gauss-Hermite rule. level: configural, metric or scalar; in the scalar model the
    `free` items' slopes and intercepts are free in the focal group. None is a missing
    response and drops out of that subject's likelihood.
    """
    import numpy as np
    from scipy import optimize, special

    ref = np.array([[np.nan if v is None else v for v in row] for row in reference])
    foc = np.array([[np.nan if v is None else v for v in row] for row in focal])
    items = ref.shape[1]
    nodes, weights = (np.array(v) for v in gauss_hermite_normal(21))

    def group_loglik(x: Any, a: Any, c: Any, mu: float, sigma: float) -> float:
        theta = mu + sigma * nodes
        p = special.expit(np.outer(theta, a) + c)
        terms = np.where(x[:, None, :] == 1, p[None], 1 - p[None])
        likes = np.prod(np.where(np.isnan(x)[:, None, :], 1.0, terms), axis=2)
        return float(np.sum(np.log(likes @ weights)))

    def unpack(v: Any) -> tuple[Any, Any, Any, Any, float, float]:
        if level == "configural":
            return (
                v[:items],
                v[items : 2 * items],
                v[2 * items : 3 * items],
                v[3 * items :],
                0.0,
                1.0,
            )
        if level == "metric":
            a = v[:items]
            return a, v[items : 2 * items], a, v[2 * items : 3 * items], 0.0, float(np.exp(v[-1]))
        a, c = v[:items], v[items : 2 * items]
        mu, sigma = float(v[2 * items]), float(np.exp(v[2 * items + 1]))
        a_f, c_f = a.copy(), c.copy()
        for k, item in enumerate(free):
            a_f[item], c_f[item] = v[2 * items + 2 + 2 * k], v[2 * items + 3 + 2 * k]
        return a, c, a_f, c_f, mu, sigma

    def negative(v: Any) -> float:
        a_r, c_r, a_f, c_f, mu, sigma = unpack(v)
        return -(group_loglik(ref, a_r, c_r, 0.0, 1.0) + group_loglik(foc, a_f, c_f, mu, sigma))

    sizes = {"configural": 4 * items, "metric": 3 * items + 1, "scalar": 2 * items + 2}
    start = np.zeros(sizes[level] + 2 * len(free))
    start[:items] = 1.0
    if level == "configural":
        start[2 * items : 3 * items] = 1.0
    for k in range(len(free)):
        start[2 * items + 2 + 2 * k] = 1.0
    fit: Any = optimize.minimize(
        negative, start, method="BFGS", options={"gtol": 1e-9, "maxiter": 10000}
    )
    a_r, c_r, a_f, c_f, mu, sigma = unpack(fit.x)
    return {
        "loglik": float(-fit.fun),
        "a_ref": [float(v) for v in a_r],
        "b_ref": [float(v) for v in -c_r / a_r],
        "a_focal": [float(v) for v in a_f],
        "b_focal": [float(v) for v in -c_f / a_f],
        "mu": mu,
        "sigma": sigma,
    }


def logistic_calibration(
    outcomes: list[int], probabilities: list[float], confidence: float
) -> dict[str, float]:
    """statsmodels GLM (binomial, logit): y ~ 1 + logit(p) for the calibration intercept and
    slope with Wald intervals, and y ~ 1 with offset logit(p) for calibration-in-the-large."""
    import numpy as np
    import pandas as pd
    import statsmodels.formula.api as smf
    from statsmodels.genmod.families import Binomial

    p = np.array(probabilities)
    frame = pd.DataFrame({"y": outcomes, "lp": np.log(p / (1 - p))})
    fit: Any = smf.glm("y ~ lp", data=frame, family=Binomial()).fit()
    ci: Any = fit.conf_int(alpha=1 - confidence)
    large: Any = smf.glm("y ~ 1", data=frame, family=Binomial(), offset=frame["lp"]).fit()
    large_ci: Any = large.conf_int(alpha=1 - confidence)
    return {
        "intercept": float(fit.params["Intercept"]),
        "intercept_lower": float(ci.loc["Intercept", 0]),
        "intercept_upper": float(ci.loc["Intercept", 1]),
        "slope": float(fit.params["lp"]),
        "slope_lower": float(ci.loc["lp", 0]),
        "slope_upper": float(ci.loc["lp", 1]),
        "large": float(large.params["Intercept"]),
        "large_lower": float(large_ci.loc["Intercept", 0]),
        "large_upper": float(large_ci.loc["Intercept", 1]),
    }


def bin_indexes(probabilities: list[float], bins: int) -> list[int]:
    """scikit-learn 1.x calibration_curve binning: np.searchsorted on linspace edges."""
    import numpy as np

    edges = np.linspace(0.0, 1.0, bins + 1)
    return [int(k) for k in np.searchsorted(edges[1:-1], np.array(probabilities))]


def contingency(table: list[list[int]], confidence: float) -> dict[str, Any]:
    """SciPy chi2_contingency (no correction), statsmodels adjusted residuals, and the
    Cramer's V interval by inverting scipy.stats.ncx2 for the noncentrality."""
    import numpy as np
    from scipy import optimize
    from statsmodels.stats.contingency_tables import Table

    observed = np.array(table, dtype=float)
    found: Any = stats.chi2_contingency(observed, correction=False)
    chi2, p, df, expected = found[0], found[1], found[2], found[3]
    n = observed.sum()
    k = min(observed.shape)
    alpha = 1 - confidence

    def cdf(ncp: float) -> float:
        return float(stats.ncx2.cdf(chi2, df, ncp))

    lower_ncp = 0.0
    if float(stats.chi2.cdf(chi2, df)) > 1 - alpha / 2:
        root: Any = optimize.brentq(lambda x: cdf(x) - (1 - alpha / 2), 1e-10, chi2 * 4)
        lower_ncp = float(root)
    top: Any = optimize.brentq(lambda x: cdf(x) - alpha / 2, 1e-10, chi2 * 10 + 100)
    upper_ncp = float(top)
    scale = n * (k - 1)
    resids: Any = Table(observed, shift_zeros=False).standardized_resids
    return {
        "chi2": float(chi2),
        "p": float(p),
        "df": int(df),
        "expected": expected.tolist(),
        "v": float(np.sqrt(chi2 / scale)),
        "v_lower": 0.0 if lower_ncp == 0 else float(np.sqrt((lower_ncp + df) / scale)),
        "v_upper": float(np.sqrt((upper_ncp + df) / scale)),
        "residuals": np.asarray(resids).tolist(),
    }


def t_test(first: Sequence[float], second: Sequence[float], paired: bool) -> dict[str, float]:
    """SciPy ttest_rel or ttest_ind(equal_var=False) for second - first, with its interval."""
    import numpy as np

    a, b = np.array(first, dtype=float), np.array(second, dtype=float)
    found: Any = stats.ttest_rel(b, a) if paired else stats.ttest_ind(b, a, equal_var=False)
    interval: Any = found.confidence_interval(0.95)
    return {
        "t": float(found.statistic),
        "p": float(found.pvalue),
        "df": float(found.df),
        "lower": float(interval.low),
        "upper": float(interval.high),
    }


def noncentral_t_cdf(t: float, df: float, ncp: float) -> float:
    return float(stats.nct.cdf(t, df, ncp))


def noncentrality_interval(t: float, df: float, confidence: float) -> tuple[float, float]:
    """The noncentralities at which t sits at the upper and lower alpha/2 points."""
    from scipy import optimize

    alpha = 1 - confidence

    def solve(target: float) -> float:
        def gap(x: float) -> float:
            return float(stats.nct.cdf(t, df, x)) - target

        low, high = t - 1, t + 1
        while gap(low) < 0:
            low -= 1
        while gap(high) > 0:
            high += 1
        root: Any = optimize.brentq(gap, low, high, xtol=1e-12)
        return float(root)

    return solve(1 - alpha / 2), solve(alpha / 2)


def welch_anova(groups: Sequence[Sequence[float]]) -> dict[str, float]:
    """statsmodels' anova_oneway(use_var="unequal"): Welch's F, its df and p."""
    from statsmodels.stats.oneway import anova_oneway

    found: Any = anova_oneway([list(g) for g in groups], use_var="unequal")
    return {
        "f": float(found.statistic),
        "df1": float(found.df[0]),
        "df2": float(found.df[1]),
        "p": float(found.pvalue),
    }


def noncentral_f_cdf(f: float, df1: float, df2: float, ncp: float) -> float:
    return float(stats.ncf.cdf(f, df1, df2, ncp))


def noncentral_f_quantile(probability: float, df1: float, df2: float, ncp: float) -> float:
    return float(stats.ncf.ppf(probability, df1, df2, ncp))


def eta_squared_interval(
    f: float, df1: float, df2: float, confidence: float
) -> tuple[float, float]:
    """Noncentralities at which f is the upper and lower alpha/2 point of the noncentral F,
    converted by eta^2 = ncp / (ncp + df2)."""
    from scipy import optimize

    alpha = 1 - confidence

    def solve(target: float) -> float:
        def gap(x: float) -> float:
            return float(stats.ncf.cdf(f, df1, df2, x)) - target

        if float(stats.f.cdf(f, df1, df2)) <= target:
            return 0.0
        high = 10.0
        while gap(high) > 0:
            high *= 2
        root: Any = optimize.brentq(gap, 0.0, high, xtol=1e-12)
        return float(root)

    low, high = solve(1 - alpha / 2), solve(alpha / 2)
    return low / (low + df2), high / (high + df2)


def binomial_upper_tail(successes: int, trials: int, probability: float) -> float:
    """SciPy's one-sided exact binomial test, alternative 'greater' (caret's Acc > NIR)."""
    return float(stats.binomtest(successes, trials, probability, alternative="greater").pvalue)


def multiclass_mcc(reference: Sequence[str], predicted: Sequence[str]) -> float:
    """Gorodkin's R_K as a correlation of one-hot matrices (its covariance definition)."""
    import numpy as np

    labels = sorted(set(reference) | set(predicted))
    x = np.array([[float(r == label) for label in labels] for r in reference])
    y = np.array([[float(p == label) for label in labels] for p in predicted])
    x -= x.mean(axis=0)
    y -= y.mean(axis=0)
    return float((x * y).sum() / np.sqrt((x * x).sum() * (y * y).sum()))


def cochrans_q(matrix: list[list[int]]) -> tuple[float, float]:
    """statsmodels' Cochran's Q: the statistic and its chi-square p-value."""
    import numpy as np
    from statsmodels.stats.contingency_tables import cochrans_q as sm_cochrans_q

    result = sm_cochrans_q(np.array(matrix))
    return float(result.statistic), float(result.pvalue)  # pyright: ignore[reportAttributeAccessIssue]


def friedman(matrix: list[list[float]]) -> tuple[float, float]:
    """SciPy's Friedman test (tie-corrected): the statistic and its p-value."""
    columns = list(zip(*matrix, strict=True))
    result = stats.friedmanchisquare(*columns)
    return float(result.statistic), float(result.pvalue)


def anova_rm(matrix: list[list[float]]) -> tuple[float, float, float, float]:
    """statsmodels' AnovaRM for one within factor: F, numerator df, denominator df, p."""
    import pandas as pd
    from statsmodels.stats.anova import AnovaRM

    rows = [
        {"case": str(i), "condition": str(j), "value": value}
        for i, row in enumerate(matrix)
        for j, value in enumerate(row)
    ]
    table: Any = AnovaRM(pd.DataFrame(rows), "value", "case", within=["condition"]).fit()
    line = table.anova_table.iloc[0]
    return (
        float(line["F Value"]),
        float(line["Num DF"]),
        float(line["Den DF"]),
        float(line["Pr > F"]),
    )


def greenhouse_geisser(matrix: list[list[float]]) -> float:
    """Greenhouse-Geisser epsilon from orthonormal contrasts: (sum of eigenvalues)^2 /
    ((k - 1) * sum of squared eigenvalues) of M' S M."""
    import numpy as np

    data = np.array(matrix, dtype=float)
    k = data.shape[1]
    covariance = np.cov(data, rowvar=False)
    helmert = np.zeros((k, k - 1))
    for j in range(1, k):
        helmert[:j, j - 1] = 1.0
        helmert[j, j - 1] = -float(j)
        helmert[:, j - 1] /= np.linalg.norm(helmert[:, j - 1])
    eigenvalues = np.linalg.eigvalsh(helmert.T @ covariance @ helmert)
    return float(eigenvalues.sum() ** 2 / ((k - 1) * (eigenvalues**2).sum()))


def f_survival(value: float, numerator_df: float, denominator_df: float) -> float:
    return float(stats.f.sf(value, numerator_df, denominator_df))


def anova_rm_two_way(cube: list[list[list[float]]]) -> dict[str, tuple[float, float, float, float]]:
    """statsmodels' AnovaRM for two within factors: {effect: (F, df1, df2, p)}, effects
    'a', 'b' and 'a:b'."""
    import pandas as pd
    from statsmodels.stats.anova import AnovaRM

    rows = [
        {"case": str(i), "a": str(j), "b": str(k), "value": value}
        for i, case in enumerate(cube)
        for j, row in enumerate(case)
        for k, value in enumerate(row)
    ]
    table: Any = AnovaRM(pd.DataFrame(rows), "value", "case", within=["a", "b"]).fit()
    return {
        str(name): (
            float(line["F Value"]),
            float(line["Num DF"]),
            float(line["Den DF"]),
            float(line["Pr > F"]),
        )
        for name, line in table.anova_table.iterrows()
    }


def effect_epsilons(cube: list[list[list[float]]]) -> dict[str, float]:
    """Greenhouse-Geisser epsilon of each effect from eigenvalues of its orthonormal-contrast
    covariance, with Kronecker products of Helmert contrasts."""
    import numpy as np

    data = np.array(cube, dtype=float)
    n, a, b = data.shape

    def helmert(k: int) -> Any:
        matrix = np.zeros((k, k - 1))
        for j in range(1, k):
            matrix[:j, j - 1] = 1.0
            matrix[j, j - 1] = -float(j)
            matrix[:, j - 1] /= np.linalg.norm(matrix[:, j - 1])
        return matrix

    flat = data.reshape(n, a * b)
    contrasts = {
        "a": np.kron(helmert(a), np.ones((b, 1)) / np.sqrt(b)),
        "b": np.kron(np.ones((a, 1)) / np.sqrt(a), helmert(b)),
        "a:b": np.kron(helmert(a), helmert(b)),
    }
    result: dict[str, float] = {}
    for name, matrix in contrasts.items():
        covariance = np.atleast_2d(np.cov(flat @ matrix, rowvar=False))
        eigenvalues = np.linalg.eigvalsh(covariance)
        p = matrix.shape[1]
        result[name] = float(eigenvalues.sum() ** 2 / (p * (eigenvalues**2).sum()))
    return result


def two_way_generalized_eta_squared(cube: list[list[list[float]]]) -> dict[str, float]:
    """Generalized eta squared, all-within form, from a direct NumPy sum-of-squares split."""
    import numpy as np

    y = np.array(cube, dtype=float)
    n, a, b = y.shape
    grand = y.mean()
    case = y.mean(axis=(1, 2))
    ma, mb = y.mean(axis=(0, 2)), y.mean(axis=(0, 1))
    mab = y.mean(axis=0)
    mia, mib = y.mean(axis=2), y.mean(axis=1)
    ss_a = n * b * ((ma - grand) ** 2).sum()
    ss_b = n * a * ((mb - grand) ** 2).sum()
    ss_ab = n * ((mab - ma[:, None] - mb[None, :] + grand) ** 2).sum()
    ss_s = a * b * ((case - grand) ** 2).sum()
    ss_as = b * ((mia - case[:, None] - ma[None, :] + grand) ** 2).sum()
    ss_bs = a * ((mib - case[:, None] - mb[None, :] + grand) ** 2).sum()
    ss_total = ((y - grand) ** 2).sum()
    ss_abs = ss_total - ss_a - ss_b - ss_ab - ss_s - ss_as - ss_bs
    errors = ss_s + ss_as + ss_bs + ss_abs
    return {
        name: float(ss / (ss + errors)) for name, ss in (("a", ss_a), ("b", ss_b), ("a:b", ss_ab))
    }


def kendall_w_from_rank_sums(matrix: list[list[float]]) -> float:
    """Kendall's W with the tie correction, from the rank-sum deviations S (SciPy ranks)."""
    import numpy as np

    data = np.array(matrix, dtype=float)
    n, k = data.shape
    ranks = np.array([stats.rankdata(row) for row in data])
    s = float(((ranks.sum(axis=0) - n * (k + 1) / 2) ** 2).sum())
    ties = 0.0
    for row in data:
        _, counts = np.unique(row, return_counts=True)
        ties += float((counts**3 - counts).sum())
    return 12 * s / (n * n * (k**3 - k) - n * ties)


def partial_eta_squared_rm(matrix: list[list[float]]) -> float:
    import numpy as np

    y = np.array(matrix, dtype=float)
    n, k = y.shape
    grand = y.mean()
    ss_cond = n * ((y.mean(axis=0) - grand) ** 2).sum()
    ss_case = k * ((y.mean(axis=1) - grand) ** 2).sum()
    ss_error = ((y - grand) ** 2).sum() - ss_cond - ss_case
    return float(ss_cond / (ss_cond + ss_error))


def scipy_distribution(name: str, method: str, *args: float) -> float:
    """One value from a SciPy distribution, such as ("chi2", "sf", 3.0, 4.0): for tests that
    check many functions of the same distributions (DR-0041)."""
    return float(getattr(getattr(stats, name), method)(*args))


def regularized_beta_reference(x: float, a: float, b: float) -> float:
    from scipy.special import betainc

    return float(betainc(a, b, x))


def fleiss_kappa(table: list[list[int]]) -> float:
    """statsmodels' Fleiss' kappa for a cases-by-categories table of counts."""
    import numpy as np
    from statsmodels.stats.inter_rater import fleiss_kappa as statsmodels_fleiss_kappa

    return float(statsmodels_fleiss_kappa(np.array(table)))


def one_way_mean_squares(groups: list[list[float]]) -> tuple[float, float, int, float]:
    """Between and within mean squares, within df and Searle's n0, computed with NumPy."""
    import numpy as np

    values = np.concatenate([np.array(group, dtype=float) for group in groups])
    sizes = np.array([len(group) for group in groups], dtype=float)
    means = np.array([np.mean(group) for group in groups])
    grand = float(values.mean())
    between = float(np.sum(sizes * (means - grand) ** 2))
    within = float(sum(float(np.sum((np.array(g) - np.mean(g)) ** 2)) for g in groups))
    a, n = len(groups), len(values)
    n0 = float((n - np.sum(sizes**2) / n) / (a - 1))
    return between / (a - 1), within / (n - a), n - a, n0


def kendall_s(values: list[float]) -> float:
    """Mann-Kendall's S from SciPy's Kendall tau against time (series without ties)."""
    n = len(values)
    tau = stats.kendalltau(list(range(n)), values).statistic  # pyright: ignore[reportAttributeAccessIssue]
    return float(tau) * n * (n - 1) / 2


def theil_sen_slope(times: list[float], values: list[float]) -> float:
    return float(stats.theilslopes(values, times).slope)  # pyright: ignore[reportAttributeAccessIssue]


def rank_acf(values: list[float]) -> list[float]:
    """statsmodels' autocorrelations, lags 1 to n-1, of the average ranks of values."""
    from statsmodels.tsa.stattools import acf

    ranks = stats.rankdata(values)
    found: Any = acf(ranks, nlags=len(values) - 1, fft=False)
    return [float(r) for r in found[1:]]


def hamed_rao_z(values: list[float]) -> tuple[float, float, float]:
    """An independent transcription of Hamed and Rao (1998): z, two-sided p and n/n*."""
    import numpy as np

    x = np.array(values, dtype=float)
    n = len(x)
    index = np.arange(1, n + 1, dtype=float)
    slope = float(stats.theilslopes(x, index).slope)  # pyright: ignore[reportAttributeAccessIssue]
    autocorrelations = np.array(rank_acf(list(x - slope * index)))
    bound = stats.norm.ppf(0.975) / np.sqrt(n)
    lags = np.arange(1, n)
    keep = np.abs(autocorrelations) > bound
    total = float(np.sum(((n - lags) * (n - lags - 1) * (n - lags - 2) * autocorrelations)[keep]))
    factor = 1 + 2 * total / (n * (n - 1) * (n - 2))
    s = sum(np.sign(x[j] - x[i]) for i in range(n - 1) for j in range(i + 1, n))
    _, counts = np.unique(x, return_counts=True)
    variance = (
        n * (n - 1) * (2 * n + 5) - float(np.sum(counts * (counts - 1) * (2 * counts + 5)))
    ) / 18
    corrected = variance * factor
    if corrected <= 0:
        return float("nan"), float("nan"), factor
    z = (s - np.sign(s)) / np.sqrt(corrected)
    return float(z), float(2 * stats.norm.sf(abs(z))), factor


def pymannkendall_hamed_rao(values: list[float]) -> tuple[float, float, float, float, float]:
    """pyMannKendall's Hamed-Rao modified test (all lags, 5% significance): S, the uncorrected
    and corrected variances, the two-sided p (nan when the corrected variance is not positive)
    and Sen's slope per step."""
    import warnings

    import pymannkendall as mk  # pyright: ignore[reportMissingTypeStubs]

    with warnings.catch_warnings():  # its sqrt of a negative variance, reported as nan
        warnings.simplefilter("ignore", RuntimeWarning)
        modified: Any = mk.hamed_rao_modification_test(values)  # pyright: ignore[reportUnknownMemberType]
    original: Any = mk.original_test(values)  # pyright: ignore[reportUnknownMemberType]
    return (
        float(original.s),
        float(original.var_s),
        float(modified.var_s),
        float(modified.p),
        float(modified.slope),
    )


def dl_meta(estimates: list[float], variances: list[float]) -> tuple[float, float, float]:
    """statsmodels' Cochran Q, DerSimonian-Laird tau squared and I squared."""
    import numpy as np
    from statsmodels.stats.meta_analysis import combine_effects

    found: Any = combine_effects(np.asarray(estimates), np.asarray(variances), method_re="dl")
    return float(found.q), float(found.tau2), float(found.i2)


def q_profile_bounds(
    estimates: list[float], variances: list[float], confidence: float
) -> tuple[float, float]:
    """Viechtbauer's (2007) Q-profile interval for tau squared, by SciPy root finding."""
    from scipy.optimize import brentq

    k = len(estimates)

    def generalized_q(tau2: float) -> float:
        weights = [1 / (v + tau2) for v in variances]
        mean = sum(w * y for w, y in zip(weights, estimates, strict=True)) / sum(weights)
        return sum(w * (y - mean) ** 2 for w, y in zip(weights, estimates, strict=True))

    alpha = 1 - confidence
    bounds: list[float] = []
    for target in (stats.chi2.ppf(1 - alpha / 2, k - 1), stats.chi2.ppf(alpha / 2, k - 1)):
        if generalized_q(0.0) < target:
            bounds.append(0.0)
            continue
        high = 1.0
        while generalized_q(high) > target:
            high *= 2
        root: Any = brentq(lambda t, c=target: generalized_q(t) - c, 0.0, high, xtol=1e-12)
        bounds.append(float(root))
    return bounds[0], bounds[1]
