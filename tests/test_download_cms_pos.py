"""Tests for ingest/download_cms_pos.py. No network; the data is made up."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

import download_cms_pos as pos  # noqa: E402


def make_chunk(rows: list[dict[str, str]]) -> pd.DataFrame:
    """Build a POS-shaped chunk with every needed column plus one extra."""
    base = {name: "x" for name in pos.COLUMNS}
    frame = pd.DataFrame([base | row for row in rows])
    return frame.assign(RN_CNT="5")


def test_keeps_only_california_hospitals() -> None:
    chunk = make_chunk(
        [
            {"PRVDR_NUM": "050001", "STATE_CD": "CA", "PRVDR_CTGRY_CD": "01"},
            {"PRVDR_NUM": "050002", "STATE_CD": "CA", "PRVDR_CTGRY_CD": "02"},  # not a hospital
            {"PRVDR_NUM": "030001", "STATE_CD": "AZ", "PRVDR_CTGRY_CD": "01"},  # other state
        ]
    )
    kept = pos.filter_california_hospitals(chunk)
    assert kept["ccn"].tolist() == ["050001"]
    assert list(kept.columns) == list(pos.COLUMNS.values())


def test_codes_are_zero_padded() -> None:
    chunk = make_chunk(
        [{"PRVDR_NUM": "50001", "STATE_CD": " ca ", "PRVDR_CTGRY_CD": "1", "PRVDR_CTGRY_SBTYP_CD": "1"}]
    )
    kept = pos.filter_california_hospitals(chunk)
    assert kept.iloc[0][["ccn", "provider_category", "provider_subtype"]].tolist() == ["050001", "01", "01"]


def test_terminated_hospitals_are_kept() -> None:
    chunk = make_chunk(
        [{"PRVDR_NUM": "050003", "STATE_CD": "CA", "PRVDR_CTGRY_CD": "01", "PGM_TRMNTN_CD": "01"}]
    )
    assert pos.filter_california_hospitals(chunk)["termination_code"].tolist() == ["01"]


def test_missing_column_raises() -> None:
    chunk = make_chunk([{"STATE_CD": "CA", "PRVDR_CTGRY_CD": "01"}]).drop(columns="BED_CNT")
    with pytest.raises(ValueError, match="BED_CNT"):
        pos.filter_california_hospitals(chunk)


def test_collect_counts_national_rows_across_chunks() -> None:
    first = make_chunk([{"PRVDR_NUM": "050001", "STATE_CD": "CA", "PRVDR_CTGRY_CD": "01"}])
    second = make_chunk(
        [
            {"PRVDR_NUM": "050002", "STATE_CD": "CA", "PRVDR_CTGRY_CD": "01"},
            {"PRVDR_NUM": "100001", "STATE_CD": "FL", "PRVDR_CTGRY_CD": "01"},
        ]
    )
    hospitals, national_rows = pos.collect([first, second])
    assert national_rows == 3
    assert hospitals["ccn"].tolist() == ["050001", "050002"]


def test_collect_rejects_duplicate_ccns() -> None:
    row = {"PRVDR_NUM": "050001", "STATE_CD": "CA", "PRVDR_CTGRY_CD": "01"}
    with pytest.raises(ValueError, match="Duplicate"):
        pos.collect([make_chunk([row]), make_chunk([row])])


def test_collect_rejects_no_california_hospitals() -> None:
    chunk = make_chunk([{"PRVDR_NUM": "030001", "STATE_CD": "AZ", "PRVDR_CTGRY_CD": "01"}])
    with pytest.raises(ValueError, match="No California"):
        pos.collect([chunk])


def test_write_parquet_leaves_no_partial_file(tmp_path: Path) -> None:
    path = tmp_path / "pos.parquet"
    pos.write_parquet(pd.DataFrame({"ccn": ["050001"]}), path)
    assert pd.read_parquet(path)["ccn"].tolist() == ["050001"]
    assert not path.with_name("pos.parquet.part").exists()
