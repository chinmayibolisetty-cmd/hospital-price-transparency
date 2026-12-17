"""Test the rules in the bed, commercial price and covariate dbt models on made-up rows."""

from pathlib import Path

import duckdb
import pytest
from jinja2 import Template

MODELS = Path(__file__).resolve().parents[1] / "dbt/models/intermediate"


def render(name: str) -> str:
    """Render a dbt model so that ref('x') and source(..., 'x') read table x."""
    return Template((MODELS / f"{name}.sql").read_text()).render(
        ref=lambda table: table, source=lambda _schema, table: table
    )


def scalar(con: duckdb.DuckDBPyConnection, query: str) -> object:
    """Return the single value of a query."""
    return con.execute(query).fetchone()[0]


# --- int_hospital_beds --------------------------------------------------------------


@pytest.fixture
def beds() -> duckdb.DuckDBPyConnection:
    """Five CA hospitals: close counts, 20% exactly, over 20%, zero POS beds, IPPS missing."""
    con = duckdb.connect()
    con.execute(
        """CREATE TABLE stg_cms_hospitals AS SELECT * FROM (VALUES
            ('050001', 'Close', 'Acute Care Hospitals', 'A', 'CA'),
            ('050002', 'Twenty', 'Acute Care Hospitals', 'A', 'CA'),
            ('050003', 'Over', 'Acute Care Hospitals', 'A', 'CA'),
            ('050004', 'Zero', 'Acute Care Hospitals', 'A', 'CA'),
            ('051300', 'CAH', 'Critical Access Hospitals', 'A', 'CA'),
            ('030001', 'Arizona', 'Acute Care Hospitals', 'A', 'AZ')
        ) t(ccn, hospital_name, hospital_type, county, state)"""
    )
    con.execute(
        """CREATE TABLE stg_pos_hospitals AS SELECT * FROM (VALUES
            ('050001', 100, true), ('050002', 100, true), ('050003', 100, false),
            ('050004', 0, true), ('051300', 25, true)
        ) t(ccn, certified_beds, is_active)"""
    )
    con.execute(
        """CREATE TABLE stg_ipps_impact AS SELECT * FROM (VALUES
            ('050001', 95), ('050002', 80), ('050003', 79), ('050004', 50)
        ) t(ccn, ipps_beds)"""
    )
    con.execute(f"CREATE TABLE out AS {render('int_hospital_beds')}")
    return con


def test_beds_keeps_california_only(beds: duckdb.DuckDBPyConnection) -> None:
    assert scalar(beds, "SELECT count(*) FROM out") == 5


def test_beds_flags_only_gaps_over_20pct(beds: duckdb.DuckDBPyConnection) -> None:
    flagged = beds.execute("SELECT ccn FROM out WHERE beds_differ_over_20pct").fetchall()
    assert flagged == [("050003",)]  # exactly 20% (050002) is not flagged


def test_zero_pos_beds_become_null(beds: duckdb.DuckDBPyConnection) -> None:
    row = beds.execute("SELECT beds, beds_pct_diff FROM out WHERE ccn = '050004'").fetchone()
    assert row == (None, None)


def test_cah_has_pos_beds_without_ipps(beds: duckdb.DuckDBPyConnection) -> None:
    row = beds.execute("SELECT beds, in_ipps, beds_differ_over_20pct FROM out WHERE ccn = '051300'").fetchone()
    assert row == (25, False, False)


# --- int_hospital_service_commercial ------------------------------------------------


@pytest.fixture
def commercial() -> duckdb.DuckDBPyConnection:
    """One hospital with two price lists, plus an unusable list and non-commercial rates."""
    con = duckdb.connect()
    con.execute(
        """CREATE TABLE int_facility_ccn AS SELECT * FROM (VALUES
            ('050001', 'list_a', true), ('050001', 'list_b', true), ('050002', 'list_c', false)
        ) t(ccn, price_list_id, is_usable)"""
    )
    con.execute(
        """CREATE TABLE stg_prices AS
           SELECT *, 'CPT' AS code_type, 'MRI brain' AS service, true AS in_quality_model
           FROM (VALUES
            ('list_a', '70553', 'p1', 100.0, 'Commercial', true),
            ('list_b', '70553', 'p2', 300.0, 'Commercial', true),
            ('list_a', '70553', 'p3', 200.0, 'Exchange/individual', true),
            ('list_a', '70553', 'p4', 999.0, 'Medicare', true),
            ('list_a', '70553', 'p5', 999.0, 'Commercial', false),
            ('list_a', '80053', 'p3', 20.0, 'Exchange/individual', true),
            ('list_c', '70553', 'p1', 500.0, 'Commercial', true)
           ) t(price_list_id, code, payer_name, negotiated_dollar, line_of_business,
               is_comparable_dollar)"""
    )
    con.execute(f"CREATE TABLE out AS {render('int_hospital_service_commercial')}")
    return con


