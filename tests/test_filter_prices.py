"""Tests for the filter cell in ingest/colab_filter_prices.ipynb. No network; made-up data."""

import json
from pathlib import Path
from typing import Any

import duckdb
import pytest

NOTEBOOK = Path(__file__).resolve().parents[1] / "ingest" / "colab_filter_prices.ipynb"

TEXT_COLUMNS = [
    "cpt", "hcpcs", "ms_drg", "payer_name", "payer_name_raw", "payer_parent", "payer_kind",
    "line_of_business", "plan_name", "methodology", "standard_charge_algorithm", "setting",
    "billing_class", "description", "all_codes", "additional_generic_notes",
    "additional_payer_notes", "normalization_notes",
]
NUMBER_COLUMNS = [
    "standard_charge_dollar", "standard_charge_percentage", "estimated_amount",
    "gross_charge", "discounted_cash", "minimum", "maximum",
]


@pytest.fixture(scope="module")
def notebook() -> dict[str, Any]:
    """Run only the notebook's filter cell and return what it defines."""
    cells = ["".join(c["source"]) for c in json.loads(NOTEBOOK.read_text())["cells"]]
    (filter_cell,) = [source for source in cells if source.startswith("# Filter logic.")]
    namespace: dict[str, Any] = {}
    exec(filter_cell, namespace)
    return namespace


@pytest.fixture
def con(notebook: dict[str, Any]) -> duckdb.DuckDBPyConnection:
    """Filter a small dataset: a and b share a list, c has its own, d is old, e is in NY."""
    con = duckdb.connect()
    con.execute(
        """CREATE TABLE hospital_info AS
           SELECT *, 'Hospital ' || internal_id AS hospital_name, 'L1' AS license_number,
                  ['123'] AS type_2_npi, ['456'] AS directory_organization_npis,
                  DATE '2026-04-01' AS mrf_effective_date
           FROM (VALUES ('a', DATE '2026-10-02', 'CA', 'shared', true),
                        ('b', DATE '2026-10-02', 'CA', 'shared', true),
                        ('c', DATE '2026-10-02', 'CA', 'own', true),
                        ('c', DATE '2026-09-01', 'CA', 'old', false),
                        ('e', DATE '2026-10-02', 'NY', 'ny', true))
                t(internal_id, run_date, hospital_state, mrf_content_hash, is_current)"""
    )
    columns = ", ".join([f"{c} VARCHAR" for c in TEXT_COLUMNS] + [f"{c} DOUBLE" for c in NUMBER_COLUMNS])
    con.execute(f"CREATE TABLE raw_prices (internal_id VARCHAR, run_date DATE, {columns})")
    con.execute(
        """INSERT INTO raw_prices (internal_id, run_date, cpt, hcpcs, ms_drg, standard_charge_dollar)
           VALUES ('a', '2026-10-02', '70553', NULL, NULL, 100),
                  ('b', '2026-10-02', '70553', NULL, NULL, 100),
                  ('c', '2026-10-02', NULL, '80053', NULL, 10),
                  ('c', '2026-10-02', '80053', '80053', NULL, 11),
                  ('c', '2026-10-02', NULL, NULL, '470', 30000),
                  ('c', '2026-10-02', NULL, NULL, '807', 9000),
                  ('c', '2026-10-02', '470', NULL, NULL, 1),
                  ('c', '2026-10-02', '99999', NULL, NULL, 1),
                  ('c', '2026-09-01', '70553', NULL, NULL, 90),
                  ('e', '2026-10-02', '70553', NULL, NULL, 80)"""
    )
    notebook["create_services"](con)
    notebook["create_facilities"](con)
    notebook["create_prices"](con, "raw_prices")
    return con


def test_filter_keeps_only_expected_rows(con: duckdb.DuckDBPyConnection) -> None:
    rows = con.execute(
        "SELECT internal_id, code, code_type, standard_charge_dollar FROM prices ORDER BY ALL"
    ).fetchall()
    assert rows == [
        ("a", "70553", "CPT", 100.0),  # b's identical copy is dropped
        ("c", "470", "MS-DRG", 30000.0),  # 470 in the CPT column is not MS-DRG 470
        ("c", "80053", "CPT", 10.0),  # CPT code published in the hcpcs column
        ("c", "80053", "CPT", 11.0),  # in both columns, but counted once
        ("c", "807", "MS-DRG", 9000.0),
    ]


def test_facilities_keep_every_current_california_site(con: duckdb.DuckDBPyConnection) -> None:
    rows = con.execute(
        """SELECT internal_id, price_list_id, is_representative, facilities_sharing_list
           FROM facilities ORDER BY 1"""
    ).fetchall()
    assert rows == [("a", "shared", True, 2), ("b", "shared", False, 2), ("c", "own", True, 1)]


def test_service_codes_are_unique(notebook: dict[str, Any]) -> None:
    codes = [code for _, code, _ in notebook["SERVICES"]]
    assert len(codes) == len(set(codes)) == 15
