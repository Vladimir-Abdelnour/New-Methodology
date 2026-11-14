"""Distribution, CDF, and X = 0.50 deferral tables for the Results revision.

One substation is one Voronoi polygon: cross-state slices are summed before
any percentile, CDF, threshold, or delay statistic. Planning deferral in this
module is unmanaged (X = 0) versus X = 0.50, not versus X = 1.00. The pipeline
Eq. 29 file remains Regular versus Smart 100% and is not overwritten here.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from evload.analysis.voronoi import aggregate_voronoi_peaks
from evload.figures import data as D
from evload.figures.style import FORECAST_YEARS, SMART_X
from evload.paths import Paths

HIGH_ADOPTION = 1.00
X_UNMANAGED = 0.0
X_DEFERRAL = 0.50
DELAY_THRESHOLDS_MW = (1.0, 2.5, 5.0, 10.0)
PERCENTILES = (50, 75, 90, 95, 99)
CDF_POINTS = 250
HORIZON_DELAY_YEARS = 30.0


def polygon_peaks(
    m: pd.DataFrame,
    *,
    scenario: float = HIGH_ADOPTION,
) -> pd.DataFrame:
    """One row per Voronoi polygon × year × X, with peak_mw."""
    part = m[np.isclose(m["scenario"].astype(float), float(scenario))].copy()
    part["peak_mw"] = part["peak_kw"] / 1e3
    out = aggregate_voronoi_peaks(
        part,
        value_cols=("peak_mw", "EV_count"),
        group_cols=("Voronoi_ID", "year", "smart_pct"),
    )
    out["scenario"] = float(scenario)
    return out


def empirical_cdf(values: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Share of finite values with v <= x (right-continuous ECDF)."""
    v = np.sort(np.asarray(values, dtype=float))
    v = v[np.isfinite(v)]
    x = np.asarray(x, dtype=float)
    if v.size == 0:
        return np.zeros_like(x, dtype=float)
    return np.searchsorted(v, x, side="right") / float(v.size)


def log_mw_grid(values: np.ndarray, n: int = CDF_POINTS) -> np.ndarray:
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v) & (v > 0)]
    if v.size == 0:
        return np.logspace(-2, 1, n)
    lo = max(float(np.quantile(v, 0.001)), 1e-4)
    hi = max(float(np.quantile(v, 0.999)), lo * 10.0)
    return np.logspace(np.log10(lo), np.log10(hi), n)


def percentile_table(peaks: pd.DataFrame) -> pd.DataFrame:
    rows = []
    n_modeled = int(peaks["Voronoi_ID"].nunique())
    for x in sorted(peaks["smart_pct"].unique()):
        part = peaks[np.isclose(peaks["smart_pct"].astype(float), float(x))]
        for year, gy in part.groupby("year"):
            vals = gy["peak_mw"].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            rec: dict = {
                "scenario": float(HIGH_ADOPTION),
                "smart_pct": float(x),
                "year": int(year),
                "n_modeled": n_modeled,
                "n": int(vals.size),
                "mean_mw": float(np.mean(vals)) if vals.size else np.nan,
            }
            for p in PERCENTILES:
                rec[f"p{p}_mw"] = float(np.percentile(vals, p)) if vals.size else np.nan
            rows.append(rec)
    return pd.DataFrame(rows)


def year_cdf_table(peaks: pd.DataFrame, *, smart_pct: tuple[float, ...] = (X_UNMANAGED,)) -> pd.DataFrame:
    pool = peaks[peaks["smart_pct"].isin(smart_pct)]["peak_mw"].to_numpy(dtype=float)
    grid = log_mw_grid(pool)
    rows = []
    n_modeled = int(peaks["Voronoi_ID"].nunique())
    for x in smart_pct:
        part = peaks[np.isclose(peaks["smart_pct"].astype(float), float(x))]
        for year, gy in part.groupby("year"):
            cdf = empirical_cdf(gy["peak_mw"].to_numpy(dtype=float), grid)
            for mw, share in zip(grid, cdf):
                rows.append(
                    {
                        "scenario": float(HIGH_ADOPTION),
                        "smart_pct": float(x),
                        "year": int(year),
                        "peak_mw": float(mw),
                        "cdf": float(share),
                        "exceedance": float(1.0 - share),
                        "n_modeled": n_modeled,
                    }
                )
    return pd.DataFrame(rows)


