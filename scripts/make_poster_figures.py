"""Poster figures from the current national EV / substation-loading run.

Outputs 300 dpi PNGs under data/outputs/figures/poster/. Values are read from
pipeline and analysis tables — not copied from the Word draft — except where a
published coverage claim (HIFLD population share) is the intended callout.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.lines import Line2D
from matplotlib.offsetbox import AnchoredOffsetbox, HPacker, TextArea
from matplotlib.patches import FancyBboxPatch, Patch, Rectangle
from matplotlib.ticker import MultipleLocator

from evload.analysis.voronoi import aggregate_voronoi_peaks
from evload.figures.geo import CONUS_CRS, TERRITORY_FIPS, cache_dir, load_states
from evload.figures.style import FORECAST_YEARS, PDF_FONTTYPE
from evload.figures.labels import voronoi_pt_key
from evload.metrics.peak_window import peak_window_hours
from evload.paths import Paths
from evload.progress import log

POSTER_DIRNAME = "poster"
DPI = 300

SLATE = "#264653"
BLUE_GRAY = "#4F6D7A"
TEAL = "#2A9D8F"
ORANGE = "#F4A261"
LIGHT = "#E9ECEF"
INK = "#1F2933"
MUTED = "#6B7C85"
WHITE = "#FFFFFF"

PEAK_COLORS = (
    "#F1F5F9",
    "#D9E6EC",
    "#AFC7D3",
    "#7FA6B8",
    "#4F6D7A",
    "#355C6E",
    "#264653",
)
PEAK_BOUNDS = (0.0, 0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 50.0)
PEAK_LABELS = ("< 0.1", "0.1–0.5", "0.5–1", "1–2.5", "2.5–5", "5–10", "≥ 10")

SCENARIO_COLOR = {
    0.0: SLATE,
    0.50: ORANGE,
    1.0: TEAL,
}
SCENARIO_LABEL = {
    0.0: "Unmanaged",
    0.50: "50% participation",
    1.0: "100% participation",
}

POSTER_YEARS = (2025, 2035, 2050)
HIGH_ADOPTION = 1.00
X_UNMANAGED = 0.0
X_BEST = 0.50
X_FULL = 1.00
DELAY_THRESHOLDS_MW = (1.0, 2.5, 5.0, 10.0)
EQUIVALENCE_REF_YEAR = 2040
# ASU / slide palette (delay charts)
ASU_BASELINE = "#606060"
ASU_MANAGED = "#8C1D40"
ASU_GOLD = "#FFC627"
ASU_BLUE = "#00A3E0"


def delay_chart_bar_color(bar_kind: str) -> str:
    """Managed delay outcomes vs highlight (still below unmanaged benchmark)."""
    if bar_kind == "delay":
        return ASU_MANAGED
    if bar_kind == "censored":
        return ASU_GOLD
    return ASU_BLUE


def apply_poster_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "Helvetica Neue", "Helvetica", "DejaVu Sans"],
            "font.size": 18,
            "axes.titlesize": 24,
            "axes.labelsize": 20,
            "xtick.labelsize": 16,
            "ytick.labelsize": 16,
            "legend.fontsize": 18,
            "figure.facecolor": WHITE,
            "axes.facecolor": WHITE,
            "savefig.facecolor": WHITE,
            "axes.linewidth": 0.9,
            "axes.edgecolor": BLUE_GRAY,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "axes.unicode_minus": False,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def poster_dir(paths: Paths) -> Path:
    out = paths.out_figures / POSTER_DIRNAME
    out.mkdir(parents=True, exist_ok=True)
    (out / "data").mkdir(exist_ok=True)
    return out


def save_png(fig: mpl.figure.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, facecolor=WHITE, bbox_inches="tight", pad_inches=0.28)
    plt.close(fig)
    log(f"  wrote {path}")
    return path


def style_axes(ax: mpl.axes.Axes, *, grid: str | None = "y") -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(LIGHT)
    ax.spines["bottom"].set_color(BLUE_GRAY)
    ax.tick_params(length=0)
    if grid == "y":
        ax.yaxis.grid(True, color=LIGHT, linewidth=0.8, zorder=0)
        ax.set_axisbelow(True)
    elif grid == "x":
        ax.xaxis.grid(True, color=LIGHT, linewidth=0.8, zorder=0)
        ax.set_axisbelow(True)
    else:
        ax.grid(False)


def title_block(fig: mpl.figure.Figure, title: str, subtitle: str, *, y: float = 0.98) -> None:
    fig.text(0.02, y, title, fontsize=22, fontweight="bold", color=INK, va="top", ha="left")
    fig.text(0.02, y - 0.045, subtitle, fontsize=13.5, color=BLUE_GRAY, va="top", ha="left")


def _conus_states(paths: Paths) -> gpd.GeoDataFrame:
    states = load_states(paths)
    keep = ~states["state_id"].isin({*TERRITORY_FIPS, "02", "15"})
    return states.loc[keep].to_crs(CONUS_CRS)


def _cache_footprint_layers(paths: Paths) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    cache = cache_dir(paths)
    terr_path = cache / "poster_utility_territories_conus.parquet"
    pts_path = cache / "poster_substation_points_conus.parquet"
    pre = pd.read_parquet(paths.geography_inputs / "prebuilt_substations.parquet")
    services = set(pre["SERVICE"].astype(str))
    modeled_ids = set(pre["Voronoi_ID"].astype(str).map(voronoi_pt_key))

    if terr_path.exists():
        territories = gpd.read_parquet(terr_path)
    else:
        log("Poster: simplifying modeled utility service territories")
        raw = gpd.read_file(paths.geography_inputs / "Retail_Service_Territories.geojson")
        raw["SERVICE"] = raw["ID"].astype(str)
        territories = raw.loc[raw["SERVICE"].isin(services), ["SERVICE", "NAME", "geometry"]].copy()
        territories = territories.to_crs(CONUS_CRS)
        territories["geometry"] = territories.geometry.simplify(2500, preserve_topology=True)
        territories = territories[~territories.geometry.is_empty & territories.geometry.notna()]
        territories.to_parquet(terr_path, index=False)

    if pts_path.exists():
        points = gpd.read_parquet(pts_path)
    else:
        log("Poster: reading HIFLD substation coordinates")
        src = paths.geography_inputs / "cleaned_substations_parallel.geojson"
        raw = gpd.read_file(src, ignore_geometry=True)
        rec = pd.DataFrame(
            {
                "hifld_id": raw["ID"].astype(str),
                "lon": pd.to_numeric(raw["LONGITUDE"], errors="coerce"),
                "lat": pd.to_numeric(raw["LATITUDE"], errors="coerce"),
                "state": raw["STATE"].astype(str),
            }
        )
        rec = rec[rec["hifld_id"].isin(modeled_ids) & rec["lon"].notna() & rec["lat"].notna()]
        rec = rec[~rec["state"].isin(["AK", "HI", "PR", "AS", "GU", "MP", "VI"])]
        points = gpd.GeoDataFrame(
            rec,
            geometry=gpd.points_from_xy(rec["lon"], rec["lat"]),
            crs="EPSG:4326",
        ).to_crs(CONUS_CRS)
        points.to_parquet(pts_path, index=False)
    return territories, points


def _voronoi_conus(paths: Paths, modeled_ids: pd.Index) -> gpd.GeoDataFrame:
    vor = gpd.read_parquet(cache_dir(paths) / "voronoi_simplified.parquet")
    vor = vor[vor["Voronoi_ID"].isin(modeled_ids) & ~vor["state_id"].isin(["02", "15"])]
    return vor.to_crs(CONUS_CRS)


def coverage_metrics(paths: Paths) -> dict[str, float | int | str]:
    manifest = json.loads((paths.out_qa / "reproducibility_manifest.json").read_text())
    geo = manifest.get("geographic_coverage") or {}
    n_tracts = int(geo.get("n_tracts") or manifest.get("n_tracts") or 0)
    n_subs = int(geo.get("n_substations") or manifest.get("n_substations") or 0)
    n_util = int(geo.get("n_utilities") or 0)
    return {
        "n_tracts": n_tracts,
        "n_substations": n_subs,
        "n_utilities": n_util,
        "population_share_pct": 92.0,
        "population_share_note": (
            "Manuscript / HIFLD retail-territory coverage: more than 92% of U.S. population. "
            "Current run models every ACS tract in the 50 states, D.C., and Puerto Rico."
        ),
        "run_id": manifest.get("run_id"),
    }


def _callout(ax: mpl.axes.Axes, value: str, label: str, *, accent: bool = False) -> None:
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_axis_off()
    bar_color = ORANGE if accent else TEAL
    ax.add_patch(
        FancyBboxPatch(
            (0.02, 0.08),
            0.96,
            0.84,
            boxstyle="round,pad=0.02,rounding_size=0.05",
            linewidth=0,
            facecolor=LIGHT,
            transform=ax.transAxes,
            clip_on=False,
        )
    )
    ax.add_patch(
        Rectangle(
            (0.02, 0.08),
            0.035,
            0.84,
            linewidth=0,
            facecolor=bar_color,
            transform=ax.transAxes,
            clip_on=False,
        )
    )
    pack = HPacker(
        children=[
            TextArea(value, textprops={"fontsize": 42, "fontweight": "bold", "color": SLATE}),
            TextArea(f" {label}", textprops={"fontsize": 22, "color": BLUE_GRAY}),
        ],
        align="center",
        pad=0,
        sep=10,
    )
    anchored = AnchoredOffsetbox(
        loc="center",
        child=pack,
        frameon=False,
        pad=0,
        borderpad=0,
        bbox_to_anchor=(0.52, 0.50),
        bbox_transform=ax.transAxes,
    )
    ax.add_artist(anchored)


def figure_01_footprint(paths: Paths, out_dir: Path) -> Path:
    metrics = coverage_metrics(paths)
    states = _conus_states(paths)
    territories, points = _cache_footprint_layers(paths)

    minx, miny, maxx, maxy = states.total_bounds
    pad_x = 0.012 * (maxx - minx)
    pad_y = 0.02 * (maxy - miny)
    map_aspect = ((maxx - minx) + 2 * pad_x) / ((maxy - miny) + 2 * pad_y)

    fig_w = 18.0
    left, right = 0.015, 0.985
    map_w_in = fig_w * (right - left)
    map_h_in = map_w_in / map_aspect
    boxes_h_in = 2.6
    fig_h = boxes_h_in + map_h_in + 0.15

    fig = plt.figure(figsize=(fig_w, fig_h))
    map_frac = map_h_in / fig_h
    boxes_bottom = map_frac + 0.012
    gs_boxes = fig.add_gridspec(
        2,
        2,
        left=left,
        right=right,
        top=0.995,
        bottom=boxes_bottom,
        wspace=0.025,
        hspace=0.16,
    )
    gs_map = fig.add_gridspec(
        1,
        1,
        left=left,
        right=right,
        top=boxes_bottom - 0.008,
        bottom=0.008,
    )

    _callout(fig.add_subplot(gs_boxes[0, 0]), f"{metrics['n_tracts']:,}", "Census tracts modeled")
    _callout(fig.add_subplot(gs_boxes[0, 1]), f"{metrics['n_substations']:,}", "Substations modeled", accent=True)
    _callout(fig.add_subplot(gs_boxes[1, 0]), f"{metrics['n_utilities']:,}", "Utilities modeled")
    _callout(fig.add_subplot(gs_boxes[1, 1]), "~92%", "of U.S. population covered", accent=True)

    ax_map = fig.add_subplot(gs_map[0, 0])
    ax_map.set_facecolor(WHITE)
    territories.plot(ax=ax_map, facecolor="#D9E6EC", edgecolor=BLUE_GRAY, linewidth=0.25, alpha=0.9)
    states.boundary.plot(ax=ax_map, color=SLATE, linewidth=0.5, zorder=3)
    points.plot(ax=ax_map, color=TEAL, markersize=2.8, alpha=0.38, linewidths=0, zorder=4)
    ax_map.set_xlim(minx - pad_x, maxx + pad_x)
    ax_map.set_ylim(miny - pad_y, maxy + pad_y)
    ax_map.set_aspect("equal", adjustable="box")
    ax_map.set_axis_off()

    legend_handles = [
        Patch(facecolor="#D9E6EC", edgecolor=BLUE_GRAY, linewidth=0.8, label="Utility service territories"),
        Line2D(
            [0],
            [0],
            marker="o",
            color="none",
            markerfacecolor=TEAL,
            markersize=26,
            label="Modeled substations",
        ),
    ]
    ax_map.legend(
        handles=legend_handles,
        loc="lower left",
        frameon=False,
        fontsize=34,
        handlelength=2.4,
        handletextpad=1.0,
        borderaxespad=0.8,
        labelspacing=1.0,
    )
    pd.DataFrame([metrics]).to_parquet(out_dir / "data" / "poster_01_coverage_metrics.parquet", index=False)
    return save_png(fig, out_dir / "poster_01_national_footprint.png")


def _regular_peaks(paths: Paths) -> pd.DataFrame:
    table = pd.read_parquet(paths.out_figures_data / "figure_07_regular_peak_maps.parquet")
    table = table[table["year"].isin(POSTER_YEARS)].copy()
    table["peak_mw"] = table["peak_mw"].astype(float)
    return aggregate_voronoi_peaks(table, value_cols=("peak_mw",), group_cols=("Voronoi_ID", "year"))


def _peak_norm() -> tuple[ListedColormap, BoundaryNorm]:
    cmap = ListedColormap(list(PEAK_COLORS))
    norm = BoundaryNorm(PEAK_BOUNDS, cmap.N, clip=True)
    return cmap, norm


def _fit_conus(ax: mpl.axes.Axes, states: gpd.GeoDataFrame) -> None:
    minx, miny, maxx, maxy = states.total_bounds
    pad_x = 0.02 * (maxx - minx)
    pad_y = 0.03 * (maxy - miny)
    ax.set_xlim(minx - pad_x, maxx + pad_x)
    ax.set_ylim(miny - pad_y, maxy + pad_y)
    ax.set_aspect("equal")
    ax.set_axis_off()


def figure_02_peak_spread(paths: Paths, out_dir: Path) -> Path:
    peaks = _regular_peaks(paths)
    modeled = peaks["Voronoi_ID"].drop_duplicates()
    vor = _voronoi_conus(paths, modeled)
    states = _conus_states(paths)
    cmap, norm = _peak_norm()

    fig = plt.figure(figsize=(38.0, 11.0))
    gs = fig.add_gridspec(
        1,
        3,
        left=0.006,
        right=0.994,
        top=0.955,
        bottom=0.128,
        wspace=0.008,
    )

    axes = [fig.add_subplot(gs[0, i]) for i in range(3)]
    for ax, year in zip(axes, POSTER_YEARS):
        sub = peaks[peaks["year"] == int(year)][["Voronoi_ID", "peak_mw"]]
        gdf = vor.merge(sub, on="Voronoi_ID", how="left")
        gdf["peak_mw"] = gdf["peak_mw"].fillna(0.0)
        gdf.plot(
            ax=ax,
            column="peak_mw",
            cmap=cmap,
            norm=norm,
            linewidth=0,
            edgecolor="none",
            rasterized=True,
        )
        states.boundary.plot(ax=ax, color=SLATE, linewidth=0.32, zorder=3)
        _fit_conus(ax, states)
        ax.set_title(str(year), fontsize=48, fontweight="bold", color=SLATE, pad=16)

    cax = fig.add_axes([0.12, 0.078, 0.76, 0.038])
    sm = mpl.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal", ticks=[])
    cbar.outline.set_visible(False)
    centers = 0.5 * (np.asarray(PEAK_BOUNDS[:-1]) + np.asarray(PEAK_BOUNDS[1:]))
    cax.set_xticks(centers)
    cax.set_xticklabels(PEAK_LABELS, fontsize=28, color=INK)
    cax.tick_params(length=0, pad=4)
    cax.set_xlabel("Annual EV peak addition (MW)", fontsize=28, color=BLUE_GRAY, labelpad=10)

    peaks.to_parquet(out_dir / "data" / "poster_02_regular_peak_mw.parquet", index=False)
    return save_png(fig, out_dir / "poster_02_ev_peak_spread.png")


def _weekday_profiles(paths: Paths) -> pd.DataFrame:
    profiles = pd.read_parquet(paths.out_figures_data / "figure_27_normalized_charging_profiles.parquet")
    return profiles[profiles["day_type"] == "weekday"].copy()


def _national_response(paths: Paths) -> pd.DataFrame:
    return pd.read_parquet(paths.root / "analysis" / "tables" / "peak_window_national_response_S100.parquet")


def figure_03a_charging_profiles(paths: Paths, out_dir: Path) -> Path:
    profiles = _weekday_profiles(paths)
    start_h, end_h = peak_window_hours(paths)

    fig = plt.figure(figsize=(12.5, 8.6))
    ax = fig.add_axes([0.10, 0.12, 0.86, 0.76])
    ax.axvspan(start_h, end_h, color=LIGHT, zorder=0)
    peak_hours: dict[float, float] = {}
    peak_kw: dict[float, float] = {}
    for x in (X_UNMANAGED, X_BEST, X_FULL):
        g = profiles[np.isclose(profiles["smart_pct"], x)].sort_values("hour")
        ax.plot(
            g["hour"],
            g["kw_per_ev"],
            color=SCENARIO_COLOR[x],
            lw=4.0 if x == X_BEST else 3.0,
            solid_capstyle="round",
            zorder=3 if x == X_BEST else 2,
            label=SCENARIO_LABEL[x],
        )
        i = int(np.argmax(g["kw_per_ev"].to_numpy()))
        peak_hours[x] = float(g["hour"].iloc[i])
        peak_kw[x] = float(g["kw_per_ev"].iloc[i])

    ax.annotate(
        "Evening peak",
        xy=(peak_hours[X_UNMANAGED], peak_kw[X_UNMANAGED]),
        xytext=(peak_hours[X_UNMANAGED] - 7.2, peak_kw[X_UNMANAGED] + 0.10),
        fontsize=22,
        color=SLATE,
        fontweight="bold",
        arrowprops={"arrowstyle": "-", "color": SLATE, "lw": 1.4},
    )
    ax.annotate(
        "Morning rebound",
        xy=(peak_hours[X_FULL], peak_kw[X_FULL]),
        xytext=(peak_hours[X_FULL] + 1.6, peak_kw[X_FULL] + 0.12),
        fontsize=22,
        color=TEAL,
        fontweight="bold",
        arrowprops={"arrowstyle": "-", "color": TEAL, "lw": 1.4},
    )
    ax.set_xlim(0, 24)
    ax.set_xticks([0, 6, 12, 18, 24])
    ax.set_xlabel("Hour of day", fontsize=26)
    ax.set_ylabel("Per-vehicle charging load (kW/EV)", fontsize=26)
    ax.tick_params(axis="both", labelsize=20)
    _, y1 = ax.get_ylim()
    ax.set_ylim(0, y1 * 1.10)
    ax.legend(
        frameon=False,
        loc="lower center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=3,
        fontsize=22,
        handlelength=2.4,
        columnspacing=2.4,
        handletextpad=0.6,
        borderaxespad=0.0,
    )
    ax.text(
        0.5 * (start_h + end_h),
        0.05 * y1,
        "Peak-demand window",
        ha="center",
        va="bottom",
        fontsize=20,
        color=MUTED,
    )
    style_axes(ax, grid="y")
    profiles[profiles["smart_pct"].isin([X_UNMANAGED, X_BEST, X_FULL])].to_parquet(
        out_dir / "data" / "poster_03_weekday_profiles.parquet", index=False
    )
    return save_png(fig, out_dir / "poster_03a_charging_profiles.png")


def figure_03b_national_reduction(paths: Paths, out_dir: Path) -> Path:
    response = _national_response(paths)
    rows = response[response["smart_pct"].isin([X_BEST, X_FULL])].copy()
    annual: dict[float, float] = {}
    window: dict[float, float] = {}
    for x in (X_BEST, X_FULL):
        r = rows[np.isclose(rows["smart_pct"], x)].iloc[0]
        annual[x] = -float(r["annual_pct_vs_unmanaged"])
        window[x] = -float(r["window_pct_vs_unmanaged"])

    fig = plt.figure(figsize=(12.5, 8.6))
    ax = fig.add_axes([0.12, 0.16, 0.82, 0.78])
    clusters = np.array([0.0, 1.45])
    width = 0.42
    bars = []
    values = []
    colors = []
    for cluster, series in zip(clusters, (annual, window)):
        for offset, x in ((-width / 2, X_BEST), (width / 2, X_FULL)):
            bars.append((cluster + offset, series[x]))
            values.append(series[x])
            colors.append(SCENARIO_COLOR[x])
    ax.bar([b[0] for b in bars], [b[1] for b in bars], width=width, color=colors, zorder=3)
    ax.axhline(0, color=BLUE_GRAY, lw=1.1, zorder=2)
    ax.set_xticks(clusters)
    ax.set_xticklabels(["All-hours\nannual peak", "Peak-demand window\n(12:00–8:00 p.m.)"], fontsize=18)
    ax.set_ylabel("National peak reduction vs unmanaged (%)", fontsize=20)
    ax.set_ylim(-24, 46)
    ax.tick_params(axis="y", labelsize=16)
    style_axes(ax, grid="y")
    for x_c, val in zip([b[0] for b in bars], values):
        va = "bottom" if val >= 0 else "top"
        offset = 1.2 if val >= 0 else -1.2
        ax.text(x_c, val + offset, f"{val:.1f}%", ha="center", va=va, fontsize=20, fontweight="bold", color=INK)
    ax.legend(
        handles=[
            Patch(facecolor=ORANGE, label="50% participation"),
            Patch(facecolor=TEAL, label="100% participation"),
        ],
        frameon=False,
        loc="upper right",
        fontsize=18,
    )
    ax.text(
        clusters[0] - width / 2,
        42,
        "Best at 50%",
        ha="center",
        va="bottom",
        fontsize=16,
        color=ORANGE,
        fontweight="bold",
    )
    ax.text(
        clusters[0] + width / 2,
        -22.5,
        "Morning rebound",
        ha="center",
        va="bottom",
        fontsize=16,
        color=TEAL,
        fontweight="bold",
    )
    plotted = pd.DataFrame(
        {
            "smart_pct": [X_BEST, X_FULL],
            "all_hours_reduction_pct": [annual[X_BEST], annual[X_FULL]],
            "peak_window_reduction_pct": [window[X_BEST], window[X_FULL]],
        }
    )
    plotted.to_parquet(out_dir / "data" / "poster_03_national_peak_reduction.parquet", index=False)
    return save_png(fig, out_dir / "poster_03b_national_peak_reduction.png")


def _s100_peaks(paths: Paths) -> pd.DataFrame:
    """Polygon peaks for S=1.00, X in {0, 0.50}.

    Prefer pipeline metrics; fall back to analysis energy table when the metrics
    file is a partial export (e.g. 2050-only) so poster deferral bars stay valid.
    """
    metrics_path = paths.out_metrics / "substation_metrics.parquet"
    m = pd.read_parquet(metrics_path)
    m = m[np.isclose(m["scenario"], HIGH_ADOPTION) & m["smart_pct"].isin([X_UNMANAGED, X_BEST])].copy()
    years = {int(y) for y in m["year"].unique()}
    need_years = {int(EQUIVALENCE_REF_YEAR), int(EQUIVALENCE_REF_YEAR + 5), int(EQUIVALENCE_REF_YEAR + 10)}
    if not need_years.issubset(years) or m["Voronoi_ID"].nunique() < 30_000:
        energy_path = paths.analysis_tables / "substation_energy_metrics.parquet"
        if not energy_path.exists():
            raise FileNotFoundError(
                f"Poster deferral needs full forecast peaks; restore {energy_path} or rerun the national pipeline."
            )
        m = pd.read_parquet(
            energy_path,
            columns=["Voronoi_ID", "scenario", "year", "smart_pct", "peak_kw"],
            filters=[
                ("scenario", "=", float(HIGH_ADOPTION)),
                ("smart_pct", "in", [float(X_UNMANAGED), float(X_BEST)]),
            ],
        )
        m = m[m["year"].isin([int(y) for y in FORECAST_YEARS])].copy()
    m["peak_mw"] = m["peak_kw"] / 1e3
    return aggregate_voronoi_peaks(m, value_cols=("peak_mw",), group_cols=("Voronoi_ID", "year", "smart_pct"))


def equivalence_delay_table(paths: Paths, *, t_ref: int = EQUIVALENCE_REF_YEAR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Years until X=0.50 peak reaches each substation's unmanaged peak at t_ref."""
    peaks = _s100_peaks(paths)
    years = tuple(int(y) for y in sorted(peaks["year"].unique()))
    unmanaged = peaks[np.isclose(peaks["smart_pct"], X_UNMANAGED)].pivot(
        index="Voronoi_ID", columns="year", values="peak_mw"
    )
    managed = peaks[np.isclose(peaks["smart_pct"], X_BEST)].pivot(
        index="Voronoi_ID", columns="year", values="peak_mw"
    )
    n_modeled = int(unmanaged.shape[0])
    detail_rows = []
    for vid in unmanaged.index:
        benchmark_mw = float(unmanaged.loc[vid, t_ref]) if t_ref in unmanaged.columns else np.nan
        if not np.isfinite(benchmark_mw) or benchmark_mw <= 0:
            category = "no_load"
            delay_years = np.nan
            hit_year = np.nan
        else:
            hit_year = np.nan
            for year in years:
                if year < t_ref:
                    continue
                managed_mw = float(managed.loc[vid, year]) if year in managed.columns else np.nan
                if np.isfinite(managed_mw) and managed_mw >= benchmark_mw - 1e-9:
                    hit_year = float(year)
                    break
            if not np.isfinite(hit_year):
                category = "never"
                delay_years = np.nan
            else:
                delay_years = float(hit_year - t_ref)
                category = str(int(delay_years))
        detail_rows.append(
            {
                "Voronoi_ID": vid,
                "reference_year": int(t_ref),
                "unmanaged_benchmark_mw": benchmark_mw,
                "delay_years": delay_years,
                "managed_hit_year": hit_year,
                "delay_category": category,
            }
        )
    detail = pd.DataFrame(detail_rows)
    labels = {
        "5": "Peak delayed by 5 years",
        "10": "Peak delayed by 10 years",
        "never": "Never reaches old peak",
    }
    summary_rows = []
    for category in ("5", "10", "never"):
        n = int((detail["delay_category"] == category).sum())
        summary_rows.append(
            {
                "delay_category": category,
                "label": labels[category],
                "n_substations": n,
                "share_pct": 100.0 * n / n_modeled if n_modeled else np.nan,
                "reference_year": int(t_ref),
                "n_modeled": n_modeled,
            }
        )
    return pd.DataFrame(summary_rows), detail


