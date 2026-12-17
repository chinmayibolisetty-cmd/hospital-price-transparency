"""Model fits for analysis/PLAN.md sections 6-8, each returning tidy result rows."""

import warnings
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.regression.mixed_linear_model import MixedLMResults
from statsmodels.stats.multitest import multipletests

Z_95 = stats.norm.ppf(0.975)
COVARIATES = "C(ownership_group, Treatment('nonprofit')) + log_beds + log_income"
PRIMARY_FORMULA = f"y ~ stars + {COVARIATES}"
# Crossed and nested random intercepts as variance components within one group
# (PLAN.md 6.1): system cluster, hospital (nested in cluster, since a hospital belongs to
# one cluster) and service (crossed with hospital).
PRIMARY_VC = {
    "system": "0 + C(system_cluster_id)",
    "hospital": "0 + C(ccn)",
    "service": "0 + C(code)",
}


@dataclass
class Estimate:
    """One coefficient (or derived quantity) from one analysis."""

    analysis_id: str
    analysis: str
    term: str
    estimate: float
    std_error: float
    ci_low: float
    ci_high: float
    p_value: float = np.nan
    n_rows: int = 0
    n_hospitals: int = 0
    n_clusters: int = 0
    converged: bool = True
    note: str = ""
    extra: dict = field(default_factory=dict)

    def row(self) -> dict:
        """Flatten to a CSV row, adding the percentage scale for log-price models."""
        out = {k: v for k, v in asdict(self).items() if k != "extra"}
        out.update(self.extra)
        return out


def pct(x: float) -> float:
    """Log-scale coefficient to % difference: exp(beta) - 1 (PLAN.md 6.1)."""
    return float(np.expm1(x)) * 100


def sample_sizes(panel: pd.DataFrame) -> dict[str, int]:
    """Rows, hospitals and system clusters in a panel."""
    return {
        "n_rows": len(panel),
        "n_hospitals": panel["ccn"].nunique(),
        "n_clusters": panel["system_cluster_id"].nunique(),
    }


def fit_mixed(
    panel: pd.DataFrame, formula: str = PRIMARY_FORMULA, vc: dict[str, str] | None = None
) -> tuple[MixedLMResults, list[str]]:
    """Fit a mixed model by REML; return the result and any warnings raised while fitting."""
    data = panel.assign(_group=1)
    model = smf.mixedlm(formula, data, groups="_group", re_formula="0", vc_formula=vc or PRIMARY_VC)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = model.fit(reml=True, method=["lbfgs", "powell"])
    return result, sorted({str(w.message)[:120] for w in caught})


def coefficient(result, term: str, analysis_id: str, analysis: str, panel: pd.DataFrame, note: str = "") -> Estimate:
    """A coefficient with its normal-approximation 95% CI and the % scale."""
    b, se = float(result.params[term]), float(result.bse[term])
    est = Estimate(
        analysis_id, analysis, term, b, se, b - Z_95 * se, b + Z_95 * se,
        float(result.pvalues[term]), converged=bool(getattr(result, "converged", True)),
        note=note, **sample_sizes(panel),
    )
    est.extra = {"pct": pct(b), "pct_ci_low": pct(est.ci_low), "pct_ci_high": pct(est.ci_high)}
    return est


def linear_combination(result, terms: list[str], analysis_id: str, analysis: str, label: str, panel: pd.DataFrame) -> Estimate:
    """Sum of coefficients with SE from the coefficient covariance matrix (PLAN.md 6.6)."""
    cov = result.cov_params().loc[terms, terms].to_numpy()
    b = float(result.params[terms].sum())
    se = float(np.sqrt(np.ones(len(terms)) @ cov @ np.ones(len(terms))))
    p = float(2 * stats.norm.sf(abs(b / se)))
    est = Estimate(analysis_id, analysis, label, b, se, b - Z_95 * se, b + Z_95 * se, p, **sample_sizes(panel))
    est.extra = {"pct": pct(b), "pct_ci_low": pct(est.ci_low), "pct_ci_high": pct(est.ci_high)}
    return est


def variance_components(result: MixedLMResults) -> pd.DataFrame:
    """Each variance component, its share of the total, and Nakagawa marginal and conditional R2."""
    names = result.model.exog_vc.names
    comps = dict(zip(names, result.vcomp))
    comps["residual"] = result.scale
    fixed = result.model.exog @ result.fe_params.to_numpy()
    var_fixed = float(np.var(fixed))
    var_random = sum(v for k, v in comps.items() if k != "residual")
    total = var_fixed + var_random + comps["residual"]
    table = pd.DataFrame({"component": list(comps), "variance": list(comps.values())})
    table["share_of_random_and_residual"] = table["variance"] / table["variance"].sum()
    r2 = pd.DataFrame(
        {
            "component": ["marginal_r2", "conditional_r2"],
            "variance": [var_fixed / total, (var_fixed + var_random) / total],
            "share_of_random_and_residual": [np.nan, np.nan],
        }
    )
    return pd.concat([table, r2], ignore_index=True)


def random_effects(result: MixedLMResults) -> pd.DataFrame:
    """Predicted random effects (BLUPs) with the component each belongs to, for Q-Q plots."""
    effects = result.random_effects[1]
    names = result.model.exog_vc.names
    rows = []
    for label, value in effects.items():
        component = next((n for n in names if label.startswith(n)), "unknown")
        rows.append({"component": component, "level": label, "effect": float(value)})
    return pd.DataFrame(rows)