def x_cdf_table(peaks: pd.DataFrame, *, year: int = 2050) -> pd.DataFrame:
    part = peaks[peaks["year"] == int(year)]
    grid = log_mw_grid(part["peak_mw"].to_numpy(dtype=float))
    n_modeled = int(part["Voronoi_ID"].nunique())
    rows = []
    for x in SMART_X:
        gy = part[np.isclose(part["smart_pct"].astype(float), float(x))]
        cdf = empirical_cdf(gy["peak_mw"].to_numpy(dtype=float), grid)
        for mw, share in zip(grid, cdf):
            rows.append(
                {
                    "scenario": float(HIGH_ADOPTION),
                    "smart_pct": float(x),
                    "year": int(year),
                    "peak_mw": float(mw),
                    "cdf": float(share),
                    "exceedance": float(1.0 - share),
                    "n_modeled": n_modeled,
                }
            )
    return pd.DataFrame(rows)


def deferral_x50(peaks: pd.DataFrame) -> pd.DataFrame:
    """MW reduced at X = 0.50 relative to unmanaged, per polygon and year."""
    keys = ["Voronoi_ID", "year"]
    unmanaged = peaks[np.isclose(peaks["smart_pct"].astype(float), X_UNMANAGED)][keys + ["peak_mw"]].rename(
        columns={"peak_mw": "unmanaged_mw"}
    )
    managed = peaks[np.isclose(peaks["smart_pct"].astype(float), X_DEFERRAL)][keys + ["peak_mw"]].rename(
        columns={"peak_mw": "x50_mw"}
    )
    d = unmanaged.merge(managed, on=keys, how="inner")
    d["reduction_mw"] = d["unmanaged_mw"] - d["x50_mw"]
    d["pct_change"] = np.where(
        d["unmanaged_mw"] > 0,
        100.0 * (d["x50_mw"] - d["unmanaged_mw"]) / d["unmanaged_mw"],
        np.nan,
    )
    d["scenario"] = float(HIGH_ADOPTION)
    return d


def first_crossing_year(peaks: pd.DataFrame, smart_pct: float, threshold_mw: float) -> pd.DataFrame:
    part = peaks[np.isclose(peaks["smart_pct"].astype(float), float(smart_pct))]
    years = sorted(int(y) for y in part["year"].unique())
    wide = part.pivot_table(index="Voronoi_ID", columns="year", values="peak_mw", aggfunc="sum")
    for y in years:
        if y not in wide.columns:
            wide[y] = np.nan
    wide = wide[years]
    above = wide.to_numpy(dtype=float) > float(threshold_mw)
    has = above.any(axis=1)
    first_idx = above.argmax(axis=1)
    year_arr = np.asarray(years, dtype=float)
    first_year = np.where(has, year_arr[first_idx], np.nan)
    out = pd.DataFrame({"Voronoi_ID": wide.index, "first_year": first_year})
    out["smart_pct"] = float(smart_pct)
    out["threshold_mw"] = float(threshold_mw)
    return out