def test_commercial_pools_lists_and_includes_exchange(commercial: duckdb.DuckDBPyConnection) -> None:
    row = commercial.execute(
        """SELECT n_commercial_rates, n_exchange_rates, median_commercial_rate,
                  median_group_commercial_rate
           FROM out WHERE ccn = '050001' AND code = '70553'"""
    ).fetchone()
    # Medicare and non-comparable rows are out; Exchange is in the main median only.
    assert row == (3, 1, 200.0, 200.0)
    assert scalar(commercial, "SELECT exchange_share FROM out WHERE code = '70553'") == pytest.approx(1 / 3)


def test_exchange_only_service_has_no_group_median(commercial: duckdb.DuckDBPyConnection) -> None:
    row = commercial.execute(
        "SELECT median_commercial_rate, median_group_commercial_rate, exchange_share FROM out WHERE code = '80053'"
    ).fetchone()
    assert row == (20.0, None, 1.0)


def test_unusable_price_lists_are_ignored(commercial: duckdb.DuckDBPyConnection) -> None:
    assert scalar(commercial, "SELECT count(*) FROM out WHERE ccn = '050002'") == 0


# --- int_hospital_covariates --------------------------------------------------------


@pytest.fixture
def covariates() -> duckdb.DuckDBPyConnection:
    """Four acute care hospitals with DSH 0.1-0.4, a CAH, and a hospital missing from POS."""
    con = duckdb.connect()
    con.execute(
        """CREATE TABLE stg_cms_hospitals AS SELECT * FROM (VALUES
            ('050001', 'A', 'Acute Care Hospitals', 'Voluntary non-profit - Church', 4, true, '90001', 'CA'),
            ('050002', 'B', 'Acute Care Hospitals', 'Proprietary', 3, true, '90002', 'CA'),
            ('050003', 'C', 'Acute Care Hospitals', 'Government - Hospital District or Authority', NULL, false, '90003', 'CA'),
            ('050004', 'D', 'Acute Care Hospitals', 'Physician', 2, true, '90004', 'CA'),
            ('051300', 'E', 'Critical Access Hospitals', 'Government - Local', 5, true, '96001', 'CA'),
            ('05127F', 'F', 'Acute Care - Veterans Administration', 'Veterans Health Administration', NULL, false, '92357', 'CA')
        ) t(ccn, hospital_name, hospital_type, hospital_ownership, overall_rating, has_rating, zip_code, state)"""
    )
    con.execute(
        """CREATE TABLE stg_pos_hospitals AS SELECT * FROM (VALUES
            ('050001', '06037', '90001'), ('050002', '06037', '90002'), ('050003', '06037', '90003'),
            ('050004', '06037', '90004'), ('051300', '06089', '96001')
        ) t(ccn, county_fips, zip5)"""
    )
    con.execute(
        """CREATE TABLE stg_ipps_impact AS SELECT ccn, county_fips, dsh_pct::DOUBLE AS dsh_pct FROM (VALUES
            ('050001', '06037', 0.1), ('050002', '06037', 0.2), ('050003', '06037', 0.3),
            ('050004', '06037', 0.4)
        ) t(ccn, county_fips, dsh_pct)  -- DOUBLE, as in stg_ipps_impact"""
    )
    con.execute(
        """CREATE TABLE int_hospital_beds AS
           SELECT ccn, 100 AS beds, 100 AS ipps_beds, false AS beds_differ_over_20pct,
                  true AS pos_is_active
           FROM stg_cms_hospitals"""
    )
    con.execute(
        """CREATE TABLE stg_census_county_income AS SELECT * FROM (VALUES
            ('06037', 80000, 2024), ('06089', 60000, 2024)
        ) t(county_fips, median_household_income, acs_year)"""
    )
    con.execute(
        """CREATE TABLE stg_ruca_zip AS SELECT * FROM (VALUES
            ('90001', 1), ('90002', 1), ('90003', 1), ('90004', 1), ('96001', 4), ('92357', 1)
        ) t(zip5, primary_ruca)"""
    )
    con.execute(
        """CREATE TABLE stg_ahrq_hospital_linkage AS SELECT * FROM (VALUES
            ('050001', 'HSI1', 'System One', 'CP1', 'Parent One'),
            ('050002', 'HSI1', 'System One', 'CP1', 'Parent One'),
            ('050003', NULL, NULL, 'CP2', 'Chain Without System'),
            ('051300', NULL, NULL, 'CP2', 'Chain Without System'),
            ('05127F', NULL, NULL, 'N/A', 'N/A')
        ) t(ccn, health_sys_id, health_sys_name, corp_parent_id, corp_parent_name)"""
    )
    con.execute(
        """CREATE TABLE system_overrides AS
           SELECT '050004' AS ccn, 'HSI1' AS health_sys_id, 'System One' AS health_sys_name,
                  'test' AS reason"""
    )
    con.execute(f"CREATE TABLE out AS {render('int_hospital_covariates')}")
    return con


