"""Tests for ingest/download_cms_hospitals.py. No network; the data is made up."""

import hashlib
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

import download_cms_hospitals as cms  # noqa: E402


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    """Write a two-hospital CSV with one column the project does not need."""
    rows = [{name: "x" for name in cms.COLUMNS} for _ in range(2)]
    rows[0] |= {"Facility ID": "050001", "ZIP Code": "01234", "Hospital overall rating": "4"}
    rows[1] |= {
        "Facility ID": "050002",
        "Hospital overall rating": "Not Available",
        "Hospital overall rating footnote": "",
    }
    path = tmp_path / "hospitals.csv"
    pd.DataFrame(rows).assign(**{"Telephone Number": "555"}).to_csv(path, index=False)
    return path


def test_parquet_round_trip_preserves_text(csv_path: Path, tmp_path: Path) -> None:
    parquet = tmp_path / "hospitals.parquet"
    cms.write_parquet(cms.read_and_select(csv_path), parquet)
    result = pd.read_parquet(parquet)

    assert list(result.columns) == list(cms.COLUMNS.values())
    assert result["facility_id"].tolist() == ["050001", "050002"]
    assert result["zip_code"].iloc[0] == "01234"
    assert result["overall_rating"].tolist() == ["4", "Not Available"]
    assert pd.isna(result["overall_rating_footnote"].iloc[1])


def test_missing_column_raises(csv_path: Path) -> None:
    pd.read_csv(csv_path, dtype=str).drop(columns="State").to_csv(csv_path, index=False)
    with pytest.raises(ValueError, match="State"):
        cms.read_and_select(csv_path)


def test_empty_file_raises(csv_path: Path) -> None:
    pd.read_csv(csv_path, dtype=str).head(0).to_csv(csv_path, index=False)
    with pytest.raises(ValueError, match="no rows"):
        cms.read_and_select(csv_path)


def test_parse_csv_url() -> None:
    url = "https://example.test/Hospital_General_Information.csv"
    assert cms.parse_csv_url({"distribution": [{"downloadURL": url}]}) == url
    assert cms.parse_csv_url({"distribution": [{"data": {"downloadURL": url}}]}) == url
    with pytest.raises(ValueError, match="No CSV"):
        cms.parse_csv_url({"distribution": []})


def test_manifest_rerun_replaces_line(csv_path: Path, tmp_path: Path) -> None:
    manifest = tmp_path / "MANIFEST.md"
    header = "| File | Source | Download date | Rows | SHA-256 |\n| --- | --- | --- | --- | --- |\n"
    other = "| other.csv | x | 2026-01-01 | 9 | abc |\n"
    manifest.write_text(header + other)

    cms.update_manifest(manifest, csv_path, 1, date(2026, 12, 15))
    cms.update_manifest(manifest, csv_path, 2, date(2026, 12, 15))

    text = manifest.read_text()
    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    assert text.startswith(header + other)
    assert text.count("hospitals.csv") == 1
    assert text.endswith(f"| 2026-12-15 | 2 | {digest} |\n")