def delay_table(peaks: pd.DataFrame, thresholds: tuple[float, ...] = DELAY_THRESHOLDS_MW) -> pd.DataFrame:
    """Years of delay at X = 0.50 versus unmanaged, by MW threshold.

    Substations that never exceed the threshold under unmanaged charging are
    omitted. Those that exceed it under unmanaged charging but not under
    X = 0.50 by 2050 are flagged ``avoided`` with delay_years = 30 (beyond the
    modeled horizon).
    """
    rows = []
    n_modeled = int(peaks["Voronoi_ID"].nunique())
    for thr in thresholds:
        u = first_crossing_year(peaks, X_UNMANAGED, thr).rename(columns={"first_year": "year_unmanaged"})
        m = first_crossing_year(peaks, X_DEFERRAL, thr).rename(columns={"first_year": "year_x50"})
        d = u.merge(m[["Voronoi_ID", "year_x50"]], on="Voronoi_ID", how="left")
        d = d[d["year_unmanaged"].notna()].copy()
        avoided = d["year_x50"].isna()
        d["avoided"] = avoided
        d["delay_years"] = np.where(
            avoided,
            HORIZON_DELAY_YEARS,
            d["year_x50"].astype(float) - d["year_unmanaged"].astype(float),
        )
        d["threshold_mw"] = float(thr)
        d["n_unmanaged_crossers"] = int(len(d))
        d["n_modeled"] = n_modeled
        rows.append(d)
    if not rows:
        return pd.DataFrame()
    return pd.concat(rows, ignore_index=True)


