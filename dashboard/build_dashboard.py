"""Build the offline dashboard: dashboard/index.html.

Reads the dbt database and the saved model results, packs them into one JSON
object, and writes index.html with the data embedded plus plotly.min.js beside it, so
the dashboard opens by double-click with no server and no internet.

Run from the repo root after `dbt build` and `analysis/run_models.py`:

    ~/venvs/hpt/bin/python dashboard/build_dashboard.py

Nothing is fitted here: every number comes from the dbt marts or from
analysis/results/*.csv.
"""
from __future__ import annotations

import glob
import json
import math
from pathlib import Path

import duckdb
import pandas as pd
from plotly.offline import get_plotlyjs

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "processed" / "hpt.duckdb"
RESULTS = ROOT / "analysis" / "results"
HERE = ROOT / "dashboard"


def _clean(v):
    """JSON-safe scalar: NaN/inf -> None, numpy types -> Python."""
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if hasattr(v, "item"):
        v = v.item()
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            return None
    return v


def records(df: pd.DataFrame) -> list[dict]:
    return [{k: _clean(v) for k, v in row.items()} for row in df.to_dict("records")]


def short_system(row) -> str:
    """Display name for a hospital's system cluster."""
    if isinstance(row.get("health_sys_name"), str):
        return row["health_sys_name"]
    if row.get("system_cluster_source") == "corporate_parent" and isinstance(row.get("corp_parent_name"), str):
        return row["corp_parent_name"].title()
    return "Independent"