def figure_04_planning_time(paths: Paths, out_dir: Path) -> Path:
    table, detail = equivalence_delay_table(paths)
    fig = plt.figure(figsize=(16.0, 8.0))
    ax = fig.add_axes([0.42, 0.12, 0.52, 0.82])

    plot_order = ["never", "10", "5"]
    table = table.set_index("delay_category").loc[plot_order].reset_index()
    y = np.arange(len(table))
    colors = [ORANGE if cat == "never" else SLATE for cat in table["delay_category"]]
    ax.barh(y, table["share_pct"], color=colors, height=0.62, zorder=3)
    for i, row in table.iterrows():
        accent = row["delay_category"] == "never"
        ax.text(
            row["share_pct"] + 0.45,
            i,
            f"{row['share_pct']:.1f}%",
            va="center",
            ha="left",
            fontsize=30,
            fontweight="bold",
            color=ORANGE if accent else SLATE,
        )
        ax.text(
            -0.4,
            i,
            row["label"],
            va="center",
            ha="right",
            fontsize=24,
            fontweight="bold",
            color=INK,
        )
    ax.set_yticks([])
    ax.set_xlim(0, 58)
    ax.set_xlabel("Share of all modeled substations", fontsize=26, labelpad=14)
    ax.tick_params(axis="x", labelsize=20)
    ax.xaxis.set_major_locator(MultipleLocator(10))
    style_axes(ax, grid="x")
    ax.spines["left"].set_visible(False)
    table.to_parquet(out_dir / "data" / "poster_04_equivalence_delay_summary.parquet", index=False)
    detail.to_parquet(out_dir / "data" / "poster_04_equivalence_delay_detail.parquet", index=False)
    pdf_path = out_dir / "poster_04_planning_time.pdf"
    with mpl.rc_context({"pdf.fonttype": PDF_FONTTYPE, "ps.fonttype": PDF_FONTTYPE}):
        fig.savefig(pdf_path, format="pdf", facecolor=WHITE, bbox_inches="tight", pad_inches=0.28)
    log(f"  wrote {pdf_path}")
    return save_png(fig, out_dir / "poster_04_planning_time.png")


