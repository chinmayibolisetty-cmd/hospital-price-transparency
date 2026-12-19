"""Derived quantities for analysis/RESULTS.md, computed from saved results; nothing is refit.

Usage (from the project root, after run_models.py --ratings real):
    ~/venvs/hpt/bin/python analysis/derived_results.py

Writes analysis/results/derived_results.csv (one row per quantity, with its source and
formula) and analysis/results/single_system_counties.csv. The only database read is the
primary panel, to recover each service's SD of log hospital medians, which the price index
divides by (PLAN.md section 3). Rates are negotiated facility rates, not patient costs.
"""

import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import model_data as md  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
HHI_SCALE = 1000  # 6.5 enters county HHI per 1,000 points (run_models.HHI_SCALE)
HHI_MAX = 10_000  # one system cluster holds every bed in the county
LOS_ANGELES = "06037"
NON_SERVICE = ("system", "hospital", "residual")


@dataclass
class Derived:
    """One derived number for RESULTS.md, with where it comes from."""

    quantity: str
    value: float
    ci_low: float = np.nan
    ci_high: float = np.nan
    source: str = ""
    formula: str = ""


def service_log_sd(panel: pd.DataFrame) -> pd.Series:
    """SD of log hospital medians per service across the panel's hospitals.

    These are the SDs price_index.standardized_index divides by, so one index unit is one of
    these SDs on the log scale (sample SD, ddof=1, as pandas uses there).
    """
    return panel.groupby("code")["y"].std()


def index_to_pct(delta_index: float, log_sd: float) -> float:
    """Percentage price difference for an index difference, given a service's log-scale SD.

    The index is a mean of z-scores, so a hospital delta_index higher is on average
    delta_index * SD higher in log price, i.e. exp(delta_index * SD) - 1 in price.
    """
    return float(np.expm1(delta_index * log_sd) * 100)


def hhi_contrast(
    label: str, coefficient: tuple[float, float, float], hhi_from: float, hhi_to: float, log_sd: float
) -> Derived:
    """Percentage price difference between two county HHI values from the 6.5 coefficient.

    coefficient is (estimate, ci_low, ci_high) per 1,000 HHI points, in index SD units. The
    CI is the coefficient's CI carried through the same transform; the service SD is treated
    as fixed, so the interval leaves out the SD's own sampling error. The 6.5 model is linear
    in HHI, so the contrast assumes the same slope across the whole range.
    """
    steps = (hhi_to - hhi_from) / HHI_SCALE
    estimate, low, high = (index_to_pct(c * steps, log_sd) for c in coefficient)
    return Derived(
        quantity=label,
        value=estimate,
        ci_low=low,
        ci_high=high,
        source="estimates.csv: 6.5, hhi_per_1000",
        formula=f"exp(beta_hhi * ({hhi_to:.0f} - {hhi_from:.0f}) / 1000 * {log_sd:.3f}) - 1",
    )


def non_service_shares(components: pd.DataFrame) -> pd.Series:
    """Share of system, hospital and residual variance in their sum (service variance left out).

    Service intercepts absorb price-level differences between services (91% of the total),
    which says nothing about hospitals; leaving them out shows where the remaining
    variation sits.
    """
    variance = components.set_index("component")["variance"].astype(float).loc[list(NON_SERVICE)]
    return variance / variance.sum()


def estimate_row(estimates: pd.DataFrame, analysis_id: str, term: str) -> tuple[float, float, float]:
    """(estimate, ci_low, ci_high) for one term; there must be exactly one matching row."""
    rows = estimates[(estimates["analysis_id"] == analysis_id) & (estimates["term"] == term)]
    if len(rows) != 1:
        raise ValueError(f"expected 1 row for {analysis_id} {term}, found {len(rows)}")
    row = rows.iloc[0]
    return float(row["estimate"]), float(row["ci_low"]), float(row["ci_high"])


def single_system_counties(index_data: pd.DataFrame, county_names: pd.DataFrame) -> pd.DataFrame:
    """Price-index hospitals in counties where one system cluster holds every bed (HHI 10,000)."""
    chosen = index_data[index_data["county_hhi"].round(6) >= HHI_MAX]
    columns = ["ccn", "hospital_name", "county_fips", "stars", "price_index", "index_ci_low",
               "index_ci_high", "n_services", "health_sys_name"]
    table = chosen[columns].merge(county_names, on="county_fips", how="left")
    return table.sort_values("hospital_name").reset_index(drop=True)


