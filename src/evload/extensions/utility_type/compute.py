"""Aggregate substation metrics by EIA utility ownership class."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.analysis.manuscript.distributions import delay_table
from evload.analysis.voronoi import aggregate_voronoi_peaks
from evload.figures.style import FORECAST_YEARS, SCENARIOS, SMART_X
from evload.paths import Paths

NATIONAL_VORONOI = 37130

THRESHOLDS_MW = (1.0, 2.5, 5.0, 10.0, 25.0, 50.0, 100.0)
DELAY_THRESHOLDS_MW = (1.0, 2.5, 5.0, 10.0)
PRIMARY_OWNERSHIP = ("investor_owned", "cooperative", "municipal")


def voronoi_ownership_map(metrics: pd.DataFrame, crosswalk: pd.DataFrame) -> pd.DataFrame:
    """One row per Voronoi polygon with ownership_class."""
    svc = (
        metrics[["Voronoi_ID", "SERVICE"]]
        .drop_duplicates(["Voronoi_ID", "SERVICE"])
        .assign(eia_id=lambda d: pd.to_numeric(d["SERVICE"], errors="coerce").astype(int))
    )
    if svc.groupby("Voronoi_ID")["eia_id"].nunique().max() > 1:
        raise ValueError("Voronoi polygon maps to multiple SERVICE identifiers.")
    svc = svc.drop_duplicates("Voronoi_ID", keep="first")
    own = crosswalk[["eia_id", "ownership_class", "eia_ownership", "utility_name"]].copy()
    mapped = svc.merge(own, on="eia_id", how="left")
    mapped["ownership_class"] = mapped["ownership_class"].fillna("unmatched")
    return mapped


def load_national_service_map(paths: Paths) -> pd.DataFrame:
    """Voronoi_ID → SERVICE from the locked national figure join (37,130 polygons)."""
    candidates = [
        paths.out_figures_data / "figure_06_smart100_peak_maps.parquet",
        paths.out_figures_data / "figure_08_regular_vs_smart50.parquet",
    ]
    for path in candidates:
        if not path.exists():
            continue
        frame = pd.read_parquet(path, columns=["Voronoi_ID", "SERVICE"]).drop_duplicates("Voronoi_ID")
        if int(frame["Voronoi_ID"].nunique()) >= NATIONAL_VORONOI:
            return frame
    raise FileNotFoundError("No national Voronoi–SERVICE map in data/outputs/figures/data/.")


def load_polygon_peaks(paths: Paths, crosswalk: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Polygon-level peaks with ownership. Uses the national 37,130-substation table if the live file is a subset."""
    live = paths.out_metrics / "substation_metrics.parquet"
    metrics = pd.read_parquet(live)
    n_live = int(metrics["Voronoi_ID"].nunique())
    if n_live >= NATIONAL_VORONOI and "SERVICE" in metrics.columns:
        return polygon_level_table(metrics, voronoi_ownership_map(metrics, crosswalk)), str(live)

    energy_path = paths.analysis_tables / "substation_energy_metrics.parquet"
    if not energy_path.exists():
        raise FileNotFoundError(
            f"Live metrics have {n_live:,} Voronoi IDs (need {NATIONAL_VORONOI:,}) "
            f"and {energy_path} is missing."
        )
    energy = pd.read_parquet(energy_path)
    if "peak_mw" not in energy.columns:
        energy["peak_mw"] = energy["peak_kw"] / 1e3
    if "energy_gwh" not in energy.columns and "annual_kwh" in energy.columns:
        energy["energy_gwh"] = energy["annual_kwh"] / 1e6
    energy = energy.merge(load_national_service_map(paths), on="Voronoi_ID", how="left")
    vmap = voronoi_ownership_map(energy, crosswalk)
    keep = [c for c in ("peak_mw", "energy_gwh", "EV_count") if c in energy.columns]
    agg = aggregate_voronoi_peaks(
        energy,
        value_cols=tuple(keep),
        group_cols=("Voronoi_ID", "year", "scenario", "smart_pct"),
    )
    return (
        agg.merge(vmap[["Voronoi_ID", "eia_id", "ownership_class", "utility_name"]], on="Voronoi_ID", how="left"),
        str(energy_path),
    )


