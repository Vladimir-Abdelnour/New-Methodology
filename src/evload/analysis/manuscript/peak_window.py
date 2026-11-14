"""Peak-period (12:00–8:00 p.m.) load and deferral from county profiles.

Annual EV peak can rise at X = 1.00 because max-delay creates a morning
coincidence peak. Deferral in the revised methods is the reduction of EV
load *during independently defined summer peak-demand hours*, so X = 1.00
is the relevant delayed-charging case.

One substation is one Voronoi polygon: county contributions are summed
before the 15-minute max, including polygons that straddle a state line.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evload.analysis.manuscript.distributions import (
    CDF_POINTS,
    HIGH_ADOPTION,
    empirical_cdf,
    log_mw_grid,
)
from evload.charging.substation_profiles import _county_profile_map
from evload.figures.style import FORECAST_YEARS, SMART_X
from evload.metrics.peak_window import peak_window_hours, peak_window_slice
from evload.paths import Paths, load_methodology
from evload.progress import log

X_UNMANAGED = 0.0
X_DELAYED = 1.00


def _allocation_s(paths: Paths, scenario: float = HIGH_ADOPTION) -> pd.DataFrame:
    alloc = pd.read_parquet(paths.out_geospatial / "substation_ev_allocation.parquet")
    alloc = alloc[np.isclose(alloc["scenario"].astype(float), float(scenario))].copy()
    alloc["county_fips"] = alloc["county_id"].astype(str).str.zfill(5)
    return alloc


def _load_county_maps(paths: Paths) -> dict[tuple[str, str, str], np.ndarray]:
    merged: dict[tuple[str, str, str], np.ndarray] = {}
    for path in sorted(paths.out_county_profiles.glob("*.parquet")):
        merged.update(_county_profile_map(pd.read_parquet(path)))
    return merged


def polygon_peak_window_table(
    paths: Paths,
    *,
    scenario: float = HIGH_ADOPTION,
    years: tuple[int, ...] | None = None,
) -> pd.DataFrame:
    """Peak-window and all-day peaks (MW) per Voronoi polygon, year, and X."""
    cfg = load_methodology(paths)
    energy = cfg["energy"]
    n_wd = int(energy["n_weekday"])
    n_we = int(energy["n_weekend"])
    dt = float(energy["delta_t_h"])
    start_h, end_h = peak_window_hours(paths)
    window = peak_window_slice(start_h, end_h)
    years = years or FORECAST_YEARS
    xs = [float(x) for x in SMART_X]

    alloc = _allocation_s(paths, scenario)
    alloc = alloc[alloc["year"].isin(years)]
    cp = _load_county_maps(paths)
    log(f"Peak window: {start_h:g}:00–{end_h:g}:00  rows={len(alloc):,}")

    frames: list[pd.DataFrame] = []
    for year in years:
        sub = alloc[alloc["year"] == int(year)]
        if sub.empty:
            continue
        log(f"  peak-window year={year}  allocation rows={len(sub):,}")
        vids = sub["Voronoi_ID"].to_numpy()
        unique_vids, inv = np.unique(vids, return_inverse=True)
        n = int(unique_vids.size)
        u_wd = np.zeros((n, 96), dtype=float)
        u_we = np.zeros((n, 96), dtype=float)
        m_wd = np.zeros((n, 96), dtype=float)
        m_we = np.zeros((n, 96), dtype=float)
        used = np.zeros(n, dtype=float)
        counties = sub["county_fips"].astype(str).str.zfill(5).to_numpy()
        weights = sub["EV_sub_c"].to_numpy(dtype=float)
        for cf, w, idx in zip(counties, weights, inv, strict=True):
            if w <= 0:
                continue
            uu = cp.get((cf, "unmanaged", "weekday"))
            um = cp.get((cf, "unmanaged", "weekend"))
            mu = cp.get((cf, "managed", "weekday"))
            mm = cp.get((cf, "managed", "weekend"))
            if uu is None or um is None or mu is None or mm is None:
                continue
            used[idx] += w
            u_wd[idx] += w * uu
            u_we[idx] += w * um
            m_wd[idx] += w * mu
            m_we[idx] += w * mm
        ok = used > 0
        if not np.any(ok):
            continue
        unique_vids = unique_vids[ok]
        used = used[ok]
        u_wd = u_wd[ok] / used[:, None]
        u_we = u_we[ok] / used[:, None]
        m_wd = m_wd[ok] / used[:, None]
        m_we = m_we[ok] / used[:, None]
        year_rows = []
        for x in xs:
            load_wd = used[:, None] * ((1.0 - x) * u_wd + x * m_wd)
            load_we = used[:, None] * ((1.0 - x) * u_we + x * m_we)
            peak_all = np.fmax(np.nanmax(load_wd, axis=1), np.nanmax(load_we, axis=1))
            peak_win = np.fmax(np.nanmax(load_wd[:, window], axis=1), np.nanmax(load_we[:, window], axis=1))
            energy_win = n_wd * np.nansum(load_wd[:, window], axis=1) * dt + n_we * np.nansum(load_we[:, window], axis=1) * dt
            energy_all = n_wd * np.nansum(load_wd, axis=1) * dt + n_we * np.nansum(load_we, axis=1) * dt
            year_rows.append(
                pd.DataFrame(
                    {
                        "Voronoi_ID": unique_vids,
                        "year": int(year),
                        "scenario": float(scenario),
                        "smart_pct": float(x),
                        "EV_count": used,
                        "peak_mw": peak_all / 1e3,
                        "peak_window_mw": peak_win / 1e3,
                        "peak_window_kwh": energy_win,
                        "annual_kwh": energy_all,
                        "peak_window_energy_share": np.divide(
                            energy_win,
                            energy_all,
                            out=np.full(used.size, np.nan),
                            where=energy_all > 0,
                        ),
                    }
                )
            )
        frames.append(pd.concat(year_rows, ignore_index=True))
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def deferral_peak_window(peaks: pd.DataFrame, *, delayed_x: float = X_DELAYED) -> pd.DataFrame:
    """Eq. 29 as peak-period reduction: unmanaged minus delayed charging."""
    keys = ["Voronoi_ID", "year"]
    unmanaged = peaks[np.isclose(peaks["smart_pct"].astype(float), X_UNMANAGED)][
        keys + ["peak_window_mw", "peak_mw"]
    ].rename(columns={"peak_window_mw": "unmanaged_window_mw", "peak_mw": "unmanaged_peak_mw"})
    delayed = peaks[np.isclose(peaks["smart_pct"].astype(float), float(delayed_x))][
        keys + ["peak_window_mw", "peak_mw"]
    ].rename(columns={"peak_window_mw": "delayed_window_mw", "peak_mw": "delayed_peak_mw"})
    d = unmanaged.merge(delayed, on=keys, how="inner")
    d["reduction_window_mw"] = d["unmanaged_window_mw"] - d["delayed_window_mw"]
    d["pct_change_window"] = np.where(
        d["unmanaged_window_mw"] > 0,
        100.0 * (d["delayed_window_mw"] - d["unmanaged_window_mw"]) / d["unmanaged_window_mw"],
        np.nan,
    )
    d["pct_change_annual"] = np.where(
        d["unmanaged_peak_mw"] > 0,
        100.0 * (d["delayed_peak_mw"] - d["unmanaged_peak_mw"]) / d["unmanaged_peak_mw"],
        np.nan,
    )
    d["smart_pct"] = float(delayed_x)
    return d


def national_response(peaks: pd.DataFrame, *, year: int = 2050) -> pd.DataFrame:
    """Non-coincident national sums: annual peak vs peak-window peak, by X."""
    part = peaks[peaks["year"] == int(year)]
    g0 = part[np.isclose(part["smart_pct"], X_UNMANAGED)]
    p0 = float(g0["peak_mw"].sum())
    w0 = float(g0["peak_window_mw"].sum())
    rows = []
    for x, gx in part.groupby("smart_pct"):
        p = float(gx["peak_mw"].sum())
        w = float(gx["peak_window_mw"].sum())
        rows.append(
            {
                "year": int(year),
                "smart_pct": float(x),
                "annual_peak_gw": p / 1e3,
                "peak_window_gw": w / 1e3,
                "annual_pct_vs_unmanaged": 100.0 * (p - p0) / p0 if p0 else np.nan,
                "window_pct_vs_unmanaged": 100.0 * (w - w0) / w0 if w0 else np.nan,
                "n_substations": int(gx["Voronoi_ID"].nunique()),
            }
        )
    return pd.DataFrame(rows).sort_values("smart_pct")


def window_cdf_table(peaks: pd.DataFrame, *, year: int = 2050) -> pd.DataFrame:
    part = peaks[peaks["year"] == int(year)]
    grid = log_mw_grid(part["peak_window_mw"].to_numpy(dtype=float), n=CDF_POINTS)
    n_modeled = int(part["Voronoi_ID"].nunique())
    rows = []
    for x in SMART_X:
        gy = part[np.isclose(part["smart_pct"], float(x))]
        cdf = empirical_cdf(gy["peak_window_mw"].to_numpy(dtype=float), grid)
        for mw, share in zip(grid, cdf):
            rows.append(
                {
                    "scenario": float(HIGH_ADOPTION),
                    "smart_pct": float(x),
                    "year": int(year),
                    "peak_window_mw": float(mw),
                    "cdf": float(share),
                    "n_modeled": n_modeled,
                }
            )
    return pd.DataFrame(rows)


def reduction_cdf_table(deferral: pd.DataFrame, *, year: int = 2050) -> pd.DataFrame:
    part = deferral[deferral["year"] == int(year)]
    vals = part["reduction_window_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        return pd.DataFrame()
    lo = float(np.quantile(vals, 0.001))
    hi = float(np.quantile(vals, 0.999))
    if hi <= lo:
        hi = lo + 1e-6
    grid = np.linspace(lo, hi, CDF_POINTS)
    cdf = empirical_cdf(vals, grid)
    return pd.DataFrame(
        {
            "year": int(year),
            "reduction_window_mw": grid,
            "cdf": cdf,
            "n_modeled": int(part["Voronoi_ID"].nunique()),
            "median_reduction_mw": float(np.median(vals)),
        }
    )


def _fmt_pct(v: float) -> str:
    if not np.isfinite(v):
        return "n/a"
    return f"{v:+.1f}%"


def findings_markdown(
    *,
    n_modeled: int,
    start_h: float,
    end_h: float,
    response: pd.DataFrame,
    deferral_2050: pd.DataFrame,
) -> str:
    lines = [
        "# Peak-period deferral findings",
        "",
        "Deferral is the reduction of incremental EV load **during independently defined "
        f"summer peak-demand hours ({start_h:g}:00–{end_h:g}:00 local time)**, not the "
        "change in the unconstrained annual EV peak. Delayed charging ($X = 1.00$) can "
        "raise the annual EV maximum (morning rebound) while still emptying the "
        "afternoon/evening system-peak window.",
        "",
        f"- Unique Voronoi polygons with a peak-window profile: **{n_modeled:,}**",
        "- Adoption scenario: $S = 1.00$",
        "- Delayed-charging case for Eq. 29: $X = 1.00$ versus $X = 0$",
        "",
        "## National non-coincident sums (2050)",
        "",
        "| $X$ | Annual peak vs $X=0$ | Peak-window vs $X=0$ |",
        "| --- | ---: | ---: |",
    ]
    for _, r in response.sort_values("smart_pct").iterrows():
        lines.append(
            f"| {r['smart_pct']:.2f} | {_fmt_pct(r['annual_pct_vs_unmanaged'])} "
            f"| {_fmt_pct(r['window_pct_vs_unmanaged'])} |"
        )
    if len(deferral_2050):
        red = deferral_2050["reduction_window_mw"].to_numpy(dtype=float)
        red = red[np.isfinite(red)]
        pct_w = deferral_2050["pct_change_window"].to_numpy(dtype=float)
        pct_w = pct_w[np.isfinite(pct_w)]
        pct_a = deferral_2050["pct_change_annual"].to_numpy(dtype=float)
        pct_a = pct_a[np.isfinite(pct_a)]
        lines += [
            "",
            "## Polygon-level Eq. 29 (2050, $X=1.00$ vs unmanaged)",
            "",
            f"- Median peak-window MW reduced: **{float(np.median(red)):.3f} MW**",
            f"- p90 peak-window MW reduced: **{float(np.percentile(red, 90)):.3f} MW**",
            f"- Median peak-window percent change: **{float(np.median(pct_w)):.1f}%** (negative = lower load in 12:00–8:00 p.m.)",
            f"- Median annual-peak percent change: **{float(np.median(pct_a)):.1f}%** (positive = morning rebound)",
            f"- Share with lower peak-window load at $X=1.00$: **{100.0 * float((red > 0).mean()):.1f}%**",
            f"- Share with lower annual peak at $X=1.00$: **{100.0 * float((pct_a < 0).mean()):.1f}%**",
        ]
    lines += [
        "",
        "## How to use this in the manuscript",
        "",
        "- Keep Figures 23–25 for the **annual EV peak** distribution (the rebound story).",
        "- Use Figure 29 for Nate's Eq. 29 comment: delayed charging does not cut the "
        "all-day EV maximum, but it does cut load in the defined peak-demand hours.",
        "- Use Figures 30–31 for peak-window CDFs and the Eq. 29 map ($X=0$ minus $X=1.00$).",
        "- Do not report pipeline `substation_deferral.parquet` (annual peak $X=0$ minus $X=1$) "
        "as peak-period deferral.",
        "",
    ]
    return "\n".join(lines)


def write_peak_window_tables(paths: Paths, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    peaks = polygon_peak_window_table(paths)
    n_modeled = int(peaks["Voronoi_ID"].nunique())
    deferral = deferral_peak_window(peaks)
    response = national_response(peaks, year=2050)
    cdf = window_cdf_table(peaks, year=2050)
    red_cdf = reduction_cdf_table(deferral, year=2050)
    start_h, end_h = peak_window_hours(paths)

    written = {
        "peaks": out_dir / "peak_window_by_x_S100.parquet",
        "deferral": out_dir / "peak_window_deferral_x100_S100.parquet",
        "response": out_dir / "peak_window_national_response_S100.parquet",
        "cdf": out_dir / "peak_window_cdf_by_x_2050_S100.parquet",
        "reduction_cdf": out_dir / "peak_window_deferral_cdf_2050_S100.parquet",
    }
    peaks.to_parquet(written["peaks"], index=False)
    deferral.to_parquet(written["deferral"], index=False)
    response.to_parquet(written["response"], index=False)
    cdf.to_parquet(written["cdf"], index=False)
    red_cdf.to_parquet(written["reduction_cdf"], index=False)
    paths.out_metrics.mkdir(parents=True, exist_ok=True)
    peaks.to_parquet(paths.out_metrics / "substation_peak_window.parquet", index=False)

    findings = findings_markdown(
        n_modeled=n_modeled,
        start_h=start_h,
        end_h=end_h,
        response=response,
        deferral_2050=deferral[deferral["year"] == 2050],
    )
    findings_path = paths.root / "analysis" / "findings" / "peak_window_deferral.md"
    findings_path.parent.mkdir(parents=True, exist_ok=True)
    findings_path.write_text(findings)
    written["findings"] = findings_path
    return written
