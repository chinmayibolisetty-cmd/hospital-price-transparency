"""Tests for analysis/derived_results.py on made-up numbers."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import derived_results as dr  # noqa: E402
import price_index as pi  # noqa: E402


def test_service_log_sd_is_the_sd_the_index_divides_by():
    panel = pd.DataFrame({
        "ccn": ["a", "b", "c", "a", "b", "c"],
        "code": ["x", "x", "x", "y", "y", "y"],
        "y": [1.0, 2.0, 4.0, 5.0, 5.5, 7.0],
    })
    sd = dr.service_log_sd(panel)
    index = pi.standardized_index(panel, min_services=2).set_index("ccn")["price_index"]
    z = (panel["y"] - panel.groupby("code")["y"].transform("mean")) / panel["code"].map(sd)
    assert index.to_dict() == pytest.approx(z.groupby(panel["ccn"]).mean().to_dict())


def test_index_to_pct():
    assert dr.index_to_pct(0.0, 0.7) == 0.0
    assert dr.index_to_pct(1.0, np.log(2)) == pytest.approx(100.0)
    assert dr.index_to_pct(-1.0, np.log(2)) == pytest.approx(-50.0)


def test_hhi_contrast_scales_by_thousands_and_carries_ci():
    row = dr.hhi_contrast("t", (0.1, 0.05, 0.2), hhi_from=1000, hhi_to=3000, log_sd=0.5)
    assert row.value == pytest.approx(np.expm1(0.1 * 2 * 0.5) * 100)
    assert row.ci_low == pytest.approx(np.expm1(0.05 * 2 * 0.5) * 100)
    assert row.ci_high == pytest.approx(np.expm1(0.2 * 2 * 0.5) * 100)
    assert "estimates.csv" in row.source


def test_non_service_shares_leave_out_service():
    components = pd.DataFrame({
        "component": ["hospital", "service", "system", "residual", "marginal_r2"],
        "variance": [1.0, 100.0, 2.0, 1.0, 0.01],
    })
    shares = dr.non_service_shares(components)
    assert shares.to_dict() == pytest.approx({"system": 0.5, "hospital": 0.25, "residual": 0.25})


def test_estimate_row_requires_exactly_one_match():
    estimates = pd.DataFrame({"analysis_id": ["6.5", "6.5"], "term": ["stars", "stars"],
                              "estimate": [1, 2], "ci_low": [0, 0], "ci_high": [2, 3]})
    with pytest.raises(ValueError):
        dr.estimate_row(estimates, "6.5", "stars")
    with pytest.raises(ValueError):
        dr.estimate_row(estimates, "6.5", "hhi_per_1000")


def test_single_system_counties_keeps_only_hhi_10000():
    index_data = pd.DataFrame({
        "ccn": ["1", "2", "3"], "hospital_name": ["B", "A", "C"], "county_fips": ["01", "02", "03"],
        "county_hhi": [10000.0, 9999.0, 10000.0000001], "stars": [3, 4, 5], "price_index": [0.1, 0.2, 0.3],
        "index_ci_low": [0, 0, 0], "index_ci_high": [1, 1, 1], "n_services": [8, 9, 10],
        "health_sys_name": [None, None, None],
    })
    names = pd.DataFrame({"county_fips": ["01", "03"], "county_name": ["One", "Three"]})
    table = dr.single_system_counties(index_data, names)
    assert table["ccn"].tolist() == ["1", "3"]
    assert table["county_name"].tolist() == ["One", "Three"]


def test_exploratory_share_table():
    import exploratory_kaiser_variance as ek

    components = pd.DataFrame({"component": ["hospital", "service", "system", "residual"],
                               "variance": [1.0, 50.0, 3.0, 4.0]})
    table = ek.share_table(components, "m").set_index("quantity")["percent"]
    assert table["system share of non-service variance"] == pytest.approx(37.5)
    assert table["hospital share of non-service variance"] == pytest.approx(12.5)
    assert table["residual share of non-service variance"] == pytest.approx(50.0)
    assert table["system share of between-hospital variance"] == pytest.approx(75.0)
