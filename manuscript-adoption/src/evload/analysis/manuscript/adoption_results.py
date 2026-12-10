"""Manuscript 1 result tables. Reads fitted outputs; does not change the model."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from evload.adoption.logistic import logistic_f
from evload.analysis.annual import ANNUAL_YEARS
from evload.paths import Paths, load_methodology

REPORT_YEARS = (2030, 2035, 2040, 2045, 2050)
MILESTONES = (0.10, 0.25, 0.50)
REFERENCE_S = 0.60
DISPERSION_GAP = 0.02


def milestone_year(k: np.ndarray, gamma: np.ndarray, threshold: float, y_half: float, horizon: float = 2050.0) -> np.ndarray:
    """Year when logistic penetration reaches ``threshold``.

    NaN means the tract has not reached the threshold by ``horizon``
    (the ceiling is at or below the threshold, gamma is not positive, or the
    solved year is after the horizon).
    """
    k = np.asarray(k, dtype=float)
    gamma = np.asarray(gamma, dtype=float)
    half = np.asarray(y_half, dtype=float)
    year = np.full(k.shape, np.nan)
    ok = (k > threshold) & (gamma > 0) & np.isfinite(k) & np.isfinite(gamma)
    if half.ndim == 0:
        if not np.isfinite(half):
            return year
        if not np.any(ok):
            return year
        solved = float(half) - np.log(k[ok] / threshold - 1.0) / gamma[ok]
    else:
        if half.shape != k.shape:
            raise ValueError("y_half must be a scalar or one value per tract")
        ok = ok & np.isfinite(half)
        if not np.any(ok):
            return year
        solved = half[ok] - np.log(k[ok] / threshold - 1.0) / gamma[ok]
    reached = solved <= horizon + 1e-9
    year[ok] = np.where(reached, solved, np.nan)
    return year


def calibration_tables(
    hist: pd.DataFrame,
    params: pd.DataFrame,
    methodology: dict,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Parent-level and tract-level fit errors for every scenario.

    Fitted EV uses historical ``V_i``, not the 2024–2050 forecast stock path.
    """
    cols = ["tract_id", "scenario", "scenario_label", "K_i_S", "gamma_i_S"]
    if "y_half" in params.columns:
        cols.append("y_half")
    gamma = params[cols].copy()
    hist = hist.copy()
    gamma["tract_id"] = gamma["tract_id"].astype(str)
    hist["tract_id"] = hist["tract_id"].astype(str)
    h = hist.merge(gamma, on="tract_id", how="inner")
    if "y_half" in h.columns:
        y_half = h["y_half"].to_numpy(dtype=float)
    else:
        y_half = float(methodology["logistic"]["y_half"])
    f = np.asarray(
        logistic_f(h["year"].to_numpy(dtype=float), h["K_i_S"].to_numpy(dtype=float), h["gamma_i_S"].to_numpy(dtype=float), y_half),
        dtype=float,
    )
    h = h.copy()
    h["EV_fitted"] = h["V_i"].to_numpy(dtype=float) * f
    parent = h.groupby(["scenario", "year", "parent_type", "parent_id"], as_index=False).agg(
        scenario_label=("scenario_label", "first"),
        EV_observed=("EV_parent", "first"),
        EV_fitted=("EV_fitted", "sum"),
        n_tracts=("tract_id", "size"),
    )
    parent["error"] = parent["EV_fitted"] - parent["EV_observed"]
    parent["abs_error"] = parent["error"].abs()

    rows = []
    coverage = {
        "n_tracts": int(hist["tract_id"].nunique()),
        "n_counties": int(hist["county_id"].nunique()) if "county_id" in hist.columns else np.nan,
        "n_states": int(hist["state_id"].nunique()) if "state_id" in hist.columns else np.nan,
        "observation_years": ",".join(str(int(y)) for y in sorted(hist["year"].unique())),
        "n_tract_years_capacity": int(hist["capacity_applied"].fillna(False).sum()) if "capacity_applied" in hist.columns else 0,
        "capacity_ev_mass": float((hist["EV_i_y_raw"] - hist["EV_i_y"]).clip(lower=0).sum())
        if {"EV_i_y_raw", "EV_i_y"}.issubset(hist.columns)
        else 0.0,
    }
    shares = hist["parent_type"].value_counts(normalize=True)
    for ptype, share in shares.items():
        coverage[f"share_tract_years_{ptype}"] = float(share)

    def _summarize(frame: pd.DataFrame, series: str, group: str) -> dict:
        denom = float(frame["EV_observed"].mean()) if len(frame) else np.nan
        mae = float(frame["abs_error"].mean()) if len(frame) else np.nan
        return {
            "series": series,
            "group": group,
            "n": int(len(frame)),
            "mae": mae,
            "normalized_error": mae / denom if denom and np.isfinite(denom) and denom != 0 else np.nan,
            "normalized_error_denominator": denom,
            "normalized_error_denominator_definition": "mean observed EV count in this group",
            "bias": float(frame["error"].mean()) if len(frame) else np.nan,
            **coverage,
        }

    for scenario, g in parent.groupby("scenario"):
        label = g["scenario_label"].iloc[0]
        row = _summarize(g, "measured_parent", "all")
        row["scenario"] = float(scenario)
        row["scenario_label"] = label
        rows.append(row)
        for ptype, sub in g.groupby("parent_type"):
            row = _summarize(sub, "measured_parent", str(ptype))
            row["scenario"] = float(scenario)
            row["scenario_label"] = label
            rows.append(row)

    tract = h.copy()
    tract["EV_observed"] = tract["EV_i_y"]
    tract["error"] = tract["EV_fitted"] - tract["EV_observed"]
    tract["abs_error"] = tract["error"].abs()
    for scenario, g in tract.groupby("scenario"):
        row = _summarize(g, "downscaled_tract", "all")
        row["scenario"] = float(scenario)
        row["scenario_label"] = g["scenario_label"].iloc[0]
        rows.append(row)

    summary = pd.DataFrame(rows)
    return summary, parent, h


