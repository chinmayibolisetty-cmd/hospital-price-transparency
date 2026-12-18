"""Test the rules in dbt/models/staging/stg_prices.sql on made-up rows."""

from pathlib import Path

import duckdb
import pytest
from jinja2 import Template

MODEL = Path(__file__).resolve().parents[1] / "dbt/models/staging/stg_prices.sql"
EXTRA_TEXT = (
    "service code_type payer_name_raw payer_parent payer_kind line_of_business plan_name "
    "standard_charge_algorithm description all_codes additional_generic_notes "
    "additional_payer_notes normalization_notes price_list_id internal_id"
).split()
EXTRA_NUMBERS = (
    "standard_charge_percentage estimated_amount gross_charge discounted_cash "
    "min_negotiated max_negotiated"
).split()

# payer_name labels each case: setting, billing class, methodology, dollars, file date.
ROWS = """
    ('normal',       'outpatient', 'facility',     'fee schedule', 100,   '2026-04-01'),
    ('twin',         'outpatient', 'facility',     'case rate',    100,   '2026-04-01'),
    ('twin',         'outpatient', 'facility',     'case rate',    100,   '2026-04-01'),
    ('unknown',      'outpatient', NULL,           'fee schedule', 100,   '2026-04-01'),
    ('physician',    'outpatient', 'professional', 'fee schedule', 100,   '2026-04-01'),
    ('exactly_50x',  'outpatient', 'facility',     'fee schedule', 5000,  '2026-04-01'),
    ('over_50x',     'outpatient', 'facility',     'fee schedule', 5001,  '2026-04-01'),
    ('high_setting', 'inpatient',  'facility',     'fee schedule', 5001,  '2026-04-01'),
    ('penny',        'outpatient', 'facility',     'fee schedule', 0.01,  '2026-04-01'),
    ('one_dollar',   'outpatient', 'facility',     'fee schedule', 1,     '2026-04-01'),
    ('exactly_50th', 'outpatient', 'facility',     'fee schedule', 2,     '2026-04-01'),
    ('under_50th',   'outpatient', 'facility',     'fee schedule', 1.99,  '2026-04-01'),
    ('no_dollar',    'outpatient', 'facility',     'fee schedule', NULL,  '2026-04-01'),
    ('percent',      'outpatient', 'facility',     'percent of total billed charges', 100, '2026-04-01'),
    ('no_method',    'outpatient', 'facility',     NULL,           100,   '2026-04-01'),
    ('12_months',    'outpatient', 'facility',     'fee schedule', 100,   '2025-10-02'),
    ('stale',        'outpatient', 'facility',     'fee schedule', 100,   '2025-10-01'),
    ('prof_rc',      'outpatient', 'facility',     'fee schedule', 100,   '2026-04-01')
"""


@pytest.fixture(scope="module")
def con() -> duckdb.DuckDBPyConnection:
    """Run the model's SQL against the rows above."""
    con = duckdb.connect()
    extra = "".join(f", NULL::VARCHAR AS {c}" for c in EXTRA_TEXT)
    extra += "".join(f", NULL::DOUBLE AS {c}" for c in EXTRA_NUMBERS)
    con.execute(
        f"""CREATE TABLE raw_prices AS
            SELECT payer_name, setting, billing_class, methodology,
                   dollars::DOUBLE AS standard_charge_dollar, file_date::DATE AS mrf_effective_date,
                   DATE '2026-10-02' AS crawl_date, '70553' AS code{extra}
            FROM (VALUES {ROWS}) t(payer_name, setting, billing_class, methodology, dollars, file_date)"""
    )
    con.execute("UPDATE raw_prices SET all_codes = 'CPT:70553 | RC:0975' WHERE payer_name = 'prof_rc'")
    con.execute("UPDATE raw_prices SET all_codes = 'CPT:70553 | RC:0610' WHERE payer_name = 'normal'")
    con.execute(
        """CREATE TABLE services AS SELECT '70553' AS code, 'CPT' AS code_type,
           NULL::VARCHAR AS code_billing_note, true AS in_quality_model"""
    )
    sql = Template(MODEL.read_text()).render(
        source=lambda *_: "raw_prices", ref=lambda *_: "services"
    )
    con.execute(f"CREATE TABLE stg_prices AS {sql}")
    return con


def payers(con: duckdb.DuckDBPyConnection, condition: str) -> list[str]:
    """Return the sorted payer labels of the rows matching a condition."""
    query = f"SELECT payer_name FROM stg_prices WHERE {condition} ORDER BY 1"
    return [row[0] for row in con.execute(query).fetchall()]