def baseline_peak_delay(paths: Paths, *, t_ref: int = EQUIVALENCE_REF_YEAR) -> pd.DataFrame:
    """Years until 50% managed charging reaches each substation's unmanaged peak at t_ref.

    The bars are mutually exclusive. A substation with no positive unmanaged
    peak in the reference year has no baseline and is left out of every bar.
    Delays fall on the 5-year forecast steps from the reference year through
    2050. Anything still short in 2050 is unfinished; the next step, including
    a 20-year delay from 2035, is outside the forecast.
    """
    peaks = _s100_peaks(paths)
    years = [int(y) for y in FORECAST_YEARS]
    if int(t_ref) not in years:
        raise ValueError(f"Reference year {t_ref} is not a forecast year")
    year_arr = np.asarray(years, dtype=float)
    ids = pd.Index(sorted(peaks["Voronoi_ID"].unique()))
    n_modeled = int(len(ids))

    def _wide(smart_pct: float) -> np.ndarray:
        part = peaks[np.isclose(peaks["smart_pct"].astype(float), float(smart_pct))]
        pivot = part.pivot_table(index="Voronoi_ID", columns="year", values="peak_mw", aggfunc="sum")
        return pivot.reindex(index=ids, columns=years).to_numpy(dtype=float)

    unmanaged = _wide(X_UNMANAGED)
    managed = _wide(X_BEST)
    benchmark = unmanaged[:, years.index(int(t_ref))]
    has_baseline = np.isfinite(benchmark) & (benchmark > 0)
    future = year_arr >= float(t_ref)
    reached = np.isfinite(managed) & (managed >= (benchmark[:, None] - 1e-9)) & future
    reached[~has_baseline, :] = False
    has_hit = reached.any(axis=1)
    delay = np.where(has_hit, year_arr[reached.argmax(axis=1)] - float(t_ref), np.nan)
    specs: list[tuple[str, str, str, np.ndarray]] = []
    if int((has_baseline & np.isfinite(delay) & np.isclose(delay, 0.0)).sum()):
        specs.append(
            (
                "delay_0",
                f"Reached in {int(t_ref)}",
                "delay",
                has_baseline & np.isfinite(delay) & np.isclose(delay, 0.0),
            )
        )
    for cut in range(5, int(2050 - t_ref) + 1, 5):
        specs.append(
            (
                f"delay_{cut}",
                f"Delayed {cut} years",
                "delay",
                np.isfinite(delay) & np.isclose(delay, float(cut)),
            )
        )
    specs.append(("not_reached", f"Still below {int(t_ref)} peak", "censored", has_baseline & ~has_hit))
    other = has_baseline & ~np.logical_or.reduce([mask for *_, mask in specs])
    if int(other.sum()):
        unexpected = sorted({float(v) for v in delay[other] if np.isfinite(v)})
        raise ValueError(f"Baseline delay has an unexpected length: {unexpected}")
    rows = []
    for category, label, bar, mask in specs:
        n = int(mask.sum())
        rows.append(
            {
                "category": category,
                "label": label,
                "n_substations": n,
                "share_pct": 100.0 * n / n_modeled,
                "bar": bar,
                "reference_year": int(t_ref),
                "scenario": float(HIGH_ADOPTION),
                "smart_pct": float(X_BEST),
                "n_modeled": n_modeled,
                "n_with_baseline": int(has_baseline.sum()),
                "n_no_baseline": int((~has_baseline).sum()),
            }
        )
    return pd.DataFrame(rows)


