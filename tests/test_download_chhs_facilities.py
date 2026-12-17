"""Tests for ingest/download_chhs_facilities.py. No network; made-up data."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

import download_chhs_facilities as chhs  # noqa: E402

PACKAGE = {
    "result": {
        "name": "licensed-facility-crosswalk",
        "title": "Licensed Facility Crosswalk",
        "metadata_modified": "2025-11-07T02:30:41",
        "resources": [{"id": "abc", "url": "https://example.test/file.xlsx"}],
    }
}


def test_resource_url_and_label() -> None:
    assert chhs.resource_url(PACKAGE, "abc") == "https://example.test/file.xlsx"
    assert chhs.source_label(PACKAGE) == (
        "[Licensed Facility Crosswalk](https://data.chhs.ca.gov/dataset/"
        "licensed-facility-crosswalk), updated 2025-11-07"
    )
    with pytest.raises(ValueError, match="no longer"):
        chhs.resource_url(PACKAGE, "missing")


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://s3.amazonaws.com:443/bucket/file.xlsx?X-Amz-Signature=x",
         "https://s3.amazonaws.com/bucket/file.xlsx?X-Amz-Signature=x"),
        ("https://example.test:8443/file.csv", "https://example.test:8443/file.csv"),
        ("https://example.test/file.csv", "https://example.test/file.csv"),
    ],
)
def test_without_default_port(url: str, expected: str) -> None:
    assert chhs.without_default_port(url) == expected


@pytest.mark.parametrize("suffix", [".csv", ".xlsx"])
def test_read_table_keeps_leading_zeros(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / f"facilities{suffix}"
    frame = pd.DataFrame({"LICENSE_NUMBER": ["030000290"], "CCN": ["050001"], "NPI": [""]})
    frame.to_csv(path, index=False) if suffix == ".csv" else frame.to_excel(path, index=False)

    result = chhs.read_table(path)

    assert result.loc[0, "LICENSE_NUMBER"] == "030000290"
    assert result.loc[0, "CCN"] == "050001"
    assert pd.isna(result.loc[0, "NPI"])


def test_select_columns_drops_others_and_requires_listed() -> None:
    frame = pd.DataFrame({"FACID": ["1"], "CONTACT_EMAIL": ["a@b.test"], "CCN": ["050001"]})
    assert list(chhs.select_columns(frame, ("FACID", "CCN")).columns) == ["FACID", "CCN"]
    assert list(chhs.select_columns(frame, None).columns) == ["FACID", "CONTACT_EMAIL", "CCN"]
    with pytest.raises(ValueError, match="NPI"):
        chhs.select_columns(frame, ("FACID", "NPI"))


def test_locations_never_keep_contact_fields() -> None:
    locations = [r for r in chhs.RESOURCES if r.stem == "cdph_facility_locations"][0]
    assert locations.columns is not None and not locations.keep_original
    personal = {"FACADMIN", "CONTACT_EMAIL", "CONTACT_FAX", "CONTACT_PHONE_NUMBER", "BUSINESS_NAME"}
    assert personal.isdisjoint(locations.columns)
