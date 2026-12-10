"""Sensitivity of the fitted adoption surface. Does not edit methodology.yaml.

Each case re-solves alpha so the stock-weighted saturation target remains S.
Realized 2050 EV totals are reported. They are not forced back to the base run.
Historical penetration and the base vehicle-stock allocation stay fixed.
"""

from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from evload.adoption.logistic import forecast_trajectories
from evload.adoption.scenarios import calibrate_scenarios
from evload.analysis.manuscript.adoption_results import milestone_year
from evload.paths import Paths, load_methodology
from evload.progress import log

REPORT_YEARS = (2030, 2040, 2050)
THRESHOLD = 0.25


def _split_remainder(held: str, value: float) -> dict[str, float]:
    others = [name for name in ("income", "education", "incentive") if name != held]
    share = (1.0 - float(value)) / 2.0
    weights = {held: float(value), others[0]: share, others[1]: share}
    return weights


def case_grid(methodology: dict) -> list[dict]:
    base_inc = float(methodology["eapi"]["w_inc"])
    base_edu = float(methodology["eapi"]["w_edu"])
    base_state = float(methodology["eapi"]["w_state"])
    y_half = float(methodology["logistic"]["y_half"])
    gmin = float(methodology["logistic"]["gamma_min"])
    gmax = float(methodology["logistic"]["gamma_max"])
    cases = [
        {
            "case_id": "base",
            "family": "base",
            "parameter": "yaml",
            "value": f"w=({base_inc:.2f},{base_edu:.2f},{base_state:.2f}), y_half={y_half}, gamma=({gmin},{gmax})",
            "refit": False,
        }
    ]
    for value in (0.25, 0.50, 0.75):
        weights = _split_remainder("income", value)
        cases.append(
            {
                "case_id": f"income_{value:.2f}",
                "family": "income_weight",
                "parameter": "w_inc",
                "value": f"{value:.2f}",
                "weights": weights,
                "refit": not np.isclose(value, base_inc),
            }
        )
    for value in (0.0, 0.25, 0.50):
        weights = _split_remainder("education", value)
        cases.append(
            {
                "case_id": f"education_{value:.2f}",
                "family": "education_weight",
                "parameter": "w_edu",
                "value": f"{value:.2f}",
                "weights": weights,
                "refit": not np.isclose(value, base_edu),
            }
        )
    for value in (0.0, 0.25, 0.50):
        weights = _split_remainder("incentive", value)
        cases.append(
            {
                "case_id": f"incentive_{value:.2f}",
                "family": "incentive_weight",
                "parameter": "w_state",
                "value": f"{value:.2f}",
                "weights": weights,
                "refit": not np.isclose(value, base_state),
            }
        )
    for value in (2032.5, 2037.5, 2042.5):
        cases.append(
            {
                "case_id": f"y_half_{value:.1f}",
                "family": "y_half",
                "parameter": "y_half",
                "value": f"{value:.1f}",
                "y_half": value,
                "refit": not np.isclose(value, y_half),
            }
        )
    for lo, hi in ((0.12, 0.45), (0.18, 0.60), (0.24, 0.75)):
        cases.append(
            {
                "case_id": f"gamma_{lo:.2f}_{hi:.2f}",
                "family": "gamma_bounds",
                "parameter": "gamma_min_max",
                "value": f"{lo:.2f},{hi:.2f}",
                "gamma_min": lo,
                "gamma_max": hi,
                "refit": not (np.isclose(lo, gmin) and np.isclose(hi, gmax)),
            }
        )
    return cases