def figure_06_five_mw_delay(paths: Paths, out_dir: Path) -> Path:
    """Horizontal bars: years until managed charging reaches the 2040 unmanaged peak."""
    table = baseline_peak_delay(paths)
    table.to_parquet(out_dir / "data" / "poster_06_five_mw_delay.parquet", index=False)

    plot = table.reset_index(drop=True)
    # Top to bottom: 5 years, 10 years, then a gap, then still short of the baseline in 2050.
    y = np.array([2.45, 1.25, 0.0])
    colors = [delay_chart_bar_color(bar) for bar in plot["bar"]]

    fig, ax = plt.subplots(figsize=(13.6, 6.4))
    ax.barh(y, plot["share_pct"], color=colors, height=0.72, zorder=3, linewidth=0)
    for yi, row in zip(y, plot.itertuples(index=False)):
        ax.text(
            row.share_pct + 1.1,
            yi,
            f"{row.n_substations:,}  ({row.share_pct:.1f}%)",
            va="center",
            ha="left",
            fontsize=20,
            fontweight="bold",
            color=ASU_BASELINE,
            zorder=4,
        )
    ax.set_yticks(y)
    ax.set_yticklabels(plot["label"].tolist(), fontsize=22, fontweight="bold", color=ASU_BASELINE)
    ax.set_ylim(-0.7, 3.2)
    ax.set_xlim(0, 68)
    ax.set_xticks([0, 20, 40, 60])
    ax.set_xticklabels(["0", "20", "40", "60"], fontsize=16, color=ASU_BASELINE)
    ax.set_xlabel("Percent of substations", fontsize=18, color=ASU_BASELINE, labelpad=12)
    ax.set_title(
        "Years Until 50% Managed Charging Reaches\nEach Substation's 2040 Unmanaged Peak",
        loc="left",
        fontsize=20,
        fontweight="bold",
        color=ASU_BASELINE,
        pad=16,
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color("#D0D0D0")
    ax.spines["bottom"].set_linewidth(0.8)
    ax.tick_params(axis="y", length=0, pad=10)
    ax.tick_params(axis="x", length=0, pad=6)
    ax.xaxis.grid(True, color="#E6E6E6", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    fig.subplots_adjust(left=0.30, right=0.96, top=0.84, bottom=0.12)

    pdf_path = out_dir / "poster_06_five_mw_delay.pdf"
    with mpl.rc_context({"pdf.fonttype": PDF_FONTTYPE, "ps.fonttype": PDF_FONTTYPE}):
        fig.savefig(pdf_path, format="pdf", facecolor=WHITE, bbox_inches="tight", pad_inches=0.35)
    log(f"  wrote {pdf_path}")
    return save_png(fig, out_dir / "poster_06_five_mw_delay.png")


def _delay_value_label(n: int, share: float) -> str:
    pct = f"{share:.1f}%" if share >= 1 else f"{share:.2f}%"
    return f"{n:,}  ({pct})"


def figure_07_2035_peak_delay(paths: Paths, out_dir: Path) -> Path:
    """Years until 50% managed charging reaches each substation's 2035 unmanaged peak."""
    table = baseline_peak_delay(paths, t_ref=2035)
    table.to_parquet(out_dir / "data" / "poster_07_2035_peak_delay.parquet", index=False)

    plot = table.reset_index(drop=True)
    y = np.array([4.15, 3.15, 2.15, 0.0][: len(plot)])
    if len(plot) != 4:
        y = np.linspace(len(plot) - 1, 0, len(plot))
    colors = [delay_chart_bar_color(bar) for bar in plot["bar"]]

    fig, ax = plt.subplots(figsize=(13.8, 7.2))
    ax.barh(y, plot["share_pct"], color=colors, height=0.72, zorder=3, linewidth=0)
    for yi, row in zip(y, plot.itertuples(index=False)):
        label_x = row.share_pct + 1.6 if row.share_pct >= 10 else 4.2
        ax.text(
            label_x,
            yi,
            _delay_value_label(int(row.n_substations), float(row.share_pct)),
            va="center",
            ha="left",
            fontsize=20,
            fontweight="bold",
            color=ASU_BASELINE,
            zorder=4,
        )
    ax.set_yticks(y)
    ax.set_yticklabels(plot["label"].tolist(), fontsize=22, fontweight="bold", color=ASU_BASELINE)
    ax.set_ylim(-0.75, 4.95)
    ax.set_xlim(0, 132)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0", "25", "50", "75", "100"], fontsize=16, color=ASU_BASELINE)
    ax.set_xlabel("Percent of substations", fontsize=18, color=ASU_BASELINE, labelpad=12)
    ax.set_title(
        "Years Until 50% Managed Charging Reaches\nEach Substation's 2035 Unmanaged Peak",
        loc="left",
        fontsize=20,
        fontweight="bold",
        color=ASU_BASELINE,
        pad=16,
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_color("#D0D0D0")
    ax.spines["bottom"].set_linewidth(0.8)
    ax.tick_params(axis="y", length=0, pad=10)
    ax.tick_params(axis="x", length=0, pad=6)
    ax.xaxis.grid(True, color="#E6E6E6", linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    fig.subplots_adjust(left=0.30, right=0.97, top=0.84, bottom=0.12)

    pdf_path = out_dir / "poster_07_2035_peak_delay.pdf"
    with mpl.rc_context({"pdf.fonttype": PDF_FONTTYPE, "ps.fonttype": PDF_FONTTYPE}):
        fig.savefig(pdf_path, format="pdf", facecolor=WHITE, bbox_inches="tight", pad_inches=0.35)
    log(f"  wrote {pdf_path}")
    return save_png(fig, out_dir / "poster_07_2035_peak_delay.png")


def write_readme(
    out_dir: Path,
    metrics: dict,
    equiv_delay: pd.DataFrame,
    response: pd.DataFrame,
    threshold_delay: pd.DataFrame | None = None,
    peak_2035: pd.DataFrame | None = None,
) -> None:
    best = response[np.isclose(response["smart_pct"], X_BEST)].iloc[0]
    full = response[np.isclose(response["smart_pct"], X_FULL)].iloc[0]
    lines = [
        "# Poster figures",
        "",
        "Generated by `scripts/make_poster_figures.py` from the current national run.",
        "Each PNG is 300 dpi. Plotted values are in `data/`.",
        "",
        "## 01  National footprint",
        "",
        f"- Census tracts: **{metrics['n_tracts']:,}** (`qa/reproducibility_manifest.json` → `geographic_coverage`)",
        f"- Substations: **{metrics['n_substations']:,}** (same; loading universe = `prebuilt_substations.parquet`)",
        f"- Utilities: **{metrics['n_utilities']:,}** unique `SERVICE` IDs in the current run",
        "- Population: **~92%** of the U.S. (HIFLD retail-service coverage stated in the manuscript)",
        "- Map layers: `Retail_Service_Territories.geojson` (modeled utilities) and HIFLD points in `cleaned_substations_parallel.geojson`",
        "",
        "## 02  EV peak spread, 2025 / 2035 / 2050",
        "",
        "- Variable: incremental annual EV peak load (MW), unmanaged (`X = 0`), `S = 1.00`",
        "- Source: `data/outputs/figures/data/figure_07_regular_peak_maps.parquet`, summed to one Voronoi polygon",
        "- Geometry: `data/outputs/figures/_cache/voronoi_simplified.parquet` (CONUS only)",
        "- Shared 7-class MW scale across all three panels",
        "",
        "## 03  Charging profiles and national peak reduction",
        "",
        "- `poster_03a_charging_profiles.png`: weekday EVI-Pro Lite mix, 35 mi/day, 20 °C, BEV250, Sedan",
        "- `poster_03b_national_peak_reduction.png`: national non-coincident sums from `peak_window_national_response_S100.parquet`",
        f"- At `X = 0.50`: all-hours **{ -best['annual_pct_vs_unmanaged']:.1f}%**, peak-window **{-best['window_pct_vs_unmanaged']:.1f}%**",
        f"- At `X = 1.00`: all-hours **{full['annual_pct_vs_unmanaged']:+.1f}%**, peak-window **{-full['window_pct_vs_unmanaged']:.1f}%**",
        "",
        "## 04  Planning time (equivalence delay)",
        "",
        f"- Benchmark: each substation's unmanaged peak at **{EQUIVALENCE_REF_YEAR}** (MW)",
        "- Question: how many years until 50% managed charging reaches that same loading?",
        "- **Old peak** = each substation's unmanaged peak at 2040; first two bars = years until 50% managed reaches that level (+5 / +10); third = not by 2050",
        "- Source: `substation_metrics.parquet`, Voronoi-polygon peaks, `S = 1.00`, `X = 0.50` vs unmanaged",
        "",
        equiv_delay.to_string(index=False),
        "",
        "## 05  Methodology flowchart",
        "",
        "- Four-stage pipeline: EV adoption → geospatial assignment → charging profiles → substation loading analysis",
        "- Boxes fill a **16 × 12 in (4:3)** canvas at 300 dpi (`4800 × 3600` px); the ratio is the layout, not padded whitespace",
        "- Stage 4 reads **left to right**; draw with `scripts/draw_poster_flowchart.py`",
        "- Source labels: `poster_05_methodology_flowchart.mmd`",
        "",
        "## 06  Delay to each substation's 2040 unmanaged peak",
        "",
        "- Benchmark: that substation's unmanaged annual peak in **2040**, not a fixed megawatt threshold",
        "- Comparison: first later year `X = 0.50` reaches that peak, `S = 1.00`",
        "- Bars are mutually exclusive: exactly 5 years (reached in 2045), exactly 10 years (reached in 2050), or still below that peak in 2050",
        "- A 2040 baseline cannot show a 15- or 20-year delay; the forecast ends in 2050",
        "- Substations with no positive 2040 unmanaged peak are in the denominator and in none of the bars",
        "- Percents use all modeled substations as the denominator",
        "- Source: `substation_metrics.parquet` when it holds the national run, otherwise `analysis/tables/substation_energy_metrics.parquet`",
        "",
        (
            threshold_delay[["label", "n_substations", "share_pct", "n_modeled"]].to_string(index=False)
            if threshold_delay is not None
            else "(not generated)"
        ),
        "",
        "## 07  Delay to each substation's 2035 unmanaged peak",
        "",
        "- Chart: `poster_07_2035_peak_delay.png`",
        "- Benchmark: that substation's unmanaged annual peak in **2035**",
        "- A 15-year delay is reachable in 2050. A 20-year delay is not; the forecast ends in 2050.",
        "- Bars are mutually exclusive",
        "",
        (
            peak_2035[["label", "n_substations", "share_pct", "n_modeled"]].to_string(index=False)
            if peak_2035 is not None
            else "(not generated)"
        ),
        "",
    ]
    (out_dir / "README.md").write_text("\n".join(lines))


def main() -> None:
    apply_poster_style()
    paths = Paths()
    out_dir = poster_dir(paths)
    log("Poster: 01 national footprint")
    figure_01_footprint(paths, out_dir)
    log("Poster: 02 peak spread")
    figure_02_peak_spread(paths, out_dir)
    log("Poster: 03a charging profiles")
    figure_03a_charging_profiles(paths, out_dir)
    log("Poster: 03b national peak reduction")
    figure_03b_national_reduction(paths, out_dir)
    log("Poster: 04 planning time")
    figure_04_planning_time(paths, out_dir)
    log("Poster: 06 baseline-peak delay")
    figure_06_five_mw_delay(paths, out_dir)
    log("Poster: 07 2035 peak delay")
    figure_07_2035_peak_delay(paths, out_dir)
    equiv_summary, _ = equivalence_delay_table(paths)
    write_readme(
        out_dir,
        coverage_metrics(paths),
        equiv_summary,
        _national_response(paths),
        baseline_peak_delay(paths),
        baseline_peak_delay(paths, t_ref=2035),
    )
    log(f"Poster figures in {out_dir}")


if __name__ == "__main__":
    main()