def test_only_professional_rows_are_dropped(con: duckdb.DuckDBPyConnection) -> None:
    assert len(payers(con, "true")) == 17
    assert "physician" not in payers(con, "true")


@pytest.mark.parametrize(
    ("flag", "expected"),
    [
        ("billing_class_unknown", ["unknown"]),
        ("is_stale_file", ["stale"]),
        ("is_missing_dollar", ["no_dollar"]),
        ("is_under_1_dollar", ["penny"]),
        ("is_over_50x_median", ["over_50x"]),
        # Outpatient median is 100, so the cutoff is 2 (strictly below).
        ("is_under_50th_median", ["one_dollar", "penny", "under_50th"]),
        ("is_duplicate", ["twin"]),
        ("is_professional_revenue_code", ["prof_rc"]),
        ("rate_basis = 'missing'", ["no_method"]),
        (
            "is_comparable_dollar",
            ["12_months", "exactly_50th", "exactly_50x", "high_setting", "normal", "twin", "unknown"],
        ),
    ],
)
def test_flags(con: duckdb.DuckDBPyConnection, flag: str, expected: list[str]) -> None:
    assert payers(con, flag) == expected


def test_service_details_are_joined(con: duckdb.DuckDBPyConnection) -> None:
    assert con.execute("SELECT bool_and(in_quality_model) FROM stg_prices").fetchone()[0]


def test_row_ids_are_unique(con: duckdb.DuckDBPyConnection) -> None:
    assert con.execute("SELECT count(*) = count(DISTINCT price_row_id) FROM stg_prices").fetchone()[0]


def build_lists(rows: str) -> duckdb.DuckDBPyConnection:
    """Run the model on rows given as (price_list_id, code, dollars, gross_charge)."""
    con = duckdb.connect()
    text = [c for c in EXTRA_TEXT if c not in ("price_list_id",)]
    numbers = [c for c in EXTRA_NUMBERS if c != "gross_charge"]
    extra = "".join(f", NULL::VARCHAR AS {c}" for c in text)
    extra += "".join(f", NULL::DOUBLE AS {c}" for c in numbers)
    con.execute(
        f"""CREATE TABLE raw_prices AS
            SELECT price_list_id, code, dollars::DOUBLE AS standard_charge_dollar,
                   gross::DOUBLE AS gross_charge, 'p' || row_number() OVER () AS payer_name,
                   'outpatient' AS setting, 'facility' AS billing_class, 'fee schedule' AS methodology,
                   DATE '2026-04-01' AS mrf_effective_date, DATE '2026-10-02' AS crawl_date{extra}
            FROM (VALUES {rows}) t(price_list_id, code, dollars, gross)"""
    )
    con.execute(
        """CREATE TABLE services AS SELECT code, 'CPT' AS code_type, NULL::VARCHAR AS code_billing_note,
           true AS in_quality_model FROM (VALUES ('a'), ('b'), ('c'), ('d')) t(code)"""
    )
    sql = Template(MODEL.read_text()).render(source=lambda *_: "raw_prices", ref=lambda *_: "services")
    con.execute(f"CREATE TABLE stg_prices AS {sql}")
    return con


def test_nondollar_price_list_rule() -> None:
    con = build_lists(
        """
        ('L1', 'a', 1.15, 500), ('L1', 'b', 1.15, 900), ('L1', 'c', 1.15, 200), ('L1', 'd', 800, 900),
        ('L2', 'a', 1.15, 500), ('L2', 'b', 1.15, 900), ('L2', 'c', 700, 900),
        ('L3', 'a', 1.15, 50),  ('L3', 'b', 1.15, 90),  ('L3', 'c', 1.15, 80),
        ('L4', 'a', 1.00, 500), ('L4', 'b', 1.15, 500), ('L4', 'c', 1.30, 500)
        """
    )
    flagged = con.execute(
        "SELECT price_list_id, bool_and(is_nondollar_price_list), bool_or(is_comparable_dollar) "
        "FROM stg_prices GROUP BY 1 ORDER BY 1"
    ).fetchall()
    # L1: same value on 3 services with gross > $100 -> whole list out, even its $800 row.
    # L2: only 2 services. L3: gross charges under $100. L4: 3 different values, none recurring.
    assert flagged[0] == ("L1", True, False)
    assert [row[1] for row in flagged[1:]] == [False, False, False]