def _r_from_weights(features: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    r = (
        weights["income"] * features["income_index"].to_numpy(dtype=float)
        + weights["education"] * features["education_index"].to_numpy(dtype=float)
        + weights["incentive"] * features["incentive_index"].to_numpy(dtype=float)
    )
    return pd.Series(np.clip(r, 0.0, 1.0), index=features.index)


def _refit(features: pd.DataFrame, hist: pd.DataFrame, methodology: dict, r_values: np.ndarray) -> pd.DataFrame:
    tracts = features[["tract_id", "county_id", "state_id", "state_name", "vehicle_stock"]].copy()
    tracts["R_i"] = r_values
    tracts = tracts.rename(columns={"vehicle_stock": "V_2050"})
    scenarios = [float(s) for s in methodology["scenarios"]]
    calibrated, _meta = calibrate_scenarios(tracts, scenarios, v_col="V_2050")
    fleet = features[["tract_id", "V_2024", "vehicle_stock"]].rename(columns={"vehicle_stock": "V_2050"})
    fleet["V_earliest"] = fleet["V_2024"]
    meth = copy.deepcopy(methodology)
    meth["forecast_years"] = list(REPORT_YEARS)
    return forecast_trajectories(calibrated, hist[["tract_id", "year", "penetration"]], fleet, meth)


def _quintile_changed(base: np.ndarray, case: np.ndarray) -> float:
    both = np.isfinite(base) & np.isfinite(case)
    if both.sum() < 5:
        return np.nan
    b = pd.qcut(pd.Series(base[both]).rank(method="first"), 5, labels=False)
    c = pd.qcut(pd.Series(case[both]).rank(method="first"), 5, labels=False)
    return float((b.to_numpy() != c.to_numpy()).mean())


def _summarize_case(case: dict, forecast: pd.DataFrame, base: pd.DataFrame, y_half: float, y_half_base: float) -> pd.DataFrame:
    rows = []
    base_params = base[base["year"] == 2050][["tract_id", "scenario", "K_i_S", "gamma_i_S"]].drop_duplicates(["tract_id", "scenario"])
    case_params = forecast[forecast["year"] == 2050][["tract_id", "scenario", "K_i_S", "gamma_i_S"]].drop_duplicates(["tract_id", "scenario"])
    for scenario, b_sc in base.groupby("scenario"):
        c_sc = forecast[np.isclose(forecast["scenario"], float(scenario))]
        b_par = base_params[np.isclose(base_params["scenario"], float(scenario))]
        c_par = case_params[np.isclose(case_params["scenario"], float(scenario))]
        joined_par = b_par.merge(c_par, on="tract_id", suffixes=("_base", "_case"))
        b_year = milestone_year(joined_par["K_i_S_base"].to_numpy(), joined_par["gamma_i_S_base"].to_numpy(), THRESHOLD, y_half_base)
        c_year = milestone_year(joined_par["K_i_S_case"].to_numpy(), joined_par["gamma_i_S_case"].to_numpy(), THRESHOLD, y_half)
        both_years = np.isfinite(b_year) & np.isfinite(c_year)
        shift = float(np.median(c_year[both_years] - b_year[both_years])) if both_years.any() else np.nan
        b_share = float(np.isfinite(b_year).mean()) if len(b_year) else np.nan
        c_share = float(np.isfinite(c_year).mean()) if len(c_year) else np.nan
        for year in REPORT_YEARS:
            b = b_sc[b_sc["year"] == year]
            c = c_sc[c_sc["year"] == year]
            merged = b[["tract_id", "penetration", "EV_count", "vehicle_stock"]].merge(
                c[["tract_id", "penetration", "EV_count", "vehicle_stock"]],
                on="tract_id",
                suffixes=("_base", "_case"),
            )
            pen_b = merged["penetration_base"].to_numpy(dtype=float)
            pen_c = merged["penetration_case"].to_numpy(dtype=float)
            rho = spearmanr(pen_b, pen_c, nan_policy="omit").statistic if len(merged) > 2 else np.nan
            b_pen = float(merged["EV_count_base"].sum() / merged["vehicle_stock_base"].sum())
            c_pen = float(merged["EV_count_case"].sum() / merged["vehicle_stock_case"].sum())
            rows.append(
                {
                    "case_id": case["case_id"],
                    "family": case["family"],
                    "parameter": case["parameter"],
                    "value": case["value"],
                    "scenario": float(scenario),
                    "year": int(year),
                    "realized_penetration": c_pen,
                    "base_realized_penetration": b_pen,
                    "penetration_change_pp": 100.0 * (c_pen - b_pen),
                    "spearman_vs_base": float(rho) if rho is not None else np.nan,
                    "share_penetration_quintile_changed": _quintile_changed(pen_b, pen_c),
                    "median_25pct_milestone_shift_years": shift,
                    "share_reaching_25_by_2050": c_share,
                    "base_share_reaching_25_by_2050": b_share,
                    "share_reaching_25_change": c_share - b_share,
                    "note": "Alpha is re-solved so the saturation target stays at S. Realized counts can move. This describes model behavior.",
                }
            )
    return pd.DataFrame(rows)


def write_sensitivity(paths: Paths, tables: Path | None = None) -> Path:
    methodology = load_methodology(paths)
    features = pd.read_parquet(paths.out_adoption / "tract_features.parquet")
    hist = pd.read_parquet(
        paths.out_adoption / "historical_tract_adoption.parquet",
        columns=["tract_id", "year", "penetration"],
    )
    annual = pd.read_parquet(
        paths.out_adoption / "tract_adoption_annual.parquet",
        columns=["tract_id", "year", "scenario", "penetration", "EV_count", "vehicle_stock", "K_i_S", "gamma_i_S"],
    )
    for frame in (features, hist, annual):
        frame["tract_id"] = frame["tract_id"].astype(str)
    base = annual[annual["year"].isin(REPORT_YEARS)].copy()
    y_half_base = float(methodology["logistic"]["y_half"])
    dest_dir = tables or (paths.analysis_tables / "sensitivity")
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "sensitivity_summary.parquet"
    done: set[str] = set()
    frames: list[pd.DataFrame] = []
    if dest.exists():
        previous = pd.read_parquet(dest)
        frames.append(previous)
        done = set(previous["case_id"].astype(str))
    r_base = features["R_i"].to_numpy(dtype=float)
    for case in case_grid(methodology):
        if case["case_id"] in done:
            log(f"Sensitivity: skip {case['case_id']}")
            continue
        log(f"Sensitivity: {case['case_id']}")
        if case["refit"]:
            meth = copy.deepcopy(methodology)
            if "y_half" in case:
                meth["logistic"]["y_half"] = float(case["y_half"])
            if "gamma_min" in case:
                meth["logistic"]["gamma_min"] = float(case["gamma_min"])
                meth["logistic"]["gamma_max"] = float(case["gamma_max"])
            r_values = r_base
            if "weights" in case:
                r_values = _r_from_weights(features, case["weights"]).to_numpy(dtype=float)
            forecast = _refit(features, hist, meth, r_values)
            forecast["tract_id"] = forecast["tract_id"].astype(str)
            if "vehicle_stock" not in forecast.columns:
                forecast = forecast.rename(columns={"V_i_y": "vehicle_stock"})
            y_half = float(meth["logistic"]["y_half"])
        else:
            forecast = base
            y_half = y_half_base
        summary = _summarize_case(case, forecast, base, y_half, y_half_base)
        frames.append(summary)
        pd.concat(frames, ignore_index=True).to_parquet(dest, index=False)
    out = pd.concat(frames, ignore_index=True)
    out.to_parquet(dest, index=False)
    out.to_csv(dest.with_suffix(".csv"), index=False)
    return dest
