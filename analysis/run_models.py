"""Fit every analysis in analysis/PLAN.md section 12 (tag preregistration-v1).

Usage (from the project root):
    ~/venvs/hpt/bin/python analysis/run_models.py --ratings shuffled   # dry run
    ~/venvs/hpt/bin/python analysis/run_models.py --ratings real       # the real analysis

--ratings is required, so the real star ratings are never used by accident. A shuffled
run permutes ratings among hospitals of the same type with a fixed seed and writes to
analysis/results/dry_run_shuffled/; a real run writes to analysis/results/.

Rates are negotiated facility rates, not what a patient pays. Hospitals are never ranked
on price alone: every hospital-level output carries stars and data coverage.
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import model_data as md  # noqa: E402
import model_fits as mf  # noqa: E402
import price_index as pi  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
DEFAULT_SEED = 20261217
TAUS = (0.25, 0.50, 0.75)
LARGEST_CLUSTERS = 5  # S11
INDEX_MIN_SERVICES_S12 = 8
# County HHI enters per 1,000 points so its coefficient is readable; scaling changes
# nothing else in the model.
HHI_SCALE = 1000
HOSPITAL_COLUMNS = [
    "ccn", "hospital_name", "stars", "ownership_group", "log_beds", "log_income", "beds",
    "county_income", "county_hhi", "system_cluster_id", "health_sys_name", "corp_parent_name",
    "is_safety_net", "is_rural", "is_kaiser", "n_price_lists_linked",
]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Command-line options; --ratings has no default on purpose."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ratings", choices=["shuffled", "real"], required=True)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Seed for the shuffle and bootstraps")
    parser.add_argument("--bootstrap-reps", type=int, default=2000, help="PLAN.md: 2,000")
    parser.add_argument("--no-plots", action="store_true", help="Skip diagnostic plots (needs matplotlib)")
    return parser.parse_args(argv)


def output_dir(ratings: str) -> Path:
    """Real results and dry runs never share a folder."""
    return RESULTS if ratings == "real" else RESULTS / "dry_run_shuffled"


# --- data -------------------------------------------------------------------------------


def check_against_dbt(con, rates: pd.DataFrame) -> None:
    """Python medians must equal the dbt marts, so models and documented counts agree."""
    checks = [
        (md.MedianOptions("commercial"), "median_commercial_rate", "int_hospital_service_commercial", 1e-9),
        (md.MedianOptions("group_commercial"), "median_group_commercial_rate", "int_hospital_service_commercial", 1e-9),
        (md.MedianOptions("all"), "median_rate", "hospital_service_prices", 0.0051),  # dbt rounds to cents
    ]
    for options, column, table, tolerance in checks:
        ours = md.hospital_service_medians(rates, options)
        theirs = con.execute(
            f"SELECT ccn, code, {column} AS dbt FROM {table} WHERE in_quality_model AND {column} IS NOT NULL"
        ).df()
        merged = ours.merge(theirs, on=["ccn", "code"], how="outer")
        bad = merged[(merged["median_rate"] - merged["dbt"]).abs().gt(tolerance) | merged.isna().any(axis=1)]
        if len(bad):
            raise RuntimeError(f"{len(bad)} medians differ from dbt {table}.{column} ({options})")


def hospital_rows(panel: pd.DataFrame) -> pd.DataFrame:
    """One row per hospital from a hospital x service panel."""
    return panel.drop_duplicates("ccn")[HOSPITAL_COLUMNS].reset_index(drop=True)


def index_sample(panel: pd.DataFrame, min_services: int) -> pd.DataFrame:
    """Hospitals with a price index, plus their hospital-level variables."""
    index = pi.standardized_index(panel, pi.MIN_SERVICES)
    index = index[index["n_services"] >= min_services]
    data = index.merge(hospital_rows(panel), on="ccn")
    data["hhi_per_1000"] = data["county_hhi"] / HHI_SCALE
    return data


# --- analyses ---------------------------------------------------------------------------


def stars_from_mixed(panel, analysis_id, analysis, formula=mf.PRIMARY_FORMULA, vc=None, note=""):
    """Fit a mixed model and return its stars estimate, the result and fit warnings."""
    result, caught = mf.fit_mixed(panel, formula, vc)
    est = mf.coefficient(result, "stars", analysis_id, analysis, panel, note)
    est.extra["fit_warnings"] = " | ".join(caught)
    return est, result


def primary_analyses(primary: pd.DataFrame, out: Path, plots: bool) -> list[mf.Estimate]:
    """6.1 with variance components and diagnostics, 6.1b and 6.2."""
    est, result = stars_from_mixed(primary, "6.1", "Primary mixed model")
    estimates = [est]
    for term in result.fe_params.index:
        if term != "stars":
            estimates.append(mf.coefficient(result, term, "6.1", "Primary mixed model (control)", primary))
    mf.variance_components(result).to_csv(out / "variance_components_6_1.csv", index=False)
    effects = mf.random_effects(result)
    effects.to_csv(out / "random_effects_6_1.csv", index=False)
    if plots:
        diagnostic_plots(result, effects, out / "plots")
    ols = mf.fit_ols_clustered(primary, f"{mf.PRIMARY_FORMULA} + C(code)")
    estimates.append(mf.coefficient(ols, "stars", "6.1b", "Cluster-robust OLS, service fixed effects", primary))
    estimates += mf.per_service_models(primary)
    return estimates


def secondary_interaction(primary: pd.DataFrame) -> list[mf.Estimate]:
    """6.6: stars x safety-net; stars slope for each group (PLAN.md 6.6)."""
    formula = f"{mf.PRIMARY_FORMULA} + safety_net + stars:safety_net"
    result, caught = mf.fit_mixed(primary, formula)
    other = mf.coefficient(result, "stars", "6.6", "Secondary: stars slope, other hospitals", primary)
    safety = mf.linear_combination(
        result, ["stars", "stars:safety_net"], "6.6", "Secondary: stars slope, safety-net hospitals",
        "stars + stars:safety_net", primary,
    )
    interaction = mf.coefficient(result, "stars:safety_net", "6.6", "Secondary: interaction", primary)
    for e in (other, safety, interaction):
        e.extra["fit_warnings"] = " | ".join(caught)
        e.converged = bool(result.converged)
    return [other, safety, interaction]


def index_analyses(index_data: pd.DataFrame, reps: int, seed: int, prefix: str) -> tuple[list[mf.Estimate], pd.DataFrame]:
    """6.3 quantile regression and 6.5 OLS with partial R2 on a price-index sample."""
    qid, oid = ("6.3", "6.5") if prefix == "" else ("S12", "S12")
    estimates = mf.quantile_models(index_data, TAUS, reps, seed, analysis_id=qid)
    for e in estimates:
        e.analysis = f"{prefix}{e.analysis}"
    formula = f"price_index ~ stars + {mf.COVARIATES} + hhi_per_1000"
    ols = mf.fit_ols_clustered(index_data, formula)
    for term in ["stars", "hhi_per_1000"]:
        e = mf.coefficient(ols, term, oid, f"{prefix}Price index OLS (6.5)", index_data)
        e.extra.update({"pct": np.nan, "pct_ci_low": np.nan, "pct_ci_high": np.nan})  # index is in SD units
        e.n_rows = len(index_data)
        estimates.append(e)
    blocks = {
        "quality": ["stars"],
        "ownership": ["C(ownership_group, Treatment('nonprofit'))"],
        "size": ["log_beds"],
        "market": ["log_income", "hhi_per_1000"],
    }
    r2 = mf.partial_r2(index_data, blocks).assign(analysis_id=oid, n_hospitals=len(index_data))
    return estimates, r2


def sensitivity_checks(
    medians: dict[str, pd.DataFrame], hospitals: pd.DataFrame, primary: pd.DataFrame
) -> list[mf.Estimate]:
    """S1-S11, S13 and S14: each refits 6.1 with one change (PLAN.md section 8)."""
    out = []
    panel = lambda key, **kw: md.build_panel(medians[key], hospitals, **kw)  # noqa: E731
    out.append(stars_from_mixed(panel("all"), "S1", "All payers")[0])
    out.append(stars_from_mixed(panel("group"), "S2", "Exchange plans excluded")[0])
    cah = panel("primary", hospital_types=(md.ACUTE, md.CRITICAL_ACCESS))
    out.append(stars_from_mixed(cah, "S3", "Critical access added", f"{mf.PRIMARY_FORMULA} + is_cah")[0])
    out.append(stars_from_mixed(panel("stale"), "S4", "Stale files included")[0])
    out.append(stars_from_mixed(panel("billing"), "S5", "Unknown billing class excluded")[0])
    single = primary[primary["n_price_lists_linked"] == 1]
    out.append(stars_from_mixed(single, "S6", "Single price lists only")[0])
    out += stars_as_categories(primary)
    vc_no_service = {k: v for k, v in mf.PRIMARY_VC.items() if k != "service"}
    out.append(stars_from_mixed(primary, "S8", "Service fixed effects", f"{mf.PRIMARY_FORMULA} + C(code)", vc_no_service)[0])
    out.append(stars_from_mixed(panel("primary", beds_column="ipps_beds"), "S9", "IPPS bed count")[0])
    out.append(stars_from_mixed(exclude_kaiser(primary), "S10", "Kaiser excluded")[0])
    out += leave_out_largest(primary)
    out.append(stars_from_mixed(panel("low_kept"), "S13", "Low rates kept (under 1/50 of median)")[0])
    out.append(stars_from_mixed(panel("nondollar_kept"), "S14", "Non-dollar price lists kept (as in v2)")[0])
    return out


def exclude_kaiser(panel: pd.DataFrame) -> pd.DataFrame:
    """S10: drop Kaiser hospitals only; a missing flag means "not Kaiser", never "drop"."""
    return panel[~panel["is_kaiser"].fillna(False).astype(bool)]


def stars_as_categories(primary: pd.DataFrame) -> list[mf.Estimate]:
    """S7: stars as 5 categories, 3 stars as the reference."""
    data = primary.assign(star_level=primary["overall_rating"].astype(int))
    formula = mf.PRIMARY_FORMULA.replace("stars", "C(star_level, Treatment(3))", 1)
    result, caught = mf.fit_mixed(data, formula)
    terms = [t for t in result.fe_params.index if t.startswith("C(star_level")]
    out = []
    for term in terms:
        e = mf.coefficient(result, term, "S7", "Stars as categories (vs 3 stars)", data)
        e.extra["fit_warnings"] = " | ".join(caught)
        out.append(e)
    return out


def leave_out_largest(primary: pd.DataFrame) -> list[mf.Estimate]:
    """S11: refit 6.1 without each of the 5 largest system clusters in turn."""
    sizes = primary.drop_duplicates("ccn")["system_cluster_id"].value_counts()
    out = []
    for cluster in sizes.index[:LARGEST_CLUSTERS]:
        name = primary.loc[primary["system_cluster_id"] == cluster]
        label = name["health_sys_name"].dropna().iloc[0] if name["health_sys_name"].notna().any() else cluster
        rest = primary[primary["system_cluster_id"] != cluster]
        out.append(stars_from_mixed(rest, "S11", f"Without {label} ({sizes[cluster]} hospitals)")[0])
    return out


# --- descriptives -----------------------------------------------------------------------


def descriptives(rates, hospitals, primary, index_data, primary_medians, out: Path) -> None:
    """D1-D5 (PLAN.md section 12), each written as its own CSV."""
    by_hospital = index_data.assign(
        n_rates=index_data["ccn"].map(primary.groupby("ccn")["n_rates"].sum()),
    )
    d1 = (
        hospital_rows(primary)
        .merge(by_hospital[["ccn", "price_index", "n_services", "n_rates"]], on="ccn", how="left")
        .assign(group=lambda d: np.where(d["is_safety_net"] == True, "safety-net", "other"))  # noqa: E712
        .groupby("group")
        .agg(
            hospitals=("ccn", "size"), mean_stars=("stars", "mean"), median_beds=("beds", "median"),
            mean_price_index=("price_index", "mean"), median_price_index=("price_index", "median"),
            hospitals_with_index=("price_index", "count"), mean_services=("n_services", "mean"),
            share_nonprofit=("ownership_group", lambda s: (s == "nonprofit").mean()),
            share_for_profit=("ownership_group", lambda s: (s == "for-profit").mean()),
            share_government=("ownership_group", lambda s: (s == "government").mean()),
        )
        .reset_index()
    )
    d1.to_csv(out / "d1_safety_net_comparison.csv", index=False)
    rural = index_data[index_data["is_rural"] == True]  # noqa: E712
    rural_all = hospital_rows(primary)[lambda d: d["is_rural"] == True]  # noqa: E712
    d2 = rural_all.merge(rural[["ccn", "price_index", "index_ci_low", "index_ci_high", "n_services", "n_rates"]], on="ccn", how="left")
    d2.sort_values("hospital_name").to_csv(out / "d2_rural_hospitals.csv", index=False)
    critical_access_table(rates, hospitals).to_csv(out / "d3_critical_access.csv", index=False)
    coverage_comparisons(hospitals, primary_medians).to_csv(out / "d4_coverage_comparisons.csv", index=False)
    exchange_share(rates, primary).to_csv(out / "d5_exchange_share.csv", index=False)


def critical_access_table(rates, hospitals) -> pd.DataFrame:
    """D3: critical access hospitals with a commercial rate (described, not modeled)."""
    medians = md.hospital_service_medians(rates, md.MedianOptions())
    cah = hospitals[hospitals["hospital_type"] == md.CRITICAL_ACCESS]
    per = medians.merge(cah, on="ccn").groupby("ccn").agg(n_services=("code", "size"), n_rates=("n_rates", "sum"))
    cols = ["ccn", "hospital_name", "overall_rating", "ownership_group", "beds", "is_rural", "system_cluster_id"]
    return cah[cols].merge(per.reset_index(), on="ccn").sort_values("hospital_name")


def coverage_comparisons(hospitals: pd.DataFrame, primary_medians: pd.DataFrame) -> pd.DataFrame:
    """D4 (PLAN.md sections 9 and 12).

    Linked vs unlinked: California acute care and critical access hospitals, on type,
    ownership and stars. Rated vs unrated: acute care hospitals with a commercial rate,
    on ownership and price index (index standardized across both groups together).
    """
    pool = hospitals[hospitals["hospital_type"].isin([md.ACUTE, md.CRITICAL_ACCESS])].assign(
        linked=lambda d: d["n_price_lists_linked"] > 0
    )
    rows = [summarize_group("price data", f"linked={k}", g) for k, g in pool.groupby("linked")]
    panel = md.build_panel(primary_medians, hospitals, require_rating=False)
    index = pi.standardized_index(panel, pi.MIN_SERVICES)
    acute = hospital_rows_any(panel).merge(index, on="ccn", how="left")
    for rated, group in acute.groupby("has_rating"):
        row = summarize_group("star rating (acute care, commercial rate)", f"has_rating={rated}", group)
        row |= {"mean_price_index": group["price_index"].mean(), "hospitals_with_index": int(group["price_index"].notna().sum())}
        rows.append(row)
    return pd.DataFrame(rows)


def hospital_rows_any(panel: pd.DataFrame) -> pd.DataFrame:
    """One row per hospital, keeping the rating flag (for unrated hospitals too)."""
    columns = ["ccn", "hospital_type", "ownership_group", "has_rating", "overall_rating"]
    return panel.drop_duplicates("ccn")[columns].reset_index(drop=True)


def summarize_group(comparison: str, label: str, group: pd.DataFrame) -> dict:
    """Shares by type and ownership, and the star rating, for one group of hospitals."""
    return {
        "comparison": comparison,
        "group": label,
        "hospitals": len(group),
        "share_acute": (group["hospital_type"] == md.ACUTE).mean(),
        "share_nonprofit": (group["ownership_group"] == "nonprofit").mean(),
        "share_for_profit": (group["ownership_group"] == "for-profit").mean(),
        "share_government": (group["ownership_group"] == "government").mean(),
        "share_rated": group["has_rating"].mean(),
        "mean_stars": pd.to_numeric(group["overall_rating"], errors="coerce").mean(),
    }


def exchange_share(rates, primary) -> pd.DataFrame:
    """D5: share of commercial rates from Exchange/individual plans, per hospital and overall."""
    kept = rates[md.comparable_mask(rates, md.MedianOptions()) & rates["ccn"].isin(primary["ccn"])]
    kept = kept.assign(is_exchange=kept["line_of_business"] == "Exchange/individual")
    per = kept.groupby("ccn").agg(n_commercial=("is_exchange", "size"), n_exchange=("is_exchange", "sum")).reset_index()
    per["exchange_share"] = per["n_exchange"] / per["n_commercial"]
    overall = pd.DataFrame([{"ccn": "ALL", "n_commercial": per["n_commercial"].sum(), "n_exchange": per["n_exchange"].sum()}])
    overall["exchange_share"] = overall["n_exchange"] / overall["n_commercial"]
    return pd.concat([overall, per], ignore_index=True)


def high_quality_low_price(index_data: pd.DataFrame) -> pd.DataFrame:
    """6.5b: 4-5 stars and an index below the median, with CI, quality and coverage.

    Sorted by name, never by price. "uncertain" when the CI crosses the median.
    """
    median = index_data["price_index"].median()
    chosen = index_data[(index_data["stars"] >= 4) & (index_data["price_index"] < median)].copy()
    chosen["index_median"] = median
    chosen["uncertain"] = chosen["index_ci_high"] >= median
    columns = [
        "hospital_name", "ccn", "stars", "price_index", "index_ci_low", "index_ci_high", "uncertain",
        "n_services", "n_rates", "health_sys_name", "corp_parent_name", "is_safety_net", "is_rural",
    ]
    return chosen.sort_values("hospital_name")[columns]


# --- output -----------------------------------------------------------------------------


def diagnostic_plots(result, effects: pd.DataFrame, folder: Path) -> None:
    """Residual Q-Q, residuals vs fitted, and Q-Q plots of system and hospital effects (6.1)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import stats

    folder.mkdir(parents=True, exist_ok=True)
    panels = [
        ("residual_qq.png", "Residuals (Q-Q)", result.resid, None),
        ("system_effects_qq.png", "System cluster effects (Q-Q)", effects.loc[effects["component"] == "system", "effect"], None),
        ("hospital_effects_qq.png", "Hospital effects (Q-Q)", effects.loc[effects["component"] == "hospital", "effect"], None),
    ]
    for name, title, values, _ in panels:
        fig, ax = plt.subplots(figsize=(5, 5))
        stats.probplot(np.asarray(values), dist="norm", plot=ax)
        ax.set_title(title)
        fig.tight_layout()
        fig.savefig(folder / name, dpi=150)
        plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.scatter(result.fittedvalues, result.resid, s=6, alpha=0.5)
    ax.axhline(0, color="grey", linewidth=1)
    ax.set_xlabel("Fitted log price")
    ax.set_ylabel("Residual")
    ax.set_title("Residuals vs fitted (6.1)")
    fig.tight_layout()
    fig.savefig(folder / "residuals_vs_fitted.png", dpi=150)
    plt.close(fig)


