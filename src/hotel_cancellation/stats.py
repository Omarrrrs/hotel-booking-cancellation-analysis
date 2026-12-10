"""Statistical helpers: confidence intervals, effect sizes and tests used across the notebooks.

Two kinds of interval are reported for proportions:
- Wilson score intervals, which assume independent bookings;
- cluster-robust (linearised) intervals, which treat rows in the same booking batch as correlated.
  Many rows in this data are rooms of one group or allotment block, so the naive interval is too
  narrow; the cluster-robust interval is the one used for conclusions.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st
from statsmodels.stats.contingency_tables import StratifiedTable
from statsmodels.stats.multitest import multipletests

Z95 = st.norm.ppf(0.975)


# --------------------------------------------------------------------------------------------
# Proportions
# --------------------------------------------------------------------------------------------
def wilson_ci(k, n, alpha: float = 0.05):
    """Wilson score interval for k successes out of n (vectorised)."""
    k = np.asarray(k, dtype=float)
    n = np.asarray(n, dtype=float)
    z = st.norm.ppf(1 - alpha / 2)
    p = np.divide(k, n, out=np.full_like(k, np.nan), where=n > 0)
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denom
    return centre - half, centre + half


def _cluster_codes(clusters) -> tuple[np.ndarray, int]:
    codes, uniques = pd.factorize(np.asarray(clusters))
    return codes, len(uniques)


def cluster_mean_ci(y, clusters, alpha: float = 0.05) -> dict:
    """Mean (or proportion) with a cluster-robust standard error (sandwich / linearisation)."""
    y = np.asarray(y, dtype=float)
    n = len(y)
    mean = y.mean()
    codes, g = _cluster_codes(clusters)
    sums = np.bincount(codes, weights=y - mean, minlength=g)
    var = g / (g - 1) * np.sum(sums**2) / n**2
    se = float(np.sqrt(var))
    z = st.norm.ppf(1 - alpha / 2)
    return {"estimate": mean, "se": se, "ci_low": mean - z * se, "ci_high": mean + z * se,
            "n": n, "n_clusters": g}


def cluster_ratio_ci(numerator, denominator, clusters, alpha: float = 0.05) -> dict:
    """Ratio of totals sum(num)/sum(den) with a cluster-robust linearised standard error.
    Used for the share of booked revenue attached to cancelled bookings."""
    num = np.asarray(numerator, dtype=float)
    den = np.asarray(denominator, dtype=float)
    total_den = den.sum()
    ratio = num.sum() / total_den
    codes, g = _cluster_codes(clusters)
    lin = (num - ratio * den) / total_den
    sums = np.bincount(codes, weights=lin, minlength=g)
    se = float(np.sqrt(g / (g - 1) * np.sum(sums**2)))
    z = st.norm.ppf(1 - alpha / 2)
    return {"estimate": ratio, "se": se, "ci_low": ratio - z * se, "ci_high": ratio + z * se,
            "n_clusters": g}


def rate_table(df: pd.DataFrame, by, outcome: str = "is_canceled",
               cluster: str | None = "booking_batch_id") -> pd.DataFrame:
    """Cancellation rate per group with Wilson and (optionally) cluster-robust 95% intervals."""
    by = [by] if isinstance(by, str) else list(by)
    rows = []
    for key, g in df.groupby(by, observed=True, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        k, n = int(g[outcome].sum()), len(g)
        lo, hi = wilson_ci(k, n)
        row = dict(zip(by, key))
        row.update({"bookings": n, "cancelled": k, "rate": k / n,
                    "wilson_low": float(lo), "wilson_high": float(hi)})
        if cluster is not None:
            c = cluster_mean_ci(g[outcome], g[cluster])
            row.update({"clusters": c["n_clusters"], "cluster_low": c["ci_low"],
                        "cluster_high": c["ci_high"]})
        rows.append(row)
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------------------------
# Two-group comparisons
# --------------------------------------------------------------------------------------------
def risk_difference_ci(k1, n1, k2, n2, alpha: float = 0.05) -> tuple[float, float, float]:
    """Risk difference p1 - p2 with the Newcombe hybrid score interval (method 10)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson_ci(k1, n1, alpha)
    l2, u2 = wilson_ci(k2, n2, alpha)
    d = p1 - p2
    lo = d - np.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + np.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return float(d), float(lo), float(hi)


def odds_ratio_ci(k1, n1, k2, n2, alpha: float = 0.05) -> tuple[float, float, float]:
    """Odds ratio (group 1 vs group 2) with a Woolf log interval; Haldane +0.5 if any cell is 0."""
    a, b, c, d = float(k1), float(n1 - k1), float(k2), float(n2 - k2)
    if min(a, b, c, d) == 0:
        a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    log_or = np.log(a * d / (b * c))
    se = np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    z = st.norm.ppf(1 - alpha / 2)
    return float(np.exp(log_or)), float(np.exp(log_or - z * se)), float(np.exp(log_or + z * se))


