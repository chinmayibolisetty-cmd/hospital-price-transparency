"""Load model inputs from the dbt database and build hospital x service panels.

Everything here follows analysis/PLAN.md (tag preregistration-v1). Rates are negotiated
facility rates, not what a patient pays.
"""

from dataclasses import dataclass
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "processed" / "hpt.duckdb"

ACUTE = "Acute Care Hospitals"
CRITICAL_ACCESS = "Critical Access Hospitals"
COMMERCIAL = ("Commercial", "Exchange/individual")
GROUP_COMMERCIAL = ("Commercial",)
COMPARABLE_BASES = ("fee_schedule", "case_rate")

RATE_COLUMNS = [
    "ccn", "code", "payer_parent", "line_of_business", "negotiated_dollar", "rate_basis",
    "is_missing_dollar", "is_under_1_dollar", "is_over_50x_median", "is_under_50th_median", "is_nondollar_price_list", "is_duplicate",
    "is_professional_revenue_code", "is_stale_file", "billing_class_unknown",
]


@dataclass(frozen=True)
class MedianOptions:
    """Which rates go into a hospital-service median (PLAN.md sections 3 and 8)."""

    payers: str = "commercial"  # "commercial" (incl. Exchange), "group_commercial" or "all"
    include_stale: bool = False  # S4
    drop_unknown_billing: bool = False  # S5
    keep_low_rates: bool = False  # S13: keep rates under 1/50 of the service median
    keep_nondollar_lists: bool = False  # S14: keep price lists with systematic non-dollar values


def connect(database: Path = DATABASE) -> duckdb.DuckDBPyConnection:
    """Open the dbt database read-only, so the analysis cannot change it."""
    return duckdb.connect(str(database), read_only=True)


def load_hospitals(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """One row per California CMS hospital with every hospital-level variable."""
    return con.execute("SELECT * FROM analysis_hospitals").df()


def load_rates(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Rates for the 10 quality-model services from usable price lists, keyed by CCN.

    Only rows with a fee-schedule or case-rate dollar amount are loaded; every other
    comparability rule is applied by comparable_mask so the checks can relax them.
    """
    columns = ", ".join(f"p.{c}" for c in RATE_COLUMNS if c != "ccn")
    return con.execute(
        f"""SELECT l.ccn, {columns}
            FROM (SELECT DISTINCT ccn, price_list_id FROM int_facility_ccn WHERE is_usable) AS l
            JOIN stg_prices AS p USING (price_list_id)
            WHERE p.in_quality_model
              AND p.rate_basis IN {COMPARABLE_BASES}
              AND p.negotiated_dollar IS NOT NULL"""
    ).df()


def comparable_mask(rates: pd.DataFrame, options: MedianOptions) -> pd.Series:
    """Rows that count, under the stg_prices comparability rule as modified by options."""
    keep = (
        rates["rate_basis"].isin(COMPARABLE_BASES)
        & ~rates["is_missing_dollar"]
        & ~rates["is_under_1_dollar"]
        & ~rates["is_over_50x_median"]
        & ~rates["is_duplicate"]
        & ~rates["is_professional_revenue_code"]
    )
    if not options.keep_nondollar_lists:
        # Plan amendment preregistration-v3: whole lists whose dollar field is not dollars.
        keep &= ~rates["is_nondollar_price_list"]
    if not options.keep_low_rates:
        # Plan amendment preregistration-v2: under 1/50 of the service median is not a price.
        keep &= ~rates["is_under_50th_median"]
    if not options.include_stale:
        keep &= ~rates["is_stale_file"]
    if options.drop_unknown_billing:
        keep &= ~rates["billing_class_unknown"]
    if options.payers == "commercial":
        keep &= rates["line_of_business"].isin(COMMERCIAL)
    elif options.payers == "group_commercial":
        keep &= rates["line_of_business"].isin(GROUP_COMMERCIAL)
    elif options.payers != "all":
        raise ValueError(f"Unknown payer scope: {options.payers}")
    return keep


def select_rates(rates: pd.DataFrame, options: MedianOptions) -> pd.DataFrame:
    """The rates behind each hospital-service median, as ccn, code, payer_parent, value."""
    kept = rates.loc[comparable_mask(rates, options), ["ccn", "code", "payer_parent", "negotiated_dollar"]]
    return kept.rename(columns={"negotiated_dollar": "value"}).reset_index(drop=True)


def hospital_service_medians(rates: pd.DataFrame, options: MedianOptions) -> pd.DataFrame:
    """Median rate per CCN and service.

    The median, not the mean, because payer rates within a hospital are skewed and a few
    high contracts would move a mean (PLAN.md section 3).
    """
    kept = select_rates(rates, options)
    grouped = kept.groupby(["ccn", "code"], as_index=False)["value"]
    return grouped.agg(median_rate="median", n_rates="size")


def shuffle_ratings(hospitals: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Permute star ratings among rated hospitals of the same type (dry run only).

    Each hospital keeps whether it has a rating, and each hospital type keeps its rating
    distribution, so every sample is the same as in the real run; only the link between
    a hospital and its rating is broken.
    """
    rng = np.random.default_rng(seed)
    out = hospitals.copy()
    for _, index in out[out["has_rating"]].groupby("hospital_type").groups.items():
        values = out.loc[index, "overall_rating"].to_numpy()
        out.loc[index, "overall_rating"] = rng.permutation(values)
    return out


def build_panel(
    medians: pd.DataFrame,
    hospitals: pd.DataFrame,
    hospital_types: tuple[str, ...] = (ACUTE,),
    beds_column: str = "beds",
    require_rating: bool = True,
) -> pd.DataFrame:
    """Hospital x service rows with complete stars, beds and county income.

    require_rating=False keeps unrated hospitals, only for the rated-vs-unrated
    comparison (PLAN.md section 9); no model is fit on such a panel.

    Complete case for these, without imputation (PLAN.md section 9). Log scales: a
    coefficient on log price is a percentage difference, and log beds and log income keep
    a few large values from having high leverage (section 5).
    """
    needed = hospitals[hospitals["hospital_type"].isin(hospital_types)]
    panel = medians.merge(needed, on="ccn", how="inner")
    rated = panel["has_rating"] if require_rating else True
    panel = panel[rated & panel[beds_column].notna() & panel["county_income"].notna()]
    panel = panel[panel[beds_column] > 0].copy()
    panel["y"] = np.log(panel["median_rate"])
    panel["stars"] = panel["overall_rating"].astype(float)
    panel["log_beds"] = np.log(panel[beds_column].astype(float))
    panel["log_income"] = np.log(panel["county_income"].astype(float))
    panel["is_cah"] = (panel["hospital_type"] == CRITICAL_ACCESS).astype(int)
    panel["safety_net"] = panel["is_safety_net"].fillna(False).astype(int)
    return panel.reset_index(drop=True)


def cells_for_panel(selected_rates: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    """The individual rates behind the panel's hospital-service medians (for the bootstrap)."""
    return selected_rates.merge(panel[["ccn", "code"]], on=["ccn", "code"], how="inner")
