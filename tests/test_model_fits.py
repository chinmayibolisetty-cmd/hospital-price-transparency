"""Tests for analysis/model_fits.py and the safety rails in analysis/run_models.py.

All data is simulated with known effects; nothing here touches the real star ratings.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))

import model_fits as mf  # noqa: E402
import run_models  # noqa: E402


@pytest.fixture(scope="module")
def simulated() -> pd.DataFrame:
    """60 hospitals in 20 clusters x 6 services; true stars effect 0.05 on log price."""
    rng = np.random.default_rng(42)
    n_h, n_c, n_s = 60, 20, 6
    cluster_of = rng.integers(0, n_c, n_h)
    stars = rng.integers(1, 6, n_h)
    owner = rng.choice(["nonprofit", "for-profit", "government"], n_h)
    rows = []
    c_eff, h_eff, s_eff = rng.normal(0, 0.2, n_c), rng.normal(0, 0.2, n_h), rng.normal(0, 1.0, n_s)
    for h in range(n_h):
        for s in range(n_s):
            y = 5 + 0.05 * stars[h] + c_eff[cluster_of[h]] + h_eff[h] + s_eff[s] + rng.normal(0, 0.1)
            rows.append(
                {
                    "ccn": f"h{h}", "code": f"s{s}", "system_cluster_id": f"c{cluster_of[h]}",
                    "stars": float(stars[h]), "ownership_group": owner[h],
                    "log_beds": rng.normal(), "log_income": rng.normal(), "y": y,
                    "safety_net": int(h % 4 == 0),
                }
            )
    return pd.DataFrame(rows)


def test_pct() -> None:
    assert mf.pct(0.0) == 0.0
    assert mf.pct(np.log(1.05)) == pytest.approx(5.0)


def test_mixed_model_recovers_stars_effect(simulated: pd.DataFrame) -> None:
    result, _ = mf.fit_mixed(simulated)
    est = mf.coefficient(result, "stars", "t", "test", simulated)
    assert est.ci_low < 0.05 < est.ci_high
    assert est.n_hospitals == 60 and est.n_clusters == simulated["system_cluster_id"].nunique()
    assert est.extra["pct"] == pytest.approx(mf.pct(est.estimate))


def test_variance_components_and_r2(simulated: pd.DataFrame) -> None:
    result, _ = mf.fit_mixed(simulated)
    table = mf.variance_components(result).set_index("component")
    assert {"system", "hospital", "service", "residual", "marginal_r2", "conditional_r2"} <= set(table.index)
    assert 0 < table.loc["marginal_r2", "variance"] < table.loc["conditional_r2", "variance"] < 1
    effects = mf.random_effects(result)
    assert set(effects["component"]) == {"system", "hospital", "service"}
    assert (effects["component"] == "hospital").sum() == 60


def test_linear_combination_se_uses_covariance(simulated: pd.DataFrame) -> None:
    formula = f"{mf.PRIMARY_FORMULA} + safety_net + stars:safety_net"
    result = smf.ols(formula, simulated).fit()
    combo = mf.linear_combination(result, ["stars", "stars:safety_net"], "t", "test", "sum", simulated)
    cov = result.cov_params()
    expected = np.sqrt(cov.loc["stars", "stars"] + cov.loc["stars:safety_net", "stars:safety_net"] + 2 * cov.loc["stars", "stars:safety_net"])
    assert combo.estimate == pytest.approx(result.params["stars"] + result.params["stars:safety_net"])
    assert combo.std_error == pytest.approx(expected)


def test_per_service_models_holm(simulated: pd.DataFrame) -> None:
    estimates = mf.per_service_models(simulated)
    assert len(estimates) == 6
    for e in estimates:
        assert e.extra["p_holm"] >= e.p_value


def test_partial_r2_known_case() -> None:
    rng = np.random.default_rng(1)
    data = pd.DataFrame({"a": rng.normal(size=500), "b": rng.normal(size=500)})
    data["price_index"] = 2 * data["a"] + rng.normal(size=500)
    table = mf.partial_r2(data, {"A": ["a"], "B": ["b"]}).set_index("block")["partial_r2"]
    assert table["A"] == pytest.approx(0.8, abs=0.05)  # 4 / (4 + 1)
    assert table["B"] < 0.02


def test_quantile_models_bootstrap(simulated: pd.DataFrame) -> None:
    hospitals = simulated.groupby("ccn").agg(
        price_index=("y", "mean"), stars=("stars", "first"), ownership_group=("ownership_group", "first"),
        log_beds=("log_beds", "first"), log_income=("log_income", "first"),
        system_cluster_id=("system_cluster_id", "first"),
    ).reset_index()
    estimates = mf.quantile_models(hospitals, (0.5,), reps=30, seed=1)
    assert len(estimates) == 1 and estimates[0].std_error > 0
    again = mf.quantile_models(hospitals, (0.5,), reps=30, seed=1)
    assert again[0].std_error == estimates[0].std_error


def test_ratings_flag_is_required() -> None:
    with pytest.raises(SystemExit):
        run_models.parse_args([])


def test_dry_run_never_writes_to_real_results() -> None:
    assert run_models.output_dir("shuffled") != run_models.output_dir("real")
    assert run_models.output_dir("shuffled").is_relative_to(run_models.RESULTS)


def test_exclude_kaiser_keeps_hospitals_without_a_system() -> None:
    panel = pd.DataFrame({"ccn": ["k", "s", "none"], "is_kaiser": pd.array([True, False, None], dtype="boolean")})
    assert run_models.exclude_kaiser(panel)["ccn"].tolist() == ["s", "none"]
