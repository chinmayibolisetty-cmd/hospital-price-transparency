"""Tests for analysis/match_facilities.py, on made-up records."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import match_facilities as mf  # noqa: E402

RECORDS = pd.DataFrame(
    {
        "facid": ["1", "2", "3", "4", "5"],
        "facname": ["MERCY GENERAL HOSPITAL", "ST JOHNS REGIONAL MEDICAL CENTER",
                    "VALLEY HOSPITAL", "VALLEY HOSPITAL EAST", "LONG TERM CARE HOSPITAL"],
        "license_number": ["030000001", "050000002", "060000003", "060000004", "070000005"],
        "hcai_id": ["106000001", None, None, None, None],
        "npi": ["1111111111", "2222222222", "3333333333", "3333333333", None],
        "zip": ["95819", "93030", "90001", "90001", "94000"],
        "ccn": ["050017", "050082", "050100", "050200", "052000"],
    }
)
CMS_CCNS = {"050017", "050082", "050100", "050200"}


def facility(**values: object) -> pd.Series:
    """A Trilliant facility with nothing known except what is given."""
    base = {"hospital_name": "", "location_name": None, "directory_organization_name": None,
            "license_number": None, "ccn_in_license_field": None, "npi_published": None,
            "npi_directory": None, "zip_code": None}
    return pd.Series(base | values)


@pytest.mark.parametrize(
    ("location", "crosswalk", "uses_parent", "expected"),
    [
        ("050017", "050082", False, ("050017", "locations")),  # both valid: newer file wins
        ("059815", "050082", False, ("050082", "crosswalk")),  # 98xx is not a hospital CCN
        ("052000", "050082", False, ("050082", "crosswalk")),  # not in the CMS hospital file
        ("050017", "054093", True, ("054093", "crosswalk")),  # parent's CCN vs its own
        ("059815", None, False, ("059815", "locations")),  # no alternative
        (None, "050082", False, ("050082", "crosswalk")),
        (None, None, False, (None, None)),
    ],
)
def test_choose_ccn(location: str | None, crosswalk: str | None, uses_parent: bool,
                    expected: tuple) -> None:
    assert mf.choose_ccn(location, crosswalk, uses_parent, CMS_CCNS) == expected


@pytest.mark.parametrize(
    ("ccn", "expected"),
    [("050424", True), ("051307", True), ("052032", True), ("053040", True), ("053308", True),
     ("054093", True), ("059815", False), ("050900", False), ("05042", False), (None, False)],
)
def test_is_hospital_ccn(ccn: str | None, expected: bool) -> None:
    assert mf.is_hospital_ccn(ccn) is expected


def test_normalize_name() -> None:
    assert mf.normalize_name("St. John's Hospital, Inc.") == "saint john s hospital"
    assert mf.normalize_name(None) == ""


def test_license_match_scores_best_of_all_names() -> None:
    result = mf.match_facility(
        facility(hospital_name="DIGNITY HEALTH", location_name="Mercy General Hospital",
                 license_number="030000001"),
        RECORDS, CMS_CCNS,
    )
    assert (result["method"], result["status"], result["ccn"]) == ("license", "matched", "050017")
    assert result["score"] == 100


def test_hcai_id_and_ccn_in_license_field() -> None:
    by_hcai = mf.match_facility(facility(license_number="106000001"), RECORDS, CMS_CCNS)
    assert (by_hcai["method"], by_hcai["ccn"]) == ("hcai_id", "050017")
    by_ccn = mf.match_facility(facility(ccn_in_license_field="050082"), RECORDS, CMS_CCNS)
    assert (by_ccn["method"], by_ccn["status"]) == ("ccn_in_license_field", "matched")


def test_npi_shared_by_two_ccns_is_ambiguous() -> None:
    result = mf.match_facility(facility(npi_directory=["3333333333"]), RECORDS, CMS_CCNS)
    assert result["status"] == "ambiguous"


def test_name_zip_needs_a_clear_winner() -> None:
    clear = mf.match_facility(
        facility(hospital_name="Saint Johns Regional Medical Center", zip_code="93030"),
        RECORDS, CMS_CCNS,
    )
    assert (clear["method"], clear["status"], clear["ccn"]) == ("name_zip", "matched", "050082")
    # Both Valley hospitals score high, so neither is accepted.
    close = mf.match_facility(facility(hospital_name="Valley Hospital", zip_code="90001"),
                              RECORDS, CMS_CCNS)
    assert close["status"] == "review"


def test_ccn_outside_cms_file_is_reported() -> None:
    result = mf.match_facility(facility(license_number="070000005"), RECORDS, CMS_CCNS)
    assert result["status"] == "ccn_not_in_cms"


def test_unmatched_when_nothing_fits() -> None:
    assert mf.match_facility(facility(hospital_name="Nowhere"), RECORDS, CMS_CCNS)["status"] == "unmatched"
