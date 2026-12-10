"""Annual tract EV paths from stored logistic parameters.

Does not refit gamma. Forecast years in the pipeline parquet can be a subset;
2025–2050 is evaluated from K, gamma, and the 2024–2050 fleet line.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evload.adoption.fleet import fleet_for_year
from evload.adoption.logistic import logistic_f
from evload.paths import Paths, load_methodology

ANNUAL_YEARS = list(range(2025, 2051))
PARAM_KEYS = ["tract_id", "scenario"]


def fitted_parameters(forecast: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "tract_id",
        "county_id",
        "state_id",
        "state_name",
        "scenario",
        "scenario_label",
        "R_i",
        "K_i_S",
        "alpha_S",
        "gamma_i_S",
    ]
    # Exploratory forecasts may carry one midpoint per tract. The production
    # file has no such column and keeps the YAML midpoint.
    if "y_half" in forecast.columns:
        cols.append("y_half")
    missing = [c for c in cols if c not in forecast.columns]
    if missing:
        raise KeyError(f"Forecast is missing {missing}")
    return forecast.drop_duplicates(PARAM_KEYS)[cols].copy()


def annual_from_parameters(
    params: pd.DataFrame,
    features: pd.DataFrame,
    methodology: dict,
    years: list[int] | None = None,
) -> pd.DataFrame:
    """One row per tract, year, and scenario.

    ``penetration`` is the logistic f. ``vehicle_stock`` is the forecast fleet
    path. ``EV_count`` is their product.
    """
    years = list(years or ANNUAL_YEARS)
    y_half = float(methodology["logistic"]["y_half"])
    params = params.copy()
    stock = features[["tract_id", "V_2024", "vehicle_stock"]].drop_duplicates("tract_id").copy()
    params["tract_id"] = params["tract_id"].astype(str)
    stock["tract_id"] = stock["tract_id"].astype(str)
    base = params.merge(stock, on="tract_id", how="left")
    if base["V_2024"].isna().any() or base["vehicle_stock"].isna().any():
        raise ValueError("Some tracts are missing V_2024 or vehicle_stock")
    v2024 = base["V_2024"].to_numpy(dtype=float)
    v2050 = base["vehicle_stock"].to_numpy(dtype=float)
    k = base["K_i_S"].to_numpy(dtype=float)
    gamma = base["gamma_i_S"].to_numpy(dtype=float)
    if "y_half" in base.columns:
        y_half = base["y_half"].to_numpy(dtype=float)
    frames = []
    for year in years:
        v = fleet_for_year(v2024, v2024, v2050, int(year), methodology)
        f = np.asarray(logistic_f(float(year), k, gamma, y_half), dtype=float)
        part = base[
            [
                "tract_id",
                "scenario",
                "scenario_label",
                "state_id",
                "county_id",
                "state_name",
                "R_i",
                "K_i_S",
                "gamma_i_S",
            ]
        ].copy()
        part["year"] = int(year)
        part["vehicle_stock"] = v
        part["penetration"] = f
        part["EV_count"] = v * f
        frames.append(part)
    out = pd.concat(frames, ignore_index=True)
    return out[
        [
            "tract_id",
            "year",
            "scenario",
            "scenario_label",
            "state_id",
            "county_id",
            "state_name",
            "R_i",
            "K_i_S",
            "gamma_i_S",
            "EV_count",
            "vehicle_stock",
            "penetration",
        ]
    ]


def write_annual_tracts(paths: Paths, dest: Path | None = None) -> Path:
    methodology = load_methodology(paths)
    forecast = pd.read_parquet(paths.out_adoption / "tract_adoption_forecast.parquet")
    features = pd.read_parquet(paths.out_adoption / "tract_features.parquet")
    annual = annual_from_parameters(fitted_parameters(forecast), features, methodology)
    dest = dest or (paths.out_adoption / "tract_adoption_annual.parquet")
    dest.parent.mkdir(parents=True, exist_ok=True)
    annual.to_parquet(dest, index=False)
    return dest