def polygon_level_table(metrics: pd.DataFrame, voronoi_own: pd.DataFrame) -> pd.DataFrame:
    part = metrics.copy()
    if "peak_mw" not in part.columns:
        part["peak_mw"] = part["peak_kw"] / 1e3
    if "energy_gwh" not in part.columns:
        part["energy_gwh"] = part["annual_kwh"] / 1e6 if "annual_kwh" in part.columns else np.nan
    agg = aggregate_voronoi_peaks(
        part,
        value_cols=("peak_mw", "energy_gwh", "EV_count"),
        group_cols=("Voronoi_ID", "year", "scenario", "smart_pct"),
    )
    return agg.merge(
        voronoi_own[["Voronoi_ID", "eia_id", "ownership_class", "utility_name"]],
        on="Voronoi_ID",
        how="left",
    )


def _percentiles(vals: np.ndarray) -> dict[str, float]:
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        return {"median": np.nan, "p90": np.nan, "p99": np.nan, "max": np.nan}
    return {
        "median": float(np.median(vals)),
        "p90": float(np.percentile(vals, 90)),
        "p99": float(np.percentile(vals, 99)),
        "max": float(np.max(vals)),
    }


def build_substation_metrics(polygons: pd.DataFrame, crosswalk: pd.DataFrame) -> pd.DataFrame:
    n_util_network = int(crosswalk.loc[crosswalk["in_modeled_network"], "eia_id"].nunique())
    n_sub_network = int(crosswalk["n_substations"].sum())
    rows: list[dict] = []
    for scenario in SCENARIOS:
        sub = polygons[np.isclose(polygons["scenario"].astype(float), float(scenario))]
        for x in SMART_X:
            sx = sub[np.isclose(sub["smart_pct"].astype(float), float(x))]
            for year in FORECAST_YEARS:
                gy = sx[sx["year"] == int(year)]
                for ownership, g in gy.groupby("ownership_class", dropna=False):
                    own = str(ownership)
                    peaks = g["peak_mw"].to_numpy(dtype=float)
                    energy = g["energy_gwh"].to_numpy(dtype=float)
                    evs = g["EV_count"].to_numpy(dtype=float) if "EV_count" in g.columns else np.array([])
                    n_sub = int(len(g))
                    n_util = int(g["eia_id"].nunique()) if "eia_id" in g.columns else 0
                    pct_sub = 100.0 * n_sub / n_sub_network if n_sub_network else np.nan
                    pct_util = 100.0 * n_util / n_util_network if n_util_network else np.nan
                    pctiles = _percentiles(peaks)
                    ener_pct = _percentiles(energy)
                    ev_pct = _percentiles(evs)
                    kw_per_ev = np.where(evs > 0, peaks * 1000.0 / evs, np.nan)
                    rec = {
                        "ownership_class": own,
                        "scenario": float(scenario),
                        "smart_pct": float(x),
                        "year": int(year),
                        "n_utilities": n_util,
                        "n_substations": n_sub,
                        "pct_utilities_of_modeled": pct_util,
                        "pct_substations_of_modeled": pct_sub,
                        "peak_mw_median": pctiles["median"],
                        "peak_mw_p90": pctiles["p90"],
                        "peak_mw_p99": pctiles["p99"],
                        "peak_mw_max": pctiles["max"],
                        "energy_gwh_total": float(np.sum(energy[np.isfinite(energy)])),
                        "energy_gwh_median": ener_pct["median"],
                        "energy_gwh_p90": ener_pct["p90"],
                        "energy_gwh_p99": ener_pct["p99"],
                        "ev_count_median": ev_pct["median"],
                        "ev_count_p90": ev_pct["p90"],
                        "ev_count_total": float(np.sum(evs[np.isfinite(evs)])) if evs.size else np.nan,
                        "median_peak_kw_per_ev": float(np.nanmedian(kw_per_ev)) if evs.size else np.nan,
                        "n_modeled_network_substations": n_sub_network,
                        "n_modeled_network_utilities": n_util_network,
                    }
                    for thr in THRESHOLDS_MW:
                        n_above = int((peaks > thr).sum())
                        rec[f"pct_substations_above_{thr:g}_mw"] = 100.0 * n_above / n_sub if n_sub else np.nan
                        rec[f"n_substations_above_{thr:g}_mw"] = n_above
                    rows.append(rec)
    return pd.DataFrame(rows)