def test_ownership_groups(covariates: duckdb.DuckDBPyConnection) -> None:
    rows = dict(covariates.execute("SELECT ccn, ownership_group FROM out").fetchall())
    assert rows == {
        "050001": "nonprofit",
        "050002": "for-profit",
        "050003": "government",
        "050004": "for-profit",
        "051300": "government",
        "05127F": "government",
    }


def test_safety_net_is_top_dsh_quartile_of_acute_care(covariates: duckdb.DuckDBPyConnection) -> None:
    # quantile_cont(0.75) of 0.1-0.4 is 0.325, so only 0.4 qualifies.
    rows = dict(covariates.execute("SELECT ccn, is_safety_net FROM out").fetchall())
    assert rows["050004"] is True
    assert rows["050003"] is False
    assert rows["051300"] is None  # not in IPPS: not classified


def test_rural_is_ruca_4_or_more(covariates: duckdb.DuckDBPyConnection) -> None:
    rows = dict(covariates.execute("SELECT ccn, is_rural FROM out").fetchall())
    assert rows["051300"] is True
    assert rows["050001"] is False


def test_location_falls_back_when_not_in_pos(covariates: duckdb.DuckDBPyConnection) -> None:
    row = covariates.execute(
        "SELECT county_fips, county_income, zip5, zip5_source, is_rural FROM out WHERE ccn = '05127F'"
    ).fetchone()
    # No POS or IPPS county, so no income; ZIP falls back to the CMS address.
    assert row == (None, None, "92357", "cms", False)


def test_income_joins_on_county_fips(covariates: duckdb.DuckDBPyConnection) -> None:
    assert scalar(covariates, "SELECT county_income FROM out WHERE ccn = '051300'") == 60000


def test_system_cluster_rules(covariates: duckdb.DuckDBPyConnection) -> None:
    rows = {
        ccn: (cluster, source)
        for ccn, cluster, source in covariates.execute(
            "SELECT ccn, system_cluster_id, system_cluster_source FROM out"
        ).fetchall()
    }
    # AHRQ system.
    assert rows["050001"] == rows["050002"] == ("HSI1", "ahrq_system")
    # Not in AHRQ, but a hand-checked override puts it in the system.
    assert rows["050004"] == ("HSI1", "ahrq_system")
    # Two analyzed hospitals (acute care + CAH) share a parent with no system ID.
    assert rows["050003"] == rows["051300"] == ("corp_parent:CP2", "corporate_parent")
    # 'N/A' is not a parent, and VA hospitals are outside the analyzed types.
    assert rows["05127F"] == ("independent:05127F", "independent")


def test_single_hospital_parent_stays_independent(covariates: duckdb.DuckDBPyConnection) -> None:
    covariates.execute("UPDATE stg_ahrq_hospital_linkage SET corp_parent_id = 'CP3' WHERE ccn = '051300'")
    covariates.execute(f"CREATE OR REPLACE TABLE out2 AS {render('int_hospital_covariates')}")
    cluster = scalar(covariates, "SELECT system_cluster_id FROM out2 WHERE ccn = '050003'")
    assert cluster == "independent:050003"


def test_in_ahrq_flag(covariates: duckdb.DuckDBPyConnection) -> None:
    rows = dict(covariates.execute("SELECT ccn, in_ahrq FROM out").fetchall())
    assert rows["051300"] is True
    assert rows["050004"] is False