def delay_summary(delay: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for thr, g in delay.groupby("threshold_mw"):
        n = len(g)
        avoided = int(g["avoided"].sum())
        common = g.loc[~g["avoided"], "delay_years"]
        rows.append(
            {
                "threshold_mw": float(thr),
                "n_unmanaged_crossers": n,
                "n_modeled": int(g["n_modeled"].iloc[0]) if n else 0,
                "share_unmanaged_crossers": 100.0 * n / float(g["n_modeled"].iloc[0]) if n else np.nan,
                "n_avoided": avoided,
                "share_avoided_of_crossers": 100.0 * avoided / n if n else np.nan,
                "share_delayed_ge_5": 100.0 * float((g["delay_years"] >= 5).sum()) / n if n else np.nan,
                "median_delay_years_common_crossers": float(common.median()) if len(common) else np.nan,
            }
        )
    return pd.DataFrame(rows)


def reduction_cdf_table(deferral: pd.DataFrame, *, year: int = 2050) -> pd.DataFrame:
    part = deferral[deferral["year"] == int(year)]
    vals = part["reduction_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        return pd.DataFrame()
    lo = float(np.quantile(vals, 0.001))
    hi = float(np.quantile(vals, 0.999))
    if hi <= lo:
        hi = lo + 1e-6
    grid = np.linspace(lo, hi, CDF_POINTS)
    cdf = empirical_cdf(vals, grid)
    n_modeled = int(part["Voronoi_ID"].nunique())
    return pd.DataFrame(
        {
            "scenario": float(HIGH_ADOPTION),
            "year": int(year),
            "smart_pct": float(X_DEFERRAL),
            "reduction_mw": grid,
            "cdf": cdf,
            "n_modeled": n_modeled,
            "median_reduction_mw": float(np.median(vals)),
        }
    )


def delay_cdf_table(delay: pd.DataFrame) -> pd.DataFrame:
    rows = []
    grid = np.array([0.0, 5.0, 10.0, 15.0, 20.0, 25.0, HORIZON_DELAY_YEARS])
    for thr, g in delay.groupby("threshold_mw"):
        cdf = empirical_cdf(g["delay_years"].to_numpy(dtype=float), grid)
        n = len(g)
        for years, share in zip(grid, cdf):
            rows.append(
                {
                    "threshold_mw": float(thr),
                    "delay_years": float(years),
                    "cdf": float(share),
                    "n_unmanaged_crossers": n,
                    "n_modeled": int(g["n_modeled"].iloc[0]) if n else 0,
                }
            )
    return pd.DataFrame(rows)


def _fmt_mw(v: float) -> str:
    if not np.isfinite(v):
        return "n/a"
    if abs(v) >= 10:
        return f"{v:.2f}"
    return f"{v:.3f}"


def findings_markdown(
    *,
    n_modeled: int,
    n_tracts: int | None,
    percentiles: pd.DataFrame,
    delay_sum: pd.DataFrame,
    deferral_2050: pd.DataFrame,
    x_cdf: pd.DataFrame,
) -> str:
    lines = [
        "# Results-revision distribution findings",
        "",
        "Locked to the current pipeline run. One substation is one Voronoi polygon. "
        "Planning deferral is $X = 0$ (unmanaged) versus $X = 0.50$, not versus $X = 1.00$.",
        "",
        f"- Unique Voronoi polygons (modeled substations): **{n_modeled:,}**",
    ]
    if n_tracts is not None:
        lines.append(f"- Census tracts in the latest run: **{n_tracts:,}**")
    lines += [
        "- Adoption scenario: $S = 1.00$",
        "- Forecast years: " + ", ".join(str(y) for y in FORECAST_YEARS),
        "",
        "## Peak-MW distribution (unmanaged, $X = 0$)",
        "",
        "| Year | Median (MW) | p90 (MW) | p99 (MW) |",
        "| --- | ---: | ---: | ---: |",
    ]
    u = percentiles[np.isclose(percentiles["smart_pct"], X_UNMANAGED)].sort_values("year")
    for _, r in u.iterrows():
        lines.append(
            f"| {int(r['year'])} | {_fmt_mw(r['p50_mw'])} | {_fmt_mw(r['p90_mw'])} | {_fmt_mw(r['p99_mw'])} |"
        )
    lines += [
        "",
        "## Peak-MW distribution ($X = 0.50$)",
        "",
        "| Year | Median (MW) | p90 (MW) | p99 (MW) |",
        "| --- | ---: | ---: | ---: |",
    ]
    s = percentiles[np.isclose(percentiles["smart_pct"], X_DEFERRAL)].sort_values("year")
    for _, r in s.iterrows():
        lines.append(
            f"| {int(r['year'])} | {_fmt_mw(r['p50_mw'])} | {_fmt_mw(r['p90_mw'])} | {_fmt_mw(r['p99_mw'])} |"
        )

    if len(deferral_2050):
        red = deferral_2050["reduction_mw"].to_numpy(dtype=float)
        red = red[np.isfinite(red)]
        pct = deferral_2050["pct_change"].to_numpy(dtype=float)
        pct = pct[np.isfinite(pct)]
        lines += [
            "",
            "## Deferral at $X = 0.50$ versus unmanaged (2050, $S = 1.00$)",
            "",
            f"- Median MW reduced: **{_fmt_mw(float(np.median(red)))} MW**",
            f"- p90 MW reduced: **{_fmt_mw(float(np.percentile(red, 90)))} MW**",
            f"- Median percent change vs unmanaged: **{float(np.median(pct)):.1f}%** (negative = lower peak)",
            f"- Share with a strictly lower peak at $X = 0.50$: **{100.0 * float((red > 0).mean()):.1f}%**",
        ]

    if len(delay_sum):
        lines += [
            "",
            "## Threshold delay at $X = 0.50$ (among unmanaged crossers through 2050)",
            "",
            "| Threshold | Unmanaged crossers | Delayed ≥ 5 years | Avoided through 2050 | Median delay (common crossers) |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for _, r in delay_sum.sort_values("threshold_mw").iterrows():
            lines.append(
                f"| {r['threshold_mw']:g} MW | {int(r['n_unmanaged_crossers']):,} "
                f"({r['share_unmanaged_crossers']:.1f}%) "
                f"| {r['share_delayed_ge_5']:.1f}% | {r['share_avoided_of_crossers']:.1f}% "
                f"| {r['median_delay_years_common_crossers']:.0f} years |"
            )

    if len(x_cdf):
        lines += [
            "",
            "## 2050 CDF at selected MW (share of substations with peak ≤ value)",
            "",
            "| $X$ | ≤ 1 MW | ≤ 5 MW | ≤ 10 MW | ≤ 25 MW |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for x in SMART_X:
            g = x_cdf[np.isclose(x_cdf["smart_pct"], float(x))]
            cells = []
            for thr in (1.0, 5.0, 10.0, 25.0):
                # nearest grid point at or above threshold
                sub = g[g["peak_mw"] >= thr]
                share = float(sub["cdf"].iloc[0]) if len(sub) else float(g["cdf"].iloc[-1])
                cells.append(f"{100.0 * share:.1f}%")
            lines.append(f"| {float(x):.2f} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "## How to read these against the Word draft",
        "",
        "- Use Figure 23 (violins) for distribution shape and Figure 24 for the unmanaged year-family CDF.",
        "- Replace the discrete 1 / 5 / 10 MW threshold-share chart with Figure 24; exceedance at any MW is one minus the plotted CDF.",
        "- Report deferral from Figures 26 and 28 ($X = 0.50$), not from Eq. 29 versus $X = 1.00$.",
        "- Use Figure 25 and Figure 10C together for all five managed fractions; do not restrict Results to unmanaged versus $X = 0.50$.",
        "- Figure 27 is the single normalized kW/EV profile panel; drop the duplicate California-substation Results figure.",
        "",
    ]
    return "\n".join(lines)


def write_distribution_tables(paths: Paths, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    m = D.metrics(paths, scenario=HIGH_ADOPTION, smart_pct=list(SMART_X), year=list(FORECAST_YEARS))
    peaks = polygon_peaks(m)
    n_modeled = int(peaks["Voronoi_ID"].nunique())
    percentiles = percentile_table(peaks)
    year_cdf = year_cdf_table(peaks)
    x_cdf = x_cdf_table(peaks, year=2050)
    deferral = deferral_x50(peaks)
    delay = delay_table(peaks)
    delay_sum = delay_summary(delay)
    red_cdf = reduction_cdf_table(deferral, year=2050)
    del_cdf = delay_cdf_table(delay)

    written = {
        "percentiles": out_dir / "peak_mw_percentiles_S100.parquet",
        "year_cdf": out_dir / "peak_mw_cdf_by_year_S100.parquet",
        "x_cdf": out_dir / "peak_mw_cdf_by_x_2050_S100.parquet",
        "deferral": out_dir / "deferral_x50_S100.parquet",
        "delay": out_dir / "deferral_x50_delay_S100.parquet",
        "delay_summary": out_dir / "deferral_x50_delay_summary_S100.parquet",
        "reduction_cdf": out_dir / "deferral_x50_reduction_cdf_2050_S100.parquet",
        "delay_cdf": out_dir / "deferral_x50_delay_cdf_S100.parquet",
    }
    percentiles.to_parquet(written["percentiles"], index=False)
    year_cdf.to_parquet(written["year_cdf"], index=False)
    x_cdf.to_parquet(written["x_cdf"], index=False)
    deferral.to_parquet(written["deferral"], index=False)
    delay.to_parquet(written["delay"], index=False)
    delay_sum.to_parquet(written["delay_summary"], index=False)
    red_cdf.to_parquet(written["reduction_cdf"], index=False)
    del_cdf.to_parquet(written["delay_cdf"], index=False)

    manifest_path = paths.out_qa / "reproducibility_manifest.json"
    n_tracts = None
    if manifest_path.exists():
        n_tracts = json.loads(manifest_path.read_text()).get("n_tracts")
    findings = findings_markdown(
        n_modeled=n_modeled,
        n_tracts=n_tracts,
        percentiles=percentiles,
        delay_sum=delay_sum,
        deferral_2050=deferral[deferral["year"] == 2050],
        x_cdf=x_cdf,
    )
    findings_path = paths.root / "analysis" / "findings" / "results_distributions.md"
    findings_path.parent.mkdir(parents=True, exist_ok=True)
    findings_path.write_text(findings)
    written["findings"] = findings_path
    return written