def national_trajectory_table(annual: pd.DataFrame) -> pd.DataFrame:
    rows = []
    ordered_ok = True
    for scenario, g in annual.groupby("scenario"):
        by_year = (
            g.groupby("year", as_index=False)
            .agg(EV_count=("EV_count", "sum"), vehicle_stock=("vehicle_stock", "sum"), scenario_label=("scenario_label", "first"))
            .sort_values("year")
        )
        by_year["realized_penetration"] = by_year["EV_count"] / by_year["vehicle_stock"]
        by_year["saturation_target"] = float(scenario)
        ev = by_year["EV_count"].to_numpy(dtype=float)
        additions = np.diff(ev, prepend=np.nan)
        # First reported year has no prior annual stock inside this file.
        additions[0] = np.nan
        by_year["annual_net_additions"] = additions
        valid = by_year.dropna(subset=["annual_net_additions"])
        if len(valid):
            i = valid["annual_net_additions"].idxmax()
            peak_year = int(valid.loc[i, "year"])
            peak_add = float(valid.loc[i, "annual_net_additions"])
        else:
            peak_year, peak_add = None, np.nan
        by_year["max_addition_year"] = peak_year
        by_year["max_addition_ev"] = peak_add
        by_year["scenario"] = float(scenario)
        rows.append(by_year)
    out = pd.concat(rows, ignore_index=True)
    for year, gy in out.groupby("year"):
        gy = gy.sort_values("scenario")
        ev = gy["EV_count"].to_numpy(dtype=float)
        pen = gy["realized_penetration"].to_numpy(dtype=float)
        if np.any(np.diff(ev) < -1.0) or np.any(np.diff(pen) < -1e-6):
            ordered_ok = False
            out.loc[gy.index, "realized_ordered"] = False
        else:
            out.loc[gy.index, "realized_ordered"] = True
    out["realized_ordered_all_years"] = bool(ordered_ok and out["realized_ordered"].all())
    return out