def two_proportion_z(k1, n1, k2, n2) -> tuple[float, float]:
    """Pooled two-proportion z test (two-sided)."""
    p = (k1 + k2) / (n1 + n2)
    se = np.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    z = (k1 / n1 - k2 / n2) / se
    return float(z), float(2 * st.norm.sf(abs(z)))


# --------------------------------------------------------------------------------------------
# Association tests and effect sizes
# --------------------------------------------------------------------------------------------
def chi2_independence(table) -> dict:
    """Pearson chi-square test of independence with Cramér's V and the smallest expected count."""
    table = np.asarray(table, dtype=float)
    table = table[table.sum(axis=1) > 0][:, table.sum(axis=0) > 0]
    chi2, p, dof, expected = st.chi2_contingency(table, correction=False)
    n = table.sum()
    v = np.sqrt(chi2 / (n * (min(table.shape) - 1)))
    return {"chi2": float(chi2), "dof": int(dof), "p_value": float(p), "cramers_v": float(v),
            "min_expected": float(expected.min()), "n": int(n)}


def mann_whitney(x_cancelled, x_kept) -> dict:
    """Mann-Whitney U test with the rank-biserial correlation (positive = cancelled larger)."""
    x1 = np.asarray(x_cancelled, dtype=float)
    x0 = np.asarray(x_kept, dtype=float)
    x1, x0 = x1[~np.isnan(x1)], x0[~np.isnan(x0)]
    u, p = st.mannwhitneyu(x1, x0, alternative="two-sided")
    r = 2 * u / (len(x1) * len(x0)) - 1
    return {"u": float(u), "p_value": float(p), "rank_biserial": float(r),
            "median_cancelled": float(np.median(x1)), "median_kept": float(np.median(x0))}


def adjust_pvalues(p_values, method: str = "holm") -> np.ndarray:
    """Family-wise (Holm) or false-discovery-rate (fdr_bh) adjustment."""
    return multipletests(np.asarray(p_values, dtype=float), method=method)[1]


def mantel_haenszel(df: pd.DataFrame, exposure: str, outcome: str, strata) -> dict:
    """Mantel-Haenszel pooled odds ratio of a binary exposure across strata, with the
    Breslow-Day test of homogeneity. Strata without both exposure levels are skipped."""
    tables, used = [], []
    for key, g in df.groupby(strata, observed=True):
        t = pd.crosstab(g[exposure], g[outcome]).reindex(index=[1, 0], columns=[1, 0],
                                                          fill_value=0)
        if (t.sum(axis=1) > 0).all() and (t.sum(axis=0) > 0).all():
            tables.append(t.to_numpy().astype(float))
            used.append(key)
    strat = StratifiedTable(tables)
    lo, hi = strat.oddsratio_pooled_confint()
    return {"or_mh": float(strat.oddsratio_pooled), "ci_low": float(lo), "ci_high": float(hi),
            "p_null": float(strat.test_null_odds().pvalue),
            "p_homogeneity": float(strat.test_equal_odds().pvalue),
            "strata_used": len(used)}


def cluster_risk_difference(y, exposed, clusters, alpha: float = 0.05) -> dict:
    """Risk difference (exposed minus unexposed) with a cluster-robust standard error.

    Fitted as a linear probability model y ~ 1 + exposed; the slope is exactly the difference in
    proportions and the sandwich standard error allows rows in the same booking batch to be
    correlated (the Newcombe interval in `risk_difference_ci` assumes independent rows)."""
    import statsmodels.api as sm

    X = sm.add_constant(np.asarray(exposed, dtype=float))
    groups = pd.factorize(np.asarray(clusters))[0]
    fit = sm.OLS(np.asarray(y, dtype=float), X).fit(cov_type="cluster",
                                                     cov_kwds={"groups": groups})
    z = st.norm.ppf(1 - alpha / 2)
    d, se = float(fit.params[1]), float(fit.bse[1])
    return {"rd": d, "rd_low": d - z * se, "rd_high": d + z * se,
            "p_value": float(2 * st.norm.sf(abs(d / se)))}


def adjusted_odds_ratios(formula: str, data: pd.DataFrame, cluster: str = "booking_batch_id",
                         alpha: float = 0.05) -> pd.DataFrame:
    """Logistic regression (binomial GLM) with cluster-robust standard errors.

    Returns one row per coefficient with the odds ratio, its confidence interval and the Wald
    p-value. Odds ratios are associations adjusted for the other terms, not causal effects."""
    import statsmodels.api as sm
    import statsmodels.formula.api as smf

    fit = smf.glm(formula, data, family=sm.families.Binomial()).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(data[cluster])[0]})
    ci = fit.conf_int(alpha=alpha)
    out = pd.DataFrame({"term": fit.params.index, "coef": fit.params.to_numpy(),
                        "se": fit.bse.to_numpy(), "odds_ratio": np.exp(fit.params.to_numpy()),
                        "or_low": np.exp(ci[0].to_numpy()), "or_high": np.exp(ci[1].to_numpy()),
                        "p_value": fit.pvalues.to_numpy()})
    out.attrs["nobs"] = int(fit.nobs)
    out.attrs["n_clusters"] = int(data[cluster].nunique())
    return out