def managed_charging_vs_x0(polygons: pd.DataFrame) -> pd.DataFrame:
    """Percent change in peak MW vs X=0, by ownership and charging fraction."""
    rows: list[dict] = []
    for scenario in SCENARIOS:
        sub = polygons[np.isclose(polygons["scenario"].astype(float), float(scenario))]
        for year in FORECAST_YEARS:
            base = sub[
                (sub["year"] == int(year)) & np.isclose(sub["smart_pct"].astype(float), 0.0)
            ][["Voronoi_ID", "ownership_class", "peak_mw"]].rename(columns={"peak_mw": "peak_x0"})
            for x in SMART_X:
                if float(x) == 0.0:
                    continue
                cur = sub[
                    (sub["year"] == int(year)) & np.isclose(sub["smart_pct"].astype(float), float(x))
                ][["Voronoi_ID", "peak_mw"]]
                d = base.merge(cur, on="Voronoi_ID", how="inner")
                d["pct_change_vs_x0"] = np.where(
                    d["peak_x0"] > 0,
                    100.0 * (d["peak_mw"] - d["peak_x0"]) / d["peak_x0"],
                    np.nan,
                )
                for ownership, g in d.groupby("ownership_class"):
                    vals = g["pct_change_vs_x0"].to_numpy(dtype=float)
                    vals = vals[np.isfinite(vals)]
                    rows.append(
                        {
                            "ownership_class": str(ownership),
                            "scenario": float(scenario),
                            "year": int(year),
                            "smart_pct": float(x),
                            "n_substations": int(len(g)),
                            "median_pct_change_vs_x0": float(np.median(vals)) if vals.size else np.nan,
                            "mean_pct_change_vs_x0": float(np.mean(vals)) if vals.size else np.nan,
                            "p10_pct_change_vs_x0": float(np.percentile(vals, 10)) if vals.size else np.nan,
                            "p90_pct_change_vs_x0": float(np.percentile(vals, 90)) if vals.size else np.nan,
                        }
                    )
    return pd.DataFrame(rows)


def delay_by_ownership(polygons: pd.DataFrame, voronoi_own: pd.DataFrame) -> pd.DataFrame:
    """Delay ≥5 years metric (X=0.50 vs unmanaged) for S=1.00, by ownership."""
    peaks = polygons[np.isclose(polygons["scenario"].astype(float), 1.0)].copy()
    own_map = peaks[["Voronoi_ID", "ownership_class"]].drop_duplicates("Voronoi_ID")
    delay = delay_table(peaks[["Voronoi_ID", "year", "smart_pct", "peak_mw"]], thresholds=DELAY_THRESHOLDS_MW)
    if delay.empty:
        return delay
    delay = delay.merge(own_map, on="Voronoi_ID", how="left")
    rows: list[dict] = []
    for (ownership, thr), g in delay.groupby(["ownership_class", "threshold_mw"]):
        n = len(g)
        rows.append(
            {
                "ownership_class": str(ownership),
                "threshold_mw": float(thr),
                "n_unmanaged_crossers": n,
                "share_delayed_ge_5_years": 100.0 * float((g["delay_years"] >= 5).sum()) / n if n else np.nan,
                "share_avoided_by_2050": 100.0 * float(g["avoided"].sum()) / n if n else np.nan,
                "median_delay_years": float(g.loc[~g["avoided"], "delay_years"].median())
                if (~g["avoided"]).any()
                else np.nan,
            }
        )
    return pd.DataFrame(rows)


def build_summary(
    metrics_long: pd.DataFrame,
    managed: pd.DataFrame,
    delay: pd.DataFrame,
    crosswalk: pd.DataFrame,
) -> pd.DataFrame:
    """Manuscript-focused rows (S=1.00, selected years)."""
    s1 = metrics_long[np.isclose(metrics_long["scenario"], 1.0)].copy()
    focus_years = (2030, 2050)
    s1 = s1[s1["year"].isin(focus_years)]
    managed_s1 = managed[(managed["scenario"] == 1.0) & managed["year"].isin(focus_years)]
    delay_s1 = delay.copy()

    rows: list[dict] = []
    for _, r in s1.iterrows():
        rows.append({**r.to_dict(), "metric_group": "distribution_and_thresholds"})
    for _, r in managed_s1.iterrows():
        rows.append({**r.to_dict(), "metric_group": "managed_charging_vs_x0"})
    for _, r in delay_s1.iterrows():
        rows.append({**r.to_dict(), "metric_group": "threshold_crossing_delay_x50"})

    primary = crosswalk[crosswalk["ownership_class"].isin(PRIMARY_OWNERSHIP)]
    rows.append(
        {
            "metric_group": "network_coverage",
            "ownership_class": "all_primary_three",
            "n_utilities_appendix": int(len(primary)),
            "n_utilities_modeled": int(primary["in_modeled_network"].sum()),
            "n_substations": int(primary["n_substations"].sum()),
            "pct_substations_of_37130": 100.0 * primary["n_substations"].sum() / 37130.0,
        }
    )
    return pd.DataFrame(rows)