def dispersion_table(annual: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (scenario, year), g in annual.groupby(["scenario", "year"]):
        pen = g["penetration"].to_numpy(dtype=float)
        w = g["vehicle_stock"].to_numpy(dtype=float)
        ev = g["EV_count"].to_numpy(dtype=float)
        finite = np.isfinite(pen) & np.isfinite(w)
        pen, w, ev = pen[finite], w[finite], ev[finite]
        if pen.size == 0:
            continue
        order = np.argsort(pen)
        n_top = max(1, int(np.ceil(0.10 * pen.size)))
        top = order[-n_top:]
        w_sum = float(w.sum())
        ev_sum = float(ev.sum())
        wmean = float(np.average(pen, weights=w)) if w_sum > 0 else np.nan
        rows.append(
            {
                "scenario": float(scenario),
                "year": int(year),
                "n_tracts": int(pen.size),
                "penetration_sd_unweighted": float(np.std(pen, ddof=0)),
                "penetration_iqr_unweighted": float(np.subtract(*np.percentile(pen, [75, 25]))),
                "penetration_sd_stock_weighted": float(np.sqrt(np.average((pen - wmean) ** 2, weights=w))) if w_sum > 0 else np.nan,
                "penetration_iqr_note": "IQR is unweighted; stock-weighted spread is the weighted standard deviation",
                "top10_n_tracts": int(n_top),
                "top10_ev_share": float(ev[top].sum() / ev_sum) if ev_sum > 0 else np.nan,
                "top10_vehicle_stock_share": float(w[top].sum() / w_sum) if w_sum > 0 else np.nan,
                "denominator": "vehicle_stock in this year; top 10% ranked by penetration",
            }
        )
    return pd.DataFrame(rows)


def dispersion_flag(disp: pd.DataFrame) -> dict:
    row = disp[(np.isclose(disp["scenario"], REFERENCE_S)) & (disp["year"] == 2050)]
    if row.empty:
        return {"keep_dispersion_figure": False, "reason": "no 2050 S60 row"}
    ev_share = float(row["top10_ev_share"].iloc[0])
    stock_share = float(row["top10_vehicle_stock_share"].iloc[0])
    gap = abs(ev_share - stock_share)
    return {
        "keep_dispersion_figure": bool(gap > DISPERSION_GAP),
        "scenario": REFERENCE_S,
        "year": 2050,
        "top10_ev_share": ev_share,
        "top10_vehicle_stock_share": stock_share,
        "absolute_share_gap": gap,
        "threshold": DISPERSION_GAP,
        "rule": "Keep the figure when the 2050 S60 EV share and stock share differ by more than 2 percentage points.",
    }


def milestone_tables(params: pd.DataFrame, annual: pd.DataFrame, methodology: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    stock_2050 = annual[annual["year"] == 2050][["tract_id", "scenario", "vehicle_stock", "scenario_label"]]
    base = params.merge(stock_2050, on=["tract_id", "scenario"], how="left", suffixes=("", "_ann"))
    keep = np.isfinite(base["gamma_i_S"].to_numpy(dtype=float))
    if "y_half" in base.columns:
        keep = keep & np.isfinite(base["y_half"].to_numpy(dtype=float))
    base = base.iloc[np.flatnonzero(keep)].copy()
    if "y_half" in base.columns:
        y_half = base["y_half"].to_numpy(dtype=float)
    else:
        y_half = float(methodology["logistic"]["y_half"])
    tract_rows = []
    summary_rows = []
    for threshold in MILESTONES:
        year = milestone_year(base["K_i_S"].to_numpy(dtype=float), base["gamma_i_S"].to_numpy(dtype=float), threshold, y_half)
        part = base[["tract_id", "scenario", "scenario_label", "state_id", "K_i_S", "gamma_i_S", "vehicle_stock"]].copy()
        part["threshold"] = threshold
        part["crossing_year"] = year
        part["reached_by_2050"] = np.isfinite(year)
        tract_rows.append(part)
        for scenario, g in part.groupby("scenario"):
            w = g["vehicle_stock"].to_numpy(dtype=float)
            reached = g["reached_by_2050"].to_numpy(dtype=bool)
            w_sum = float(np.nansum(w))
            for report_year in REPORT_YEARS:
                by_year = reached & (g["crossing_year"].to_numpy(dtype=float) <= report_year)
                summary_rows.append(
                    {
                        "scenario": float(scenario),
                        "scenario_label": g["scenario_label"].iloc[0],
                        "threshold": threshold,
                        "year": int(report_year),
                        "share_of_tracts": float(by_year.mean()) if len(g) else np.nan,
                        "share_of_vehicle_stock": float(w[by_year].sum() / w_sum) if w_sum > 0 else np.nan,
                        "share_never_by_2050_tracts": float((~reached).mean()) if len(g) else np.nan,
                        "share_never_by_2050_vehicle_stock": float(w[~reached].sum() / w_sum) if w_sum > 0 else np.nan,
                        "vehicle_stock_definition": "2050 forecast vehicle stock",
                    }
                )
    return pd.DataFrame(summary_rows), pd.concat(tract_rows, ignore_index=True)


def income_quintile_table(annual: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    feat = features[["tract_id", "income_index"]].drop_duplicates("tract_id")
    # Quintile edges once, on the tract universe.
    ranks = pd.qcut(feat["income_index"], 5, labels=[1, 2, 3, 4, 5], duplicates="drop")
    feat = feat.copy()
    feat["income_quintile"] = ranks.astype(int)
    use = annual[annual["year"].isin((2030, 2040, 2050))].merge(feat, on="tract_id", how="left")
    rows = []
    for keys, g in use.groupby(["scenario", "year", "income_quintile"]):
        scenario, year, q = keys
        pen = g["penetration"].to_numpy(dtype=float)
        rows.append(
            {
                "scenario": float(scenario),
                "year": int(year),
                "income_quintile": int(q),
                "n_tracts": int(len(g)),
                "penetration_p10": float(np.nanpercentile(pen, 10)),
                "penetration_p25": float(np.nanpercentile(pen, 25)),
                "penetration_p50": float(np.nanpercentile(pen, 50)),
                "penetration_p75": float(np.nanpercentile(pen, 75)),
                "penetration_p90": float(np.nanpercentile(pen, 90)),
                "note": "Describes the fitted surface. Not a causal income effect.",
            }
        )
    return pd.DataFrame(rows)


def assert_result_checks(annual: pd.DataFrame, hist: pd.DataFrame, qa: pd.DataFrame, methodology: dict) -> list[str]:
    problems = []
    if (annual["EV_count"] > annual["vehicle_stock"] + 1e-6).any():
        problems.append("EV_count exceeds vehicle_stock")
    pen = annual["penetration"]
    if ((pen < -1e-8) | (pen > 1 + 1e-8)).any():
        problems.append("penetration outside [0, 1]")
    years = set(int(y) for y in annual["year"].unique())
    if set(ANNUAL_YEARS) - years:
        problems.append("annual file is missing years in 2025–2050")
    n_s = annual.groupby("year")["scenario"].nunique()
    if (n_s < annual["scenario"].nunique()).any():
        problems.append("a year is missing a scenario")
    if not qa.empty and "status" in qa.columns:
        bad = qa[qa["status"].astype(str).eq("failed_conservation")]
        if len(bad):
            problems.append(f"{len(bad)} parent rows failed_conservation")
    tol = float(methodology["conservation_rel_tol"])
    if {"EV_i_y", "EV_parent", "capacity_applied"}.issubset(hist.columns):
        grouped = hist.groupby(["year", "parent_type", "parent_id"], as_index=False).agg(
            ev=("EV_i_y", "sum"),
            parent=("EV_parent", "first"),
            capacity=("capacity_applied", "max"),
        )
        ok = ~grouped["capacity"].fillna(False).astype(bool)
        parent = grouped.loc[ok, "parent"].to_numpy(dtype=float)
        ev = grouped.loc[ok, "ev"].to_numpy(dtype=float)
        denom = np.where(np.abs(parent) > 0, np.abs(parent), np.nan)
        rel = np.abs(ev - parent) / denom
        n_bad = int(np.nansum(rel > tol))
        if n_bad:
            problems.append(f"{n_bad} non-capacity parents fail EV conservation")
    return problems


def write_result_tables(paths: Paths, tables: Path) -> dict[str, Path]:
    methodology = load_methodology(paths)
    annual = pd.read_parquet(paths.out_adoption / "tract_adoption_annual.parquet")
    hist = pd.read_parquet(paths.out_adoption / "historical_tract_adoption.parquet")
    features = pd.read_parquet(paths.out_adoption / "tract_features.parquet")
    forecast_path = paths.out_adoption / "tract_adoption_forecast.parquet"
    columns = [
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
    if "y_half" in pq.read_schema(forecast_path).names:
        columns.append("y_half")
    forecast = pd.read_parquet(forecast_path, columns=columns)
    from evload.analysis.annual import fitted_parameters

    params = fitted_parameters(forecast)
    qa_path = paths.out_qa / "historical_parent_conservation.parquet"
    qa = pd.read_parquet(qa_path) if qa_path.exists() else pd.DataFrame()
    problems = assert_result_checks(annual, hist, qa, methodology)
    summary, parent_errors, _tract = calibration_tables(hist, params, methodology)
    national = national_trajectory_table(annual)
    if not bool(national["realized_ordered_all_years"].iloc[0]):
        problems.append("realized national EV counts or penetrations are not ordered by S")
    disp = dispersion_table(annual[annual["year"].isin(REPORT_YEARS)])
    flag = dispersion_flag(disp)
    milestones, milestone_tracts = milestone_tables(params, annual, methodology)
    quintiles = income_quintile_table(annual, features)
    tables.mkdir(parents=True, exist_ok=True)
    written = {
        "calibration_summary": tables / "calibration_summary.parquet",
        "calibration_parent_errors": tables / "calibration_parent_errors.parquet",
        "national_trajectories": tables / "national_trajectories.parquet",
        "penetration_dispersion": tables / "penetration_dispersion.parquet",
        "milestone_crossing": tables / "milestone_crossing.parquet",
        "milestone_tracts_s60": tables / "milestone_tracts_S60.parquet",
        "income_quintiles": tables / "income_quintile_penetration.parquet",
    }
    summary.to_parquet(written["calibration_summary"], index=False)
    summary.to_csv(tables / "calibration_summary.csv", index=False)
    parent_errors.to_parquet(written["calibration_parent_errors"], index=False)
    national.to_parquet(written["national_trajectories"], index=False)
    national[national["year"].isin(REPORT_YEARS)].to_csv(tables / "national_trajectories_report_years.csv", index=False)
    disp.to_parquet(written["penetration_dispersion"], index=False)
    milestones.to_parquet(written["milestone_crossing"], index=False)
    milestones.to_csv(tables / "milestone_crossing.csv", index=False)
    s60 = milestone_tracts[np.isclose(milestone_tracts["scenario"], REFERENCE_S) & np.isclose(milestone_tracts["threshold"], 0.25)]
    s60.to_parquet(written["milestone_tracts_s60"], index=False)
    quintiles.to_parquet(written["income_quintiles"], index=False)
    (tables / "dispersion_figure_flag.json").write_text(json.dumps(flag, indent=2))
    (tables / "result_checks.json").write_text(json.dumps({"problems": problems}, indent=2))
    return written, problems