def run_info(args: argparse.Namespace, started: float, estimates: pd.DataFrame) -> dict:
    """Provenance: commit, tag, options and timing."""
    def git(*cmd: str) -> str:
        return subprocess.run(["git", *cmd], capture_output=True, text=True, check=False).stdout.strip()

    return {
        "ratings": args.ratings,
        "seed": args.seed,
        "bootstrap_reps": args.bootstrap_reps,
        "plots": not args.no_plots,
        "git_commit": git("rev-parse", "HEAD"),
        "git_dirty": bool(git("status", "--porcelain")),
        "preregistration_tags": {
            tag: git("rev-list", "-n", "1", tag) for tag in git("tag", "--list", "preregistration-*").split()
        },
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runtime_seconds": round(time.time() - started, 1),
        "n_estimates": len(estimates),
        "n_not_converged": int((~estimates["converged"].astype(bool)).sum()),
    }


def main(argv: list[str] | None = None) -> None:
    """Load data, fit every pre-specified analysis and write the results."""
    args = parse_args(argv)
    started = time.time()
    out = output_dir(args.ratings)
    out.mkdir(parents=True, exist_ok=True)

    con = md.connect()
    hospitals = md.load_hospitals(con)
    rates = md.load_rates(con)
    check_against_dbt(con, rates)
    if args.ratings == "shuffled":
        hospitals = md.shuffle_ratings(hospitals, args.seed)

    options = {
        "primary": md.MedianOptions("commercial"),
        "all": md.MedianOptions("all"),
        "group": md.MedianOptions("group_commercial"),
        "stale": md.MedianOptions("commercial", include_stale=True),
        "billing": md.MedianOptions("commercial", drop_unknown_billing=True),
        "low_kept": md.MedianOptions("commercial", keep_low_rates=True),
        "nondollar_kept": md.MedianOptions("commercial", keep_nondollar_lists=True),
    }
    medians = {k: md.hospital_service_medians(rates, o) for k, o in options.items()}
    primary = md.build_panel(medians["primary"], hospitals)

    primary_rates = md.select_rates(rates, options["primary"])
    ci = pi.bootstrap_index(md.cells_for_panel(primary_rates, primary), args.bootstrap_reps, args.seed)
    index_data = index_sample(primary, pi.MIN_SERVICES).merge(ci, on="ccn", how="left")
    index_data.to_csv(out / "price_index.csv", index=False)

    estimates = primary_analyses(primary, out, plots=not args.no_plots)
    estimates += secondary_interaction(primary)
    index_estimates, r2 = index_analyses(index_data, args.bootstrap_reps, args.seed, prefix="")
    s12_data = index_data[index_data["n_services"] >= INDEX_MIN_SERVICES_S12]
    s12_estimates, s12_r2 = index_analyses(s12_data, args.bootstrap_reps, args.seed, prefix="S12 (8+ services): ")
    estimates += index_estimates + sensitivity_checks(medians, hospitals, primary) + s12_estimates
    pd.concat([r2, s12_r2]).to_csv(out / "partial_r2.csv", index=False)

    acute = hospitals[hospitals["hospital_type"] == md.ACUTE]["ccn"]
    mf.variance_decomposition(primary_rates[primary_rates["ccn"].isin(acute)]).to_csv(
        out / "variance_decomposition_6_4.csv", index=False
    )
    high_quality_low_price(index_data).to_csv(out / "high_quality_low_price_6_5b.csv", index=False)
    descriptives(rates, hospitals, primary, index_data, medians["primary"], out)

    table = pd.DataFrame([e.row() for e in estimates]).assign(ratings=args.ratings)
    table.to_csv(out / "estimates.csv", index=False)
    (out / "run_info.json").write_text(json.dumps(run_info(args, started, table), indent=2) + "\n")
    print(f"Wrote {len(table)} estimates to {out.relative_to(Path.cwd()) if out.is_relative_to(Path.cwd()) else out}")


if __name__ == "__main__":
    main()