def hhi_rows(estimates, index_data, county_hhi, log_sd: pd.Series) -> list[Derived]:
    """6.5 HHI coefficient as percentage price differences for three contrasts."""
    coefficient = estimate_row(estimates, "6.5", "hhi_per_1000")
    mean_sd = float(log_sd.mean())
    la = float(county_hhi.loc[LOS_ANGELES])
    p50, p90 = index_data["county_hhi"].quantile([0.5, 0.9])
    rows = [
        hhi_contrast("6.5 HHI: per 1,000 HHI points (mean service SD)", coefficient, 0, HHI_SCALE, mean_sd),
        hhi_contrast("6.5 HHI: sample median county to 90th percentile county", coefficient, p50, p90, mean_sd),
        hhi_contrast("6.5 HHI: Los Angeles County to a single-system county", coefficient, la, HHI_MAX, mean_sd),
    ]
    for name, sd in (("lowest", log_sd.min()), ("highest", log_sd.max())):
        code = log_sd.idxmin() if name == "lowest" else log_sd.idxmax()
        rows.append(hhi_contrast(
            f"6.5 HHI: Los Angeles County to a single-system county, service with the {name} SD ({code})",
            coefficient, la, HHI_MAX, float(sd),
        ))
    rows += [
        Derived("Mean service SD of log hospital medians", mean_sd, source="primary panel", formula="mean over 10 services"),
        Derived("Los Angeles County HHI", la, source="int_county_hhi", formula="system-cluster bed shares"),
        Derived("Index-sample median county HHI", float(p50), source="price_index.csv", formula="median over hospitals"),
        Derived("Index-sample 90th percentile county HHI", float(p90), source="price_index.csv", formula="90th percentile over hospitals"),
    ]
    return rows


def variance_rows(components: pd.DataFrame) -> list[Derived]:
    """6.1 variance shares, of the non-service variance."""
    shares = non_service_shares(components)
    rows = [
        Derived(f"6.1 {name} share of non-service variance", float(shares[name] * 100),
                source="variance_components_6_1.csv", formula=f"{name} / (system + hospital + residual)")
        for name in NON_SERVICE
    ]
    between = shares["system"] + shares["hospital"]
    rows.append(Derived("6.1 system share of between-hospital variance", float(shares["system"] / between * 100),
                        source="variance_components_6_1.csv", formula="system / (system + hospital)"))
    return rows


def main() -> None:
    """Compute every derived number and write the two CSVs."""
    con = md.connect()
    panel = md.build_panel(md.hospital_service_medians(md.load_rates(con), md.MedianOptions("commercial")),
                           md.load_hospitals(con))
    county_hhi = con.execute("SELECT county_fips, county_hhi FROM int_county_hhi").df().set_index("county_fips")["county_hhi"]
    county_names = con.execute("SELECT county_fips, county_name FROM stg_census_county_income").df()

    estimates = pd.read_csv(RESULTS / "estimates.csv")
    index_data = pd.read_csv(RESULTS / "price_index.csv", dtype={"ccn": str, "county_fips": str})
    components = pd.read_csv(RESULTS / "variance_components_6_1.csv")
    if "county_fips" not in index_data:
        fips = md.load_hospitals(con)[["ccn", "county_fips"]]
        index_data = index_data.merge(fips, on="ccn", how="left")

    log_sd = service_log_sd(panel)
    rows = hhi_rows(estimates, index_data, county_hhi, log_sd) + variance_rows(components)
    rows += [Derived(f"Service SD of log hospital medians: {code}", float(sd), source="primary panel")
             for code, sd in log_sd.items()]
    pd.DataFrame([asdict(r) for r in rows]).to_csv(RESULTS / "derived_results.csv", index=False)
    single_system_counties(index_data, county_names).to_csv(RESULTS / "single_system_counties.csv", index=False)
    print(f"Wrote {len(rows)} derived quantities to analysis/results/derived_results.csv")


if __name__ == "__main__":
    main()
