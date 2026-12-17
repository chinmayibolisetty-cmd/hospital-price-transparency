"""Hospital price index and its bootstrap confidence interval (PLAN.md section 3)."""

import numpy as np
import pandas as pd

MIN_SERVICES = 5


def standardized_index(panel: pd.DataFrame, min_services: int = MIN_SERVICES) -> pd.DataFrame:
    """Mean of within-service z-scores of log hospital medians.

    Standardizing within service removes differences in both price level and spread, so
    no service dominates because its prices vary more. z-scores use every hospital in the
    panel; a hospital then needs at least min_services services to get an index.
    """
    z = panel[["ccn", "code", "y"]].copy()
    by_service = z.groupby("code")["y"]
    z["z"] = (z["y"] - by_service.transform("mean")) / by_service.transform("std")
    index = z.groupby("ccn").agg(price_index=("z", "mean"), n_services=("z", "size")).reset_index()
    return index[index["n_services"] >= min_services].reset_index(drop=True)


def _cell_layout(cells: pd.DataFrame) -> dict[str, np.ndarray]:
    """Sort rates by hospital-service cell and record where each cell starts."""
    cells = cells.sort_values(["ccn", "code"], kind="stable").reset_index(drop=True)
    keys = cells[["ccn", "code"]].drop_duplicates().reset_index(drop=True)
    cell_id = cells.groupby(["ccn", "code"], sort=True).ngroup().to_numpy()
    counts = np.bincount(cell_id)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    return {
        "values": cells["value"].to_numpy(dtype=float),
        "cell_id": cell_id,
        "counts": counts,
        "starts": starts,
        "service": pd.factorize(keys["code"])[0],
        "hospital": pd.factorize(keys["ccn"])[0],
        "hospital_ccn": pd.factorize(keys["ccn"])[1].to_numpy(),
    }


def _cell_medians(values: np.ndarray, cell_id: np.ndarray, counts: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """Median of each cell; values must be grouped by cell in cell order."""
    order = np.lexsort((values, cell_id))
    ordered = values[order]
    lower = ordered[starts + (counts - 1) // 2]
    upper = ordered[starts + counts // 2]
    return (lower + upper) / 2


def _index_from_medians(log_medians: np.ndarray, layout: dict[str, np.ndarray]) -> np.ndarray:
    """Per-hospital mean of within-service z-scores (same rule as standardized_index)."""
    service, hospital = layout["service"], layout["hospital"]
    n_s = np.bincount(service)
    mean = np.bincount(service, log_medians) / n_s
    deviation = log_medians - mean[service]
    sd = np.sqrt(np.bincount(service, deviation**2) / (n_s - 1))
    z = deviation / sd[service]
    return np.bincount(hospital, z) / np.bincount(hospital)


def bootstrap_index(cells: pd.DataFrame, reps: int, seed: int) -> pd.DataFrame:
    """Percentile 95% CI for every hospital's index.

    Each replicate resamples the rates within every hospital-service cell, recomputes the
    medians, re-standardizes within service and recomputes the index (PLAN.md section 3).
    A cell with one rate contributes no resampling variation, so n_rates is returned too.
    """
    layout = _cell_layout(cells)
    rng = np.random.default_rng(seed)
    values, cell_id, counts, starts = (layout[k] for k in ("values", "cell_id", "counts", "starts"))
    draws = np.empty((reps, len(layout["hospital_ccn"])))
    for rep in range(reps):
        picks = starts[cell_id] + (rng.random(len(values)) * counts[cell_id]).astype(int)
        medians = _cell_medians(values[picks], cell_id, counts, starts)
        draws[rep] = _index_from_medians(np.log(medians), layout)
    n_rates = np.bincount(layout["hospital"], counts)
    return pd.DataFrame(
        {
            "ccn": layout["hospital_ccn"],
            "index_ci_low": np.percentile(draws, 2.5, axis=0),
            "index_ci_high": np.percentile(draws, 97.5, axis=0),
            "n_rates": n_rates.astype(int),
        }
    )
