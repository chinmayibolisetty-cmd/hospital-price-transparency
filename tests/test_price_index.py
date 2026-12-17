"""Tests for analysis/price_index.py on made-up data."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import price_index as pi  # noqa: E402


def panel_from(prices: dict[str, dict[str, float]]) -> pd.DataFrame:
    """{ccn: {code: median}} -> panel with y = log median."""
    rows = [(ccn, code, np.log(v)) for ccn, codes in prices.items() for code, v in codes.items()]
    return pd.DataFrame(rows, columns=["ccn", "code", "y"])


def test_index_is_mean_of_within_service_z() -> None:
    panel = panel_from({"A": {"s1": 1, "s2": 10}, "B": {"s1": np.e, "s2": 10 * np.e}, "C": {"s1": np.e**2, "s2": 10 * np.e**2}})
    index = pi.standardized_index(panel, min_services=2).set_index("ccn")["price_index"]
    # log medians are 0, 1, 2 (+const) in each service: z = -1, 0, 1.
    assert index.to_dict() == pytest.approx({"A": -1.0, "B": 0.0, "C": 1.0})


def test_index_needs_min_services() -> None:
    panel = panel_from({"A": {"s1": 1, "s2": 2}, "B": {"s1": 2}, "C": {"s1": 3, "s2": 4}})
    index = pi.standardized_index(panel, min_services=2)
    assert index["ccn"].tolist() == ["A", "C"]


def make_cells(values: dict[tuple[str, str], list[float]]) -> pd.DataFrame:
    rows = [(ccn, code, v) for (ccn, code), vs in values.items() for v in vs]
    return pd.DataFrame(rows, columns=["ccn", "code", "value"])


def test_bootstrap_matches_point_index_when_rates_are_constant() -> None:
    cells = make_cells({("A", "s1"): [1, 1], ("B", "s1"): [2, 2, 2], ("C", "s1"): [4], ("A", "s2"): [5], ("B", "s2"): [6], ("C", "s2"): [9]})
    ci = pi.bootstrap_index(cells, reps=50, seed=1).set_index("ccn")
    medians = cells.groupby(["ccn", "code"], as_index=False)["value"].median()
    point = pi.standardized_index(medians.assign(y=np.log(medians["value"])), min_services=1).set_index("ccn")["price_index"]
    assert ci["index_ci_low"].to_numpy() == pytest.approx(point.to_numpy())
    assert ci["index_ci_high"].to_numpy() == pytest.approx(point.to_numpy())
    assert ci["n_rates"].to_dict() == {"A": 3, "B": 4, "C": 2}


def test_bootstrap_is_reproducible_and_covers_point() -> None:
    rng = np.random.default_rng(0)
    cells = make_cells({(h, s): list(rng.lognormal(i, 0.5, 15)) for i, h in enumerate("ABCD") for s in ("s1", "s2")})
    a = pi.bootstrap_index(cells, reps=200, seed=5)
    b = pi.bootstrap_index(cells, reps=200, seed=5)
    pd.testing.assert_frame_equal(a, b)
    medians = cells.groupby(["ccn", "code"], as_index=False)["value"].median()
    point = pi.standardized_index(medians.assign(y=np.log(medians["value"])), min_services=1)
    merged = point.merge(a, on="ccn")
    assert ((merged["index_ci_low"] <= merged["price_index"]) & (merged["price_index"] <= merged["index_ci_high"])).all()
    assert (merged["index_ci_high"] > merged["index_ci_low"]).all()


def test_cell_medians_even_and_odd() -> None:
    values = np.array([3.0, 1.0, 2.0, 10.0, 20.0])
    cell_id = np.array([0, 0, 0, 1, 1])
    medians = pi._cell_medians(values, cell_id, np.array([3, 2]), np.array([0, 3]))
    assert medians.tolist() == [2.0, 15.0]
