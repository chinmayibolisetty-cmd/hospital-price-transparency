"""EXPLORATORY, not pre-specified: 6.1 variance shares with Kaiser Permanente excluded.

Usage (from the project root):
    ~/venvs/hpt/bin/python analysis/exploratory_kaiser_variance.py

Why: Kaiser's 32 hospitals have only two price levels (one rate set per region), so they
may inflate the system share of variance in 6.1. This refits the pre-specified S10 model
(PLAN.md section 8) on the real ratings only to read its variance components, which the
main run does not save. It checks that beta_stars matches the saved S10 row, so the fit
is the same model. Requested 2026-12-19, after the real results; see docs/decision_log.md.
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import derived_results as dr  # noqa: E402
import model_data as md  # noqa: E402
import model_fits as mf  # noqa: E402
import run_models as rm  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
OUTPUT = RESULTS / "exploratory_variance_shares_kaiser_excluded.csv"
TOLERANCE = 1e-6


def share_table(components: pd.DataFrame, label: str) -> pd.DataFrame:
    """Non-service variance shares plus the system share of between-hospital variance (%)."""
    shares = dr.non_service_shares(components) * 100
    rows = [{"model": label, "quantity": f"{name} share of non-service variance", "percent": shares[name]}
            for name in dr.NON_SERVICE]
    between = shares["system"] / (shares["system"] + shares["hospital"]) * 100
    rows.append({"model": label, "quantity": "system share of between-hospital variance", "percent": between})
    return pd.DataFrame(rows)


def saved_s10_stars() -> float:
    """beta_stars for S10 from the committed estimates.csv."""
    estimates = pd.read_csv(RESULTS / "estimates.csv")
    return dr.estimate_row(estimates, "S10", "stars")[0]


def main() -> None:
    """Refit S10, check it against the saved estimate, write both share tables."""
    con = md.connect()
    medians = md.hospital_service_medians(md.load_rates(con), md.MedianOptions("commercial"))
    panel = rm.exclude_kaiser(md.build_panel(medians, md.load_hospitals(con)))
    result, _ = mf.fit_mixed(panel)
    if abs(float(result.params["stars"]) - saved_s10_stars()) > TOLERANCE:
        raise RuntimeError("refit S10 beta_stars differs from estimates.csv; not the same model")
    primary = share_table(pd.read_csv(RESULTS / "variance_components_6_1.csv"), "6.1 primary (200 hospitals)")
    kaiser = share_table(mf.variance_components(result), f"S10 Kaiser excluded ({panel['ccn'].nunique()} hospitals)")
    primary["status"] = "pre-specified 6.1 output, shown for comparison"
    kaiser["status"] = "exploratory (not pre-specified)"
    table = pd.concat([primary, kaiser])
    table.to_csv(OUTPUT, index=False)
    print(table.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
