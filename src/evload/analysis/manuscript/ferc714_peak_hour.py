"""FERC Form 714 summer maximum-demand hour by local time zone.

Uses the same local-time conversion as `analysis/peak_hours/peak_analysis_eia930_pudl.py`:
UTC timestamps converted with each respondent's reported timezone; one June–September
annual maximum per planning-area respondent-year. Continental U.S. clock zones only.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evload.metrics.peak_window import peak_window_hours
from evload.paths import Paths

CONTINENTAL_TZ = {
    "America/Los_Angeles": "Pacific",
    "America/Denver": "Mountain",
    "America/Chicago": "Central",
    "America/New_York": "Eastern",
}
ROW_ORDER = ("Pacific", "Mountain", "Central", "Eastern", "All Regions")
HOURS = tuple(range(24))
FERC_YEAR_MIN = 2006
FERC_YEAR_MAX = 2025


def ferc714_hourly_path(paths: Paths) -> Path:
    cached = paths.analysis_peak_hours / "out_ferc714__hourly_planning_area_demand.parquet"
    if cached.exists():
        return cached
    raise FileNotFoundError(
        f"Cached FERC-714 hourly parquet not found at {cached}."
    )


def _normalize_mixed_local_datetime(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    return series.map(
        lambda ts: pd.Timestamp(ts).tz_localize(None) if pd.notna(ts) else pd.NaT
    )


def summer_peak_hour_records(hourly: pd.DataFrame) -> pd.DataFrame:
    """One local-hour peak per respondent × year × timezone, June–September."""
    df = hourly.copy()
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)
    df["report_date"] = pd.to_datetime(df["report_date"])
    df["year"] = df["report_date"].dt.year
    df = df[(df["year"] >= FERC_YEAR_MIN) & (df["year"] <= FERC_YEAR_MAX)].copy()
    df["demand_mwh"] = df["demand_imputed_pudl_mwh"].fillna(df["demand_reported_mwh"])

    chunks = []
    for tz, g in df.groupby("timezone", dropna=True):
        try:
            gg = g.copy()
            gg["datetime_local"] = gg["datetime_utc"].dt.tz_convert(str(tz))
            chunks.append(gg)
        except Exception as exc:
            print(f"Skipping timezone {tz!r}: {exc}")
    x = pd.concat(chunks, ignore_index=True)
    x["datetime_local"] = _normalize_mixed_local_datetime(x["datetime_local"])
    summer = x[x["datetime_local"].dt.month.isin([6, 7, 8, 9])].copy()
    summer = summer.dropna(subset=["demand_mwh"])
    keys = ["respondent_id_ferc714", "year", "timezone"]
    idx = summer.groupby(keys, observed=True)["demand_mwh"].idxmax()
    peaks = summer.loc[idx, keys + ["datetime_local", "demand_mwh"]].copy()
    peaks["peak_hour_local"] = peaks["datetime_local"].dt.hour.astype(int)
    peaks["region"] = peaks["timezone"].map(CONTINENTAL_TZ)
    return peaks.reset_index(drop=True)


def load_continental_peaks(paths: Paths) -> pd.DataFrame:
    hourly = pd.read_parquet(
        ferc714_hourly_path(paths),
        columns=[
            "respondent_id_ferc714",
            "report_date",
            "datetime_utc",
            "timezone",
            "demand_imputed_pudl_mwh",
            "demand_reported_mwh",
        ],
    )
    peaks = summer_peak_hour_records(hourly)
    return peaks[peaks["region"].notna()].copy()


def _hour_counts(hours: np.ndarray) -> np.ndarray:
    counts = np.zeros(len(HOURS), dtype=float)
    h = hours[np.isfinite(hours)].astype(int)
    for v in h:
        if 0 <= v <= 23:
            counts[v] += 1
    return counts


def _modal_hour(counts: np.ndarray) -> int:
    return int(np.argmax(counts))


def heatmap_tables(
    peaks: pd.DataFrame,
    *,
    start_hour: float,
    end_hour: float,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Long cell table and one-row-per-region summary. Shares are unsmoothed."""
    lo = int(start_hour)
    hi = int(end_hour)
    cell_rows = []
    summary_rows = []
    by_region = {r: peaks.loc[peaks["region"] == r, "peak_hour_local"].to_numpy(dtype=float) for r in ROW_ORDER[:4]}
    by_region["All Regions"] = peaks["peak_hour_local"].to_numpy(dtype=float)
    for region in ROW_ORDER:
        hours = by_region[region]
        counts = _hour_counts(hours)
        n = int(counts.sum())
        share = counts / n if n else np.zeros_like(counts)
        in_window = float(share[lo:hi].sum()) if n else np.nan
        mode = _modal_hour(counts) if n else -1
        summary_rows.append(
            {
                "region": region,
                "n_observations": n,
                "modal_peak_hour": mode,
                "modal_peak_hour_label": f"{mode:02d}:00" if mode >= 0 else "",
                "modal_share": float(share[mode]) if mode >= 0 else np.nan,
                "share_in_peak_window": in_window,
                "pct_in_peak_window": 100.0 * in_window if np.isfinite(in_window) else np.nan,
                "window_start_hour": lo,
                "window_end_hour_exclusive": hi,
            }
        )
        for hour, count, sh in zip(HOURS, counts, share):
            cell_rows.append(
                {
                    "region": region,
                    "peak_hour_local": int(hour),
                    "n_observations": n,
                    "count": int(count),
                    "share": float(sh),
                    "in_peak_window": lo <= hour < hi,
                }
            )
    return pd.DataFrame(cell_rows), pd.DataFrame(summary_rows)


def write_ferc714_peak_hour_tables(paths: Paths, out_dir: Path | None = None) -> dict[str, Path]:
    start_h, end_h = peak_window_hours(paths)
    peaks = load_continental_peaks(paths)
    cells, summary = heatmap_tables(peaks, start_hour=start_h, end_hour=end_h)
    tables = out_dir or (paths.root / "analysis" / "tables")
    tables.mkdir(parents=True, exist_ok=True)
    cell_path = tables / "ferc714_summer_peak_hour_heatmap.csv"
    summary_path = tables / "ferc714_summer_peak_hour_summary.csv"
    cells.to_csv(cell_path, index=False)
    summary.to_csv(summary_path, index=False)
    return {"cells": cell_path, "summary": summary_path}
