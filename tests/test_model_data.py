"""Tests for analysis/model_data.py. No database; the data is made up."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import model_data as md  # noqa: E402

FLAGS = [
    "is_missing_dollar", "is_under_1_dollar", "is_over_50x_median", "is_under_50th_median", "is_nondollar_price_list", "is_duplicate",
    "is_professional_revenue_code", "is_stale_file", "billing_class_unknown",
]


def rate(value: float, lob: str = "Commercial", **flags: bool) -> dict:
    """One rate row for hospital 050001, service 70553, with every flag false by default."""
    row = {
        "ccn": "050001", "code": "70553", "payer_parent": "P", "line_of_business": lob,
        "negotiated_dollar": value, "rate_basis": "fee_schedule",
    }
    row |= {f: False for f in FLAGS}
    return row | flags


@pytest.fixture
def rates() -> pd.DataFrame:
    return pd.DataFrame(
        [
            rate(100),
            rate(200, "Exchange/individual"),
            rate(300, "Medicare"),
            rate(400, is_stale_file=True),
            rate(500, billing_class_unknown=True),
            rate(600, is_duplicate=True),
            rate(700, rate_basis="per_diem"),
            rate(800, is_under_50th_median=True),
            rate(900, is_nondollar_price_list=True),
        ]
    )


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (md.MedianOptions("commercial"), [100, 200, 500]),
        (md.MedianOptions("group_commercial"), [100, 500]),
        (md.MedianOptions("all"), [100, 200, 300, 500]),
        (md.MedianOptions("commercial", include_stale=True), [100, 200, 400, 500]),
        (md.MedianOptions("commercial", drop_unknown_billing=True), [100, 200]),
        (md.MedianOptions("commercial", keep_low_rates=True), [100, 200, 500, 800]),
        (md.MedianOptions("commercial", keep_nondollar_lists=True), [100, 200, 500, 900]),
    ],
)
def test_comparable_mask_options(rates: pd.DataFrame, options: md.MedianOptions, expected: list[int]) -> None:
    kept = rates.loc[md.comparable_mask(rates, options), "negotiated_dollar"]
    assert sorted(kept.tolist()) == expected


def test_unknown_payer_scope_raises(rates: pd.DataFrame) -> None:
    with pytest.raises(ValueError, match="payer scope"):
        md.comparable_mask(rates, md.MedianOptions("medicaid"))


def test_hospital_service_median(rates: pd.DataFrame) -> None:
    medians = md.hospital_service_medians(rates, md.MedianOptions())
    assert medians.to_dict("records") == [{"ccn": "050001", "code": "70553", "median_rate": 200.0, "n_rates": 3}]


@pytest.fixture
def hospitals() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "ccn": [f"0500{i:02d}" for i in range(8)],
            "hospital_type": [md.ACUTE] * 5 + [md.CRITICAL_ACCESS] * 3,
            "has_rating": [True, True, True, True, False, True, True, False],
            "overall_rating": [1, 2, 3, 4, None, 5, 1, None],
        }
    )


def test_shuffle_keeps_ratings_within_type(hospitals: pd.DataFrame) -> None:
    shuffled = md.shuffle_ratings(hospitals, seed=1)
    for kind in [md.ACUTE, md.CRITICAL_ACCESS]:
        before = hospitals.loc[hospitals["hospital_type"] == kind, "overall_rating"].dropna()
        after = shuffled.loc[shuffled["hospital_type"] == kind, "overall_rating"].dropna()
        assert sorted(before) == sorted(after)
    assert shuffled["overall_rating"].isna().tolist() == hospitals["overall_rating"].isna().tolist()


def test_shuffle_is_reproducible_and_changes_order(hospitals: pd.DataFrame) -> None:
    def ratings(seed: int) -> list[float]:
        return md.shuffle_ratings(hospitals, seed)["overall_rating"].fillna(0).tolist()

    assert ratings(7) == ratings(7)
    original = hospitals["overall_rating"].fillna(0).tolist()
    assert any(ratings(s) != original for s in range(5))


def test_shuffle_does_not_modify_input(hospitals: pd.DataFrame) -> None:
    original = hospitals.copy()
    md.shuffle_ratings(hospitals, seed=3)
    pd.testing.assert_frame_equal(hospitals, original)


def test_build_panel_complete_case_and_logs() -> None:
    medians = pd.DataFrame({"ccn": ["A", "B", "C", "D"], "code": "x", "median_rate": [np.e, 1.0, 1.0, 1.0], "n_rates": 1})
    hospitals = pd.DataFrame(
        {
            "ccn": ["A", "B", "C", "D"],
            "hospital_type": [md.ACUTE, md.ACUTE, md.ACUTE, md.CRITICAL_ACCESS],
            "has_rating": [True, False, True, True],
            "overall_rating": [4, None, 3, 2],
            "beds": [np.e, 10, None, 10],
            "county_income": [np.e**2, 1, 1, 1],
            "is_safety_net": pd.array([True, None, False, None], dtype="boolean"),
        }
    )
    panel = md.build_panel(medians, hospitals)
    # B has no rating, C no beds, D is not acute care.
    assert panel["ccn"].tolist() == ["A"]
    row = panel.iloc[0]
    assert (row["y"], row["log_beds"], row["log_income"], row["stars"], row["safety_net"]) == pytest.approx((1, 1, 2, 4, 1))


def test_build_panel_can_keep_unrated_for_comparison() -> None:
    medians = pd.DataFrame({"ccn": ["A", "B"], "code": "x", "median_rate": [1.0, 2.0], "n_rates": 1})
    hospitals = pd.DataFrame(
        {
            "ccn": ["A", "B"], "hospital_type": md.ACUTE, "has_rating": [True, False],
            "overall_rating": [4, None], "beds": [10, 10], "county_income": [1, 1],
            "is_safety_net": pd.array([None, None], dtype="boolean"),
        }
    )
    assert md.build_panel(medians, hospitals)["ccn"].tolist() == ["A"]
    assert md.build_panel(medians, hospitals, require_rating=False)["ccn"].tolist() == ["A", "B"]