def build_data() -> dict:
    con = duckdb.connect(str(DB), read_only=True)

    hosp = con.sql(
        """
        select a.*, c.county_name
        from analysis_hospitals a
        left join stg_census_county_income c using (county_fips)
        """
    ).df()

    # Coordinates: CDPH locations file, main facility record per CCN.
    loc_path = sorted(glob.glob(str(ROOT / "data" / "raw" / "cdph_facility_locations_*.parquet")))[-1]
    loc = con.sql(
        f"""
        select CCN as ccn, any_value(try_cast(LATITUDE as double)) as lat,
               any_value(try_cast(LONGITUDE as double)) as lon,
               any_value(CITY) as city
        from read_parquet('{loc_path}')
        where CCN is not null and LATITUDE is not null
          and coalesce(ISFACMAIN, 'Y') = 'Y'
        group by CCN
        """
    ).df()

    prices = con.sql(
        """
        select c.ccn, c.code, c.median_commercial_rate as median, c.n_commercial_rates as n_rates,
               c.n_payers
        from int_hospital_service_commercial c
        join analysis_hospitals a using (ccn)
        where a.hospital_type in ('Acute Care Hospitals', 'Critical Access Hospitals')
          and c.median_commercial_rate is not null
        """
    ).df()

    services = con.sql("select * from services").df()
    summary = con.sql("select * from service_price_summary").df()
    hhi = con.sql("select * from int_county_hhi").df()
    county_names = con.sql("select county_fips, county_name from stg_census_county_income").df()

    pidx = pd.read_csv(RESULTS / "price_index.csv", dtype={"ccn": str})
    pidx["ccn"] = pidx["ccn"].str.zfill(6)
    hq = pd.read_csv(RESULTS / "high_quality_low_price_6_5b.csv", dtype={"ccn": str})
    hq["ccn"] = hq["ccn"].str.zfill(6)
    var64 = pd.read_csv(RESULTS / "variance_decomposition_6_4.csv", dtype={"code": str})
    est = pd.read_csv(RESULTS / "estimates.csv", dtype={"analysis_id": str})
    derived = pd.read_csv(RESULTS / "derived_results.csv")
    pr2 = pd.read_csv(RESULTS / "partial_r2.csv")
    run_info = json.loads((RESULTS / "run_info.json").read_text())

    # ---- hospitals shown in the dashboard: acute care + critical access with prices
    priced = set(prices["ccn"])
    h = hosp[hosp["ccn"].isin(priced)].copy()
    h = h.merge(loc, on="ccn", how="left")
    h = h.merge(
        pidx[["ccn", "price_index", "index_ci_low", "index_ci_high", "n_services"]], on="ccn", how="left"
    )
    hq_flag = {r.ccn: ("uncertain" if r.uncertain else "confident") for r in hq.itertuples()}
    h["value_flag"] = h["ccn"].map(hq_flag).fillna("")
    h["system"] = h.apply(short_system, axis=1)
    h["county"] = h["county_name"].str.replace(" County, California", "", regex=False)
    h["type"] = h["hospital_type"].map(
        {"Acute Care Hospitals": "Acute care", "Critical Access Hospitals": "Critical access"}
    )
    hospitals = h[
        [
            "ccn", "hospital_name", "type", "system", "county", "county_fips", "city", "lat", "lon",
            "overall_rating", "ownership_group", "beds", "is_safety_net", "is_rural", "is_kaiser",
            "price_index", "index_ci_low", "index_ci_high", "n_services", "value_flag", "county_hhi",
        ]
    ].rename(columns={"hospital_name": "name", "overall_rating": "stars", "ownership_group": "ownership"})
    hospitals["name"] = hospitals["name"].str.title()

    # ---- services
    svc = services.merge(
        summary[["code", "comparable_rows", "hospitals", "p10_hospital_median", "median_hospital_median",
                 "p90_hospital_median"]],
        on="code", how="left",
    ).merge(
        var64[["code", "share_hospital", "share_payer", "share_residual", "n_rates", "n_payers"]],
        on="code", how="left",
    )
    # Hospitals with a commercial median, per service (what the explorer shows).
    per = prices.groupby("code").agg(n_hosp=("ccn", "nunique"), state_median=("median", "median")).reset_index()
    svc = svc.merge(per, on="code", how="left")

    # ---- counties
    cty = county_names.merge(hhi, on="county_fips", how="left")
    sample_idx = h.dropna(subset=["price_index"]).groupby("county_fips").agg(
        sample_hospitals=("ccn", "count"), median_index=("price_index", "median")
    ).reset_index()
    cty = cty.merge(sample_idx, on="county_fips", how="left")
    cty["county"] = cty["county_name"].str.replace(" County, California", "", regex=False)

    # ---- headline estimates
    def est_row(aid: str, term: str = "stars") -> dict:
        r = est[(est["analysis_id"] == aid) & (est["term"] == term) & (est["ratings"] == "real")]
        if r.empty:
            return {}
        r = r.iloc[0]
        return {k: _clean(r[k]) for k in ["analysis", "pct", "pct_ci_low", "pct_ci_high", "p_value",
                                          "n_rows", "n_hospitals", "estimate", "ci_low", "ci_high"]}

    stars_checks = []
    for aid, label in [
        ("6.1", "Primary model"), ("6.1b", "Cluster-robust OLS"), ("S1", "All payers"),
        ("S2", "Exchange plans excluded"), ("S3", "Critical access added"), ("S4", "Stale files included"),
        ("S5", "Unknown billing class excluded"), ("S6", "Single price lists only"),
        ("S8", "Service fixed effects"), ("S9", "IPPS bed counts"), ("S10", "Kaiser excluded"),
        ("S13", "Low rates kept"), ("S14", "Non-dollar lists kept"),
    ]:
        r = est_row(aid)
        if r:
            r["id"], r["label"] = aid, label
            stars_checks.append(r)

    def d(q: str) -> dict:
        r = derived[derived["quantity"] == q].iloc[0]
        return {k: _clean(r[k]) for k in ["value", "ci_low", "ci_high"]}

    headline = {
        "stars": est_row("6.1"),
        "hhi_median_to_p90": d("6.5 HHI: sample median county to 90th percentile county"),
        "hhi_per_1000": d("6.5 HHI: per 1,000 HHI points (mean service SD)"),
        "system_share_between": d("6.1 system share of between-hospital variance")["value"],
        "system_share_nonservice": d("6.1 system share of non-service variance")["value"],
        "hospital_share_nonservice": d("6.1 hospital share of non-service variance")["value"],
        "residual_share_nonservice": d("6.1 residual share of non-service variance")["value"],
        "median_hhi": d("Index-sample median county HHI")["value"],
        "p90_hhi": d("Index-sample 90th percentile county HHI")["value"],
        "partial_r2": records(pr2[pr2["analysis_id"].astype(str) == "6.5"][["block", "partial_r2"]]),
    }

    return {
        "meta": {
            "preregistration_tags": run_info.get("preregistration_tags") or run_info.get("tags"),
            "commit": run_info.get("commit") or run_info.get("git_commit"),
            "n_hospitals_shown": int(hospitals.shape[0]),
            "n_hospital_service": int(prices.shape[0]),
            "n_rates": int(prices["n_rates"].sum()),
        },
        "headline": headline,
        "stars_checks": stars_checks,
        "services": records(svc),
        "hospitals": records(hospitals),
        "prices": records(prices),
        "counties": records(cty[["county_fips", "county", "county_hhi", "n_units", "n_hospitals",
                                 "sample_hospitals", "median_index"]]),
        "county_shapes": json.loads((HERE / "assets" / "ca_counties.json").read_text()),
    }


def main() -> None:
    data = build_data()
    template = (HERE / "template.html").read_text()
    # Plotly.js goes in its own file beside index.html: the page stays small (fast on phones,
    # readable by LinkedIn's link preview) and still works offline when the folder is kept together.
    (HERE / "plotly.min.js").write_text(get_plotlyjs())
    html = template.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
    out = HERE / "index.html"
    out.write_text(html)
    print(f"Wrote {out} ({out.stat().st_size / 1e6:.1f} MB): "
          f"{data['meta']['n_hospitals_shown']} hospitals, {data['meta']['n_hospital_service']} hospital-service prices")


if __name__ == "__main__":
    main()
