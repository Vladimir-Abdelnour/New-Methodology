"""Early-adoption EAPI decomposition tables."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evload.paths import Paths


def _weighted_mean(df: pd.DataFrame, col: str, weight_col: str = "V_i_y") -> float:
    w = df[weight_col].to_numpy(dtype=float)
    v = df[col].to_numpy(dtype=float)
    tot = float(w.sum())
    return float(np.average(v, weights=w)) if tot > 0 else np.nan


def _rollup(fc: pd.DataFrame, group_col: str) -> pd.DataFrame:
    y25 = fc[fc["year"] == 2025].copy()
    y35 = fc[fc["year"] == 2035].copy()
    keys = [group_col] if group_col != "state_id" else ["state_id", "state_name"]
    if group_col == "county_id":
        keys = ["county_id", "state_id", "state_name"]
    rows = []
    for key_vals, g25 in y25.groupby(keys):
        g35 = y35
        for k, v in zip(keys, key_vals if isinstance(key_vals, tuple) else (key_vals,)):
            g35 = g35[g35[k] == v]
        if g35.empty:
            continue
        v25 = float(g25["V_i_y"].sum())
        v35 = float(g35["V_i_y"].sum())
        ev25 = float(g25["EV_count"].sum())
        ev35 = float(g35["EV_count"].sum())
        pen25 = ev25 / v25 if v25 > 0 else np.nan
        pen35 = ev35 / v35 if v35 > 0 else np.nan
        row = {k: v for k, v in zip(keys, key_vals if isinstance(key_vals, tuple) else (key_vals,))}
        row.update(
            {
                "n_tracts": int(len(g25)),
                "v_2025": v25,
                "v_2035": v35,
                "ev_2025": ev25,
                "ev_2035": ev35,
                "pen_2025_pct": 100.0 * pen25,
                "pen_2035_pct": 100.0 * pen35,
                "pp_increase_stock_weighted": 100.0 * (pen35 - pen25),
                "R_i": _weighted_mean(g25, "R_i"),
                "r_inc": _weighted_mean(g25, "r_inc"),
                "r_edu": _weighted_mean(g25, "r_edu"),
                "r_state": _weighted_mean(g25, "r_state") if "r_state" in g25.columns else np.nan,
            }
        )
        row["contrib_inc"] = 0.50 * row["r_inc"]
        row["contrib_edu"] = 0.25 * row["r_edu"]
        row["contrib_state"] = 0.25 * row["r_state"] if np.isfinite(row["r_state"]) else np.nan
        rows.append(row)
    out = pd.DataFrame(rows)
    if not out.empty and "pp_increase_stock_weighted" in out.columns:
        out["rank"] = out["pp_increase_stock_weighted"].rank(ascending=False, method="first")
        out["rank"] = out["rank"].fillna(0).astype(int)
        out.loc[out["rank"] == 0, "rank"] = pd.NA
        out = out.sort_values("pp_increase_stock_weighted", ascending=False, na_position="last")
    return out


def write_early_adoption_tables(paths: Paths, out_dir: Path, *, scenario: float = 0.60) -> tuple[Path, Path]:
    fc = pd.read_parquet(paths.out_adoption / "tract_adoption_forecast.parquet")
    feat = pd.read_parquet(paths.out_adoption / "tract_features.parquet")
    fc = fc[np.isclose(fc["scenario"], float(scenario))].merge(
        feat[["tract_id", "income_index", "education_index"]],
        on="tract_id",
        how="left",
    )
    fc["r_inc"] = fc["income_index"]
    fc["r_edu"] = fc["education_index"]
    state = _rollup(fc, "state_id")
    county = _rollup(fc, "county_id")
    state_path = out_dir / "early_adoption_state_eapi_decomposition.parquet"
    county_path = out_dir / "early_adoption_county_eapi_decomposition.parquet"
    state.to_parquet(state_path, index=False)
    county.to_parquet(county_path, index=False)
    return state_path, county_path