def fit_ols_clustered(data: pd.DataFrame, formula: str, cluster_column: str = "system_cluster_id"):
    """OLS with standard errors clustered by system cluster."""
    groups = pd.factorize(data[cluster_column])[0]
    return smf.ols(formula, data).fit(cov_type="cluster", cov_kwds={"groups": groups})


def per_service_models(panel: pd.DataFrame) -> list[Estimate]:
    """6.2: one OLS per service, one row per hospital, Holm-corrected across services."""
    estimates = []
    for code, rows in panel.groupby("code"):
        result = fit_ols_clustered(rows, PRIMARY_FORMULA)
        estimates.append(coefficient(result, "stars", "6.2", f"Per-service OLS: {code}", rows))
    adjusted = multipletests([e.p_value for e in estimates], method="holm")[1]
    for e, p_holm in zip(estimates, adjusted):
        e.extra["p_holm"] = float(p_holm)
    return estimates


def quantile_models(
    hospitals: pd.DataFrame, taus: tuple[float, ...], reps: int, seed: int, analysis_id: str = "6.3"
) -> list[Estimate]:
    """6.3: quantile regression of the price index; SEs from a bootstrap over system clusters.

    Resampling whole clusters keeps hospitals of one system together, matching the
    clustering in 6.1. CIs are estimate +/- 1.96 bootstrap SE.
    """
    formula = f"price_index ~ stars + {COVARIATES}"
    rng = np.random.default_rng(seed)
    clusters = hospitals["system_cluster_id"].unique()
    by_cluster = {c: rows for c, rows in hospitals.groupby("system_cluster_id")}
    estimates = []
    for tau in taus:
        point = float(smf.quantreg(formula, hospitals).fit(q=tau, max_iter=5000).params["stars"])
        draws, failed = [], 0
        for _ in range(reps):
            pick = rng.choice(clusters, size=len(clusters), replace=True)
            sample = pd.concat([by_cluster[c] for c in pick], ignore_index=True)
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    draws.append(smf.quantreg(formula, sample).fit(q=tau, max_iter=5000).params["stars"])
            except (ValueError, np.linalg.LinAlgError):
                failed += 1
        se = float(np.std(draws, ddof=1))
        estimates.append(
            Estimate(
                analysis_id, f"Quantile regression tau={tau}", "stars", point, se,
                point - Z_95 * se, point + Z_95 * se, float(2 * stats.norm.sf(abs(point / se))),
                n_rows=len(hospitals), n_hospitals=len(hospitals),
                n_clusters=len(clusters), note=f"{reps} cluster bootstrap reps, {failed} failed",
            )
        )
    return estimates


def variance_decomposition(rates: pd.DataFrame) -> pd.DataFrame:
    """6.4 (RQ1): per service, shares of log-rate variance between hospitals and payers.

    One row per commercial rate; crossed random intercepts for hospital and payer parent.
    Descriptive, so no p-values. Also the spread of hospital medians (p10, p50, p90).
    """
    rows = []
    for code, data in rates.groupby("code"):
        data = data.assign(log_value=np.log(data["value"]), _group=1)
        model = smf.mixedlm(
            "log_value ~ 1", data, groups="_group", re_formula="0",
            vc_formula={"hospital": "0 + C(ccn)", "payer": "0 + C(payer_parent)"},
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result = model.fit(reml=True, method=["lbfgs", "powell"])
        comps = dict(zip(result.model.exog_vc.names, result.vcomp))
        total = comps["hospital"] + comps["payer"] + result.scale
        medians = data.groupby("ccn")["value"].median()
        p10, p50, p90 = np.percentile(medians, [10, 50, 90])
        rows.append(
            {
                "code": code,
                "n_rates": len(data),
                "n_hospitals": data["ccn"].nunique(),
                "n_payers": data["payer_parent"].nunique(),
                "share_hospital": comps["hospital"] / total,
                "share_payer": comps["payer"] / total,
                "share_residual": result.scale / total,
                "median_p10": p10,
                "median_p50": p50,
                "median_p90": p90,
                "p90_p10_ratio": p90 / p10,
                "converged": bool(result.converged),
            }
        )
    return pd.DataFrame(rows)


def partial_r2(data: pd.DataFrame, blocks: dict[str, list[str]], response: str = "price_index") -> pd.DataFrame:
    """Partial R2 of each block: (SSE without the block - SSE full) / SSE without the block.

    Partial R2 is the share of variation left after the other blocks that a block
    explains, so blocks of different sizes can be compared (PLAN.md 6.5).
    """
    def sse(terms: list[str]) -> float:
        return float(smf.ols(f"{response} ~ {' + '.join(terms) or '1'}", data).fit().ssr)

    all_terms = [t for terms in blocks.values() for t in terms]
    full = sse(all_terms)
    rows = []
    for name, terms in blocks.items():
        reduced = sse([t for t in all_terms if t not in terms])
        rows.append({"block": name, "terms": " + ".join(terms), "partial_r2": (reduced - full) / reduced})
    return pd.DataFrame(rows)
