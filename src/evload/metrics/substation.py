"""Part 12 — substation metrics, deferral, and aggregates."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.paths import Paths, load_methodology

SUB_KEYS = ["Voronoi_ID", "SERVICE", "STATE", "scenario", "scenario_label", "year", "smart_pct"]


def _energy_and_peak(frame: pd.DataFrame, keys: list[str], n_weekday: int, n_weekend: int, dt: float) -> pd.DataFrame:
    peak = frame.groupby(keys, as_index=False).agg(
        peak_kw=("load_kw", "max"),
        EV_count=("EV_count", "first"),
    )
    n_d = np.where(frame["day_type"].eq("weekday"), n_weekday, n_weekend)
    energy = (
        frame.assign(_e=frame["load_kw"] * n_d * dt)
        .groupby(keys, as_index=False)["_e"]
        .sum()
        .rename(columns={"_e": "annual_kwh"})
    )
    wd = (
        frame.loc[frame["day_type"] == "weekday"]
        .groupby(keys, as_index=False)["load_kw"]
        .max()
        .rename(columns={"load_kw": "weekday_peak_kw"})
    )
    we = (
        frame.loc[frame["day_type"] == "weekend"]
        .groupby(keys, as_index=False)["load_kw"]
        .max()
        .rename(columns={"load_kw": "weekend_peak_kw"})
    )
    out = peak.merge(energy, on=keys).merge(wd, on=keys, how="left").merge(we, on=keys, how="left")
    out["peak_kw_per_ev"] = np.divide(
        out["peak_kw"], out["EV_count"], out=np.full(len(out), np.nan), where=out["EV_count"] > 0
    )
    out["annual_kwh_per_ev"] = np.divide(
        out["annual_kwh"], out["EV_count"], out=np.full(len(out), np.nan), where=out["EV_count"] > 0
    )
    return out


PROFILE_METRIC_COLS = SUB_KEYS + ["day_type", "load_kw", "EV_sub"]


def summarize_profiles(profiles: pd.DataFrame, n_weekday: int, n_weekend: int, dt: float) -> pd.DataFrame:
    df = profiles.copy()
    df["EV_count"] = df["EV_sub"]
    return _energy_and_peak(df, SUB_KEYS, n_weekday, n_weekend, dt)


def _summarize_parquet(path: str, n_weekday: int, n_weekend: int, dt: float) -> pd.DataFrame:
    df = pd.read_parquet(path, columns=PROFILE_METRIC_COLS)
    df["EV_count"] = df["EV_sub"]
    return _energy_and_peak(df, SUB_KEYS, n_weekday, n_weekend, dt)


def county_series_metrics(
    allocation: pd.DataFrame,
    county_profiles: pd.DataFrame,
    smart_pcts: list[float],
    n_weekday: int,
    n_weekend: int,
    dt: float,
) -> pd.DataFrame:
    """County incremental load using the county profile, not the sum of substation peaks."""
    ev = (
        allocation.groupby(["county_id", "STATE", "scenario", "scenario_label", "year"], as_index=False)["EV_sub_c"]
        .sum()
        .rename(columns={"EV_sub_c": "EV_count", "county_id": "county_fips"})
    )
    ev["county_fips"] = ev["county_fips"].astype(str).str.zfill(5)
    cp = county_profiles.copy()
    cp["county_fips"] = cp["county_fips"].astype(str).str.zfill(5)
    u = cp[cp["strategy"] == "unmanaged"][
        ["county_fips", "day_type", "time_index", "kw_per_ev"]
    ].rename(columns={"kw_per_ev": "ell_u"})
    m = cp[cp["strategy"] == "managed"][
        ["county_fips", "day_type", "time_index", "kw_per_ev"]
    ].rename(columns={"kw_per_ev": "ell_m"})
    um = u.merge(m, on=["county_fips", "day_type", "time_index"], how="inner")
    frames = []
    for x in smart_pcts:
        tmp = um.copy()
        tmp["kw_per_ev"] = (1.0 - x) * tmp["ell_u"] + x * tmp["ell_m"]
        tmp["smart_pct"] = float(x)
        frames.append(tmp)
    ell = pd.concat(frames, ignore_index=True)
    load = ev.merge(ell, on="county_fips", how="inner")
    load["load_kw"] = load["EV_count"] * load["kw_per_ev"]
    keys = ["county_fips", "STATE", "scenario", "scenario_label", "year", "smart_pct"]
    out = _energy_and_peak(load, keys, n_weekday, n_weekend, dt)
    out["level"] = "county"
    return out


def deferral(metrics: pd.DataFrame) -> pd.DataFrame:
    z = metrics[metrics["smart_pct"] == 0.0][
        ["Voronoi_ID", "SERVICE", "STATE", "scenario", "year", "peak_kw", "annual_kwh", "EV_count"]
    ].rename(columns={"peak_kw": "peak_regular", "annual_kwh": "energy_regular"})
    one = metrics[metrics["smart_pct"] == 1.0][
        ["Voronoi_ID", "SERVICE", "STATE", "scenario", "year", "peak_kw"]
    ].rename(columns={"peak_kw": "peak_smart100"})
    d = z.merge(one, on=["Voronoi_ID", "SERVICE", "STATE", "scenario", "year"], how="inner")
    d["peak_deferral_kw"] = d["peak_regular"] - d["peak_smart100"]
    d["peak_deferral_pct"] = np.divide(
        100.0 * d["peak_deferral_kw"],
        d["peak_regular"],
        out=np.zeros(len(d)),
        where=d["peak_regular"] > 0,
    )
    return d


def aggregate_metrics(metrics: pd.DataFrame, county: pd.DataFrame | None = None) -> pd.DataFrame:
    frames = []
    for level, cols in (
        ("state", ["STATE"]),
        ("utility", ["SERVICE", "STATE"]),
        ("national", []),
    ):
        group = cols + ["scenario", "scenario_label", "year", "smart_pct"]
        g = metrics.groupby(group, as_index=False).agg(
            EV_count=("EV_count", "sum"),
            peak_kw=("peak_kw", "sum"),
            annual_kwh=("annual_kwh", "sum"),
            n_substations=("Voronoi_ID", "nunique"),
        )
        g["level"] = level
        frames.append(g)
    if county is not None and not county.empty:
        frames.append(county)
    return pd.concat(frames, ignore_index=True, sort=False)


def run_metrics(
    profiles: pd.DataFrame,
    paths: Paths | None = None,
    allocation: pd.DataFrame | None = None,
    county_profiles: pd.DataFrame | None = None,
    states: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    paths = paths or Paths()
    cfg = load_methodology(paths)
    energy = cfg["energy"]
    n_wd, n_we, dt = int(energy["n_weekday"]), int(energy["n_weekend"]), float(energy["delta_t_h"])
    if profiles is None or profiles.empty:
        files = sorted(paths.out_substation_profiles.glob("**/*.parquet"))
        if states:
            files = [f for f in files if f.stem in states]
        from evload.progress import log
        from evload.workers import n_metrics_workers

        workers = n_metrics_workers(paths)
        log(f"  metrics {len(files)} parquet files  workers={workers}")
        if workers <= 1 or len(files) <= 1:
            parts = []
            for i, f in enumerate(files, start=1):
                log(f"    {i}/{len(files)} {f.parent.name}/{f.name}")
                parts.append(_summarize_parquet(str(f), n_wd, n_we, dt))
            metrics = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        else:
            from concurrent.futures import ProcessPoolExecutor, as_completed

            parts = []
            done = 0
            with ProcessPoolExecutor(max_workers=workers) as ex:
                futs = {ex.submit(_summarize_parquet, str(f), n_wd, n_we, dt): f for f in files}
                for fut in as_completed(futs):
                    done += 1
                    src = futs[fut]
                    if done == 1 or done % 10 == 0 or done == len(files):
                        log(f"    {done}/{len(files)} {src.parent.name}/{src.name}")
                    parts.append(fut.result())
            metrics = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    else:
        metrics = summarize_profiles(profiles, n_wd, n_we, dt)
    if metrics.empty:
        return metrics, pd.DataFrame(), pd.DataFrame()
    county = pd.DataFrame()
    if allocation is not None and not allocation.empty:
        smart = [float(x) for x in cfg["smart_participation"]]
        if county_profiles is not None and not county_profiles.empty:
            county = county_series_metrics(allocation, county_profiles, smart, n_wd, n_we, dt)
        else:
            parts_c = []
            for st, ev_st in allocation.groupby("STATE", sort=True):
                cp_path = paths.out_county_profiles / f"{st}.parquet"
                if not cp_path.exists():
                    continue
                cp_st = pd.read_parquet(cp_path)
                parts_c.append(county_series_metrics(ev_st, cp_st, smart, n_wd, n_we, dt))
                del cp_st
            county = pd.concat(parts_c, ignore_index=True) if parts_c else pd.DataFrame()
    return metrics, deferral(metrics), aggregate_metrics(metrics, county)
