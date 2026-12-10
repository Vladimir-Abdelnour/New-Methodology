#!/usr/bin/env python3
"""Publication figures for the Manuscript 1 results section.

Draws the EAP-rate search with a free midpoint. Reads the adoption forecast
and the analysis tables built from it. Does not refit gamma, edit methodology
YAML, or read the joint free-rate curves or the locked-midpoint archive.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from matplotlib.colors import BoundaryNorm, ListedColormap, LogNorm, Normalize, PowerNorm  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy.stats import gaussian_kde  # noqa: E402

from evload.analysis.annual import annual_from_parameters  # noqa: E402
from evload.analysis.manuscript.adoption_results import milestone_year  # noqa: E402
from evload.figures.geo import (  # noqa: E402
    AK_FIPS,
    HI_FIPS,
    GeoBundle,
    add_usa_panel,
    draw_usa_choropleth,
    layer_has_region,
    region_has_values,
)
from evload.figures.style import (  # noqa: E402
    CMAP_ADOPTION_COUNT,
    CMAP_ADOPTION_RATE,
    SCENARIO_COLOR,
    inspect_count_scale,
    finish_axes,
    finish_colorbar,
    maybe_mpl,
    save_figure,
    save_plot_data,
    scenario_corner_label,
)
from evload.ids import STATE_FIPS_TO_ABBR  # noqa: E402
from evload.paths import Paths, load_methodology  # noqa: E402

FOLDER_NAME = "results_eap_rate_free_midpoint"
REFERENCE_S = 0.60
MAP_YEARS = (2030, 2040, 2050)
MILESTONE_THRESHOLDS = (0.10, 0.25, 0.50)
PARENT_ORDER = ("ZIP", "COUNTY", "STATE")
PARENT_LABEL = {"ZIP": "ZIP", "COUNTY": "County", "STATE": "State"}
PARENT_COLOR = {"ZIP": "#0072B2", "COUNTY": "#D55E00", "STATE": "#009E73"}
SCENARIO_MARKER = {0.20: "o", 0.40: "s", 0.60: "D", 0.80: "^", 1.00: "v"}
POSTAL = {**STATE_FIPS_TO_ABBR, "72": "PR"}
CLASS_LABELS = (
    "Through 2030",
    "2031–2035",
    "2036–2040",
    "2041–2045",
    "2046–2050",
    "Not by 2050",
)
NEVER_COLOR = "#2166AC"


def scenario_marker(s: float) -> str:
    for key, marker in SCENARIO_MARKER.items():
        if np.isclose(float(s), float(key)):
            return marker
    return "o"


def scenario_color(s: float) -> str:
    for key, color in SCENARIO_COLOR.items():
        if np.isclose(float(s), float(key)):
            return color
    raise KeyError(f"No scenario color for S = {float(s):.2f}")


def as_geoid(series: pd.Series, width: int) -> pd.Series:
    text = series.astype(str).str.replace(r"\.0$", "", regex=True)
    digits = text.str.replace(r"\D", "", regex=True)
    return digits.str[-width:].str.zfill(width)


def style_horizontal_colorbar(cbar, label: str, ticks) -> None:
    """Ticks under the bar and the quantity label above it, so they do not collide."""
    if ticks is not None:
        cbar.set_ticks(list(ticks))
    cbar.ax.xaxis.set_ticks_position("bottom")
    cbar.ax.xaxis.set_label_position("top")
    cbar.ax.set_xlabel(label, fontweight="bold", fontsize=9, labelpad=4)
    cbar.ax.tick_params(labelsize=8, width=0.8)
    for tick_label in cbar.ax.get_xticklabels():
        tick_label.set_fontweight("bold")
    solids = getattr(cbar, "solids", None)
    if solids is not None:
        solids.set_rasterized(False)


def panel_letter(ax, letter: str, x: float = 0.0, y: float = 1.02) -> None:
    ax.text(
        x,
        y,
        f"({letter})",
        transform=ax.transAxes,
        ha="left",
        va="bottom",
        fontsize=11,
        fontweight="bold",
        clip_on=False,
        zorder=5,
    )


def output_dirs(paths: Paths) -> dict[str, Path]:
    root = paths.out_figures / FOLDER_NAME
    dirs = {
        "root": root,
        "images": root / "images",
        "pdf": root / "pdf",
        "svg": root / "svg",
        "data": root / "data",
    }
    for folder in dirs.values():
        folder.mkdir(parents=True, exist_ok=True)
    return dirs


def save_named(fig, plt, dirs: dict[str, Path], stem: str, table: pd.DataFrame, dpi: int) -> None:
    save_figure(
        fig,
        dirs["images"] / stem,
        plt,
        pdf_dir=dirs["pdf"],
        svg_dir=dirs["svg"],
        dpi=dpi,
        pad_inches=0.04,
    )
    save_plot_data(table, dirs["images"] / stem, data_dir=dirs["data"])


def label_line_ends(ax, entries: list[tuple[float, str, str]], x_anchor: float) -> None:
    """Place scenario labels in the right margin, nudged so they do not collide."""
    if not entries:
        return
    ordered = sorted(entries, key=lambda item: item[0])
    ymin, ymax = ax.get_ylim()
    span = max(ymax - ymin, 1e-9)
    gap = 0.062 * span
    placed = [item[0] for item in ordered]
    for i in range(1, len(placed)):
        if placed[i] < placed[i - 1] + gap:
            placed[i] = placed[i - 1] + gap
    ceiling = ymax - 0.02 * span
    if placed[-1] > ceiling:
        placed = [y - (placed[-1] - ceiling) for y in placed]
    floor = ymin + 0.02 * span
    if placed[0] < floor:
        placed = [y + (floor - placed[0]) for y in placed]
    x_text = x_anchor + 0.55
    for y_text, (y_data, text, color) in zip(placed, ordered):
        ax.annotate(
            text,
            xy=(x_anchor, y_data),
            xytext=(x_text, y_text),
            textcoords="data",
            ha="left",
            va="center",
            color=color,
            fontsize=8,
            fontweight="bold",
            clip_on=False,
            annotation_clip=False,
            arrowprops=None
            if abs(y_text - y_data) < 0.35 * gap
            else {"arrowstyle": "-", "color": color, "lw": 0.45, "shrinkA": 0, "shrinkB": 2},
            zorder=4,
        )


def load_parameters(forecast_path: Path) -> pd.DataFrame:
    columns = ["tract_id", "scenario", "year", "R_i", "K_i_S", "gamma_i_S", "y_half", "state_id"]
    early = pd.read_parquet(forecast_path, columns=columns, filters=[("year", "=", 2025)])
    late = pd.read_parquet(forecast_path, columns=columns, filters=[("year", "=", 2050)])
    if "y_half" not in late.columns:
        raise SystemExit("Forecast has no y_half column. This is not the free-midpoint specification.")
    merged = early.merge(late, on=["tract_id", "scenario"], suffixes=("_2025", "_2050"))
    for name in ("gamma_i_S", "y_half", "R_i", "K_i_S"):
        delta = np.nanmax(np.abs(merged[f"{name}_2025"].to_numpy(dtype=float) - merged[f"{name}_2050"].to_numpy(dtype=float)))
        if not np.isfinite(delta) or delta > 1e-8:
            raise SystemExit(f"{name} changes between 2025 and 2050 (max abs diff {delta}).")
    params = late.copy()
    params["tract_id"] = as_geoid(params["tract_id"], 11)
    params["state_id"] = as_geoid(params["state_id"], 2)
    wide = params.pivot(index="tract_id", columns="scenario", values="gamma_i_S")
    gamma_span = float((wide.max(axis=1) - wide.min(axis=1)).max())
    if gamma_span > 1e-8:
        raise SystemExit(f"gamma_i_S is not identical across scenarios (max span {gamma_span}).")
    r_wide = params.pivot(index="tract_id", columns="scenario", values="R_i")
    r_span = float((r_wide.max(axis=1) - r_wide.min(axis=1)).max())
    if r_span > 1e-8:
        raise SystemExit(f"R_i is not identical across scenarios (max span {r_span}).")
    reference = params[np.isclose(params["scenario"], REFERENCE_S)]
    if reference.empty:
        raise SystemExit("Forecast has no S = 0.60 rows.")
    corr = float(np.corrcoef(reference["gamma_i_S"].to_numpy(dtype=float), reference["R_i"].to_numpy(dtype=float))[0, 1])
    if corr < 0.999:
        raise SystemExit(f"corr(gamma_i_S, R_i) = {corr:.6f}. Expected 1 for the EAP-rate specification.")
    scenarios = sorted(float(s) for s in params["scenario"].unique())
    for s in scenarios:
        scenario_color(s)
    print(f"Spec OK: y_half present, gamma identical across S, corr(gamma, R_i) = {corr:.6f}")
    return params


def load_annual(paths: Paths, params: pd.DataFrame) -> pd.DataFrame:
    annual_path = paths.out_adoption / "tract_adoption_annual.parquet"
    columns = ["tract_id", "scenario", "year", "penetration", "EV_count", "vehicle_stock"]
    if annual_path.exists():
        annual = pd.read_parquet(annual_path, columns=columns)
    else:
        features = pd.read_parquet(
            paths.out_adoption / "tract_features.parquet",
            columns=["tract_id", "V_2024", "vehicle_stock"],
        )
        evaluated = annual_from_parameters(params, features, load_methodology(paths))
        annual = evaluated[columns]
    annual["tract_id"] = as_geoid(annual["tract_id"], 11)
    return annual


def top_decile_shares(annual: pd.DataFrame) -> pd.DataFrame:
    """Share of EVs and of vehicle stock in the top 10% of tracts by penetration."""
    rows = []
    for (scenario, year), g in annual.groupby(["scenario", "year"], sort=True):
        pen = g["penetration"].to_numpy(dtype=float)
        ev = g["EV_count"].to_numpy(dtype=float)
        stock = g["vehicle_stock"].to_numpy(dtype=float)
        ok = np.isfinite(pen) & np.isfinite(ev) & np.isfinite(stock)
        pen, ev, stock = pen[ok], ev[ok], stock[ok]
        n_top = max(1, int(np.ceil(0.10 * pen.size)))
        top = np.argsort(pen, kind="mergesort")[-n_top:]
        ev_sum = float(ev.sum())
        stock_sum = float(stock.sum())
        rows.append(
            {
                "scenario": float(scenario),
                "year": int(year),
                "n_tracts": int(pen.size),
                "top10_n_tracts": int(n_top),
                "ev_share_percent": 100.0 * float(ev[top].sum() / ev_sum) if ev_sum > 0 else np.nan,
                "stock_share_percent": 100.0 * float(stock[top].sum() / stock_sum) if stock_sum > 0 else np.nan,
            }
        )
    return pd.DataFrame(rows)


def check_decile_against_table(shares: pd.DataFrame, table_path: Path) -> None:
    if not table_path.exists():
        return
    stored = pd.read_parquet(table_path)
    merged = shares.merge(stored, on=["scenario", "year"], how="inner", suffixes=("", "_stored"))
    if merged.empty:
        return
    ev_gap = np.nanmax(np.abs(merged["ev_share_percent"] / 100.0 - merged["top10_ev_share"]))
    stock_gap = np.nanmax(np.abs(merged["stock_share_percent"] / 100.0 - merged["top10_vehicle_stock_share"]))
    if ev_gap > 1e-6 or stock_gap > 1e-6:
        raise SystemExit(f"Top-decile shares disagree with penetration_dispersion.parquet ({ev_gap}, {stock_gap}).")


def year_class(year: np.ndarray) -> np.ndarray:
    code = np.full(np.shape(year), 5, dtype=int)
    reached = np.isfinite(year) & (year <= 2050.0)
    code[reached & (year <= 2030)] = 0
    code[reached & (year > 2030) & (year <= 2035)] = 1
    code[reached & (year > 2035) & (year <= 2040)] = 2
    code[reached & (year > 2040) & (year <= 2045)] = 3
    code[reached & (year > 2045) & (year <= 2050)] = 4
    return code


def class_colors(plt) -> list:
    base = plt.colormaps["YlOrRd"].resampled(5)
    return [base(i) for i in range(5)] + [NEVER_COLOR]


def fig01_parent_fit(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    parent = pd.read_parquet(paths.analysis_tables / "calibration_parent_errors.parquet")
    use = parent[np.isclose(parent["scenario"], REFERENCE_S)].copy()
    use = use[np.isfinite(use["EV_observed"]) & np.isfinite(use["EV_fitted"])]
    use = use[use["EV_observed"] > 0].copy()
    use["signed_percent_error"] = 100.0 * (use["EV_fitted"] - use["EV_observed"]) / use["EV_observed"]
    use["in_scatter"] = use["EV_fitted"] > 0

    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.85))
    ax = axes[0]
    scatter = use[use["in_scatter"]]
    lo = float(min(scatter["EV_observed"].min(), scatter["EV_fitted"].min()))
    hi = float(max(scatter["EV_observed"].max(), scatter["EV_fitted"].max()))
    lo = 10 ** np.floor(np.log10(lo))
    hi = 10 ** np.ceil(np.log10(hi))
    for ptype in PARENT_ORDER:
        g = scatter[scatter["parent_type"] == ptype]
        ax.scatter(
            g["EV_observed"],
            g["EV_fitted"],
            s={"ZIP": 8, "COUNTY": 14, "STATE": 22}[ptype],
            c=PARENT_COLOR[ptype],
            alpha={"ZIP": 0.22, "COUNTY": 0.55, "STATE": 0.9}[ptype],
            linewidths=0,
            label=PARENT_LABEL[ptype],
            zorder={"ZIP": 2, "COUNTY": 3, "STATE": 4}[ptype],
            rasterized=False,
        )
    ax.plot([lo, hi], [lo, hi], color="black", lw=0.9, zorder=1, label="One-to-one")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("Observed parent EVs (log scale)")
    ax.set_ylabel("Fitted parent EVs (log scale)")
    finish_axes(ax, grid="both")
    ax.minorticks_off()
    panel_letter(ax, "a", x=-0.02, y=1.03)

    ax = axes[1]
    for ptype in PARENT_ORDER:
        values = np.sort(use.loc[use["parent_type"] == ptype, "signed_percent_error"].to_numpy(dtype=float))
        values = values[np.isfinite(values)]
        cdf = np.arange(1, values.size + 1) / values.size
        ax.plot(values, cdf, color=PARENT_COLOR[ptype], lw=1.7, label=PARENT_LABEL[ptype])
    ax.axvline(0, color="#444444", lw=0.7, zorder=0)
    ax.set_xscale("symlog", linthresh=100)
    ax.set_xlim(-120, max(8000, float(np.nanpercentile(use["signed_percent_error"], 99.5))))
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("Signed percent error (symlog scale)")
    ax.set_ylabel("Cumulative share of parents")
    finish_axes(ax, grid="both")
    panel_letter(ax, "b", x=-0.02, y=1.03)

    legend_handles = [
        Line2D([0], [0], marker="o", color=PARENT_COLOR[ptype], lw=0, ms=6, label=PARENT_LABEL[ptype])
        for ptype in PARENT_ORDER
    ]
    legend_handles.append(Line2D([0], [0], color="black", lw=0.9, label="One-to-one"))
    fig.legend(
        handles=legend_handles,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.02),
        ncol=4,
        frameon=False,
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    keep = [
        "scenario",
        "year",
        "parent_type",
        "parent_id",
        "EV_observed",
        "EV_fitted",
        "signed_percent_error",
        "in_scatter",
    ]
    save_named(fig, plt, dirs, "01_historical_parent_fit", use[keep], dpi)


def fig02_national(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    national = pd.read_parquet(paths.analysis_tables / "national_trajectories.parquet").sort_values(["scenario", "year"])
    fig, axes = plt.subplots(1, 2, figsize=(7.45, 3.55), sharex=True)
    end_labels_ev: list[tuple[float, str, str]] = []
    end_labels_add: list[tuple[float, str, str]] = []
    for scenario, g in national.groupby("scenario"):
        g = g.sort_values("year")
        color = scenario_color(float(scenario))
        label = scenario_corner_label(float(scenario))
        axes[0].plot(g["year"], g["EV_count"] / 1e6, color=color, lw=1.8, solid_capstyle="round")
        axes[1].plot(g["year"], g["annual_net_additions"] / 1e6, color=color, lw=1.8, solid_capstyle="round")
        last = g[g["year"] == 2050].iloc[0]
        end_labels_ev.append((float(last["EV_count"]) / 1e6, label, color))
        end_labels_add.append((float(last["annual_net_additions"]) / 1e6, label, color))
    axes[0].set_ylabel("EVs (millions)")
    axes[1].set_ylabel("Annual net additions (million EVs)")
    for ax in axes:
        ax.set_xlabel("Year")
        ax.set_xlim(2024.5, 2050.5)
        ax.set_xticks([2025, 2030, 2035, 2040, 2045, 2050])
        finish_axes(ax, grid="y")
    axes[0].set_ylim(bottom=0)
    axes[1].set_ylim(bottom=0)
    panel_letter(axes[0], "a", x=-0.08, y=1.03)
    panel_letter(axes[1], "b", x=-0.08, y=1.03)
    label_line_ends(axes[0], end_labels_ev, 2050)
    label_line_ends(axes[1], end_labels_add, 2050)
    fig.tight_layout()
    plotted = national[["scenario", "year", "EV_count", "annual_net_additions", "vehicle_stock"]].copy()
    plotted["ev_millions"] = plotted["EV_count"] / 1e6
    plotted["additions_millions"] = plotted["annual_net_additions"] / 1e6
    save_named(
        fig,
        plt,
        dirs,
        "02_national_trajectories",
        plotted[["scenario", "year", "ev_millions", "additions_millions"]],
        dpi,
    )


_TRACT_LAYERS = None


def tract_layers(paths: Paths):
    global _TRACT_LAYERS
    if _TRACT_LAYERS is None:
        _TRACT_LAYERS = GeoBundle(paths).tracts()
    return _TRACT_LAYERS


def draw_three_maps(fig, gs, plt, layers, table: pd.DataFrame, value_col: str, cmap, norm) -> None:
    show_ak = layer_has_region(layers, AK_FIPS) and region_has_values(layers, table, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS) and region_has_values(layers, table, HI_FIPS)
    letters = ("a", "b", "c")
    for i, year in enumerate(MAP_YEARS):
        axes = add_usa_panel(
            fig,
            gs[0, i],
            plt,
            alaska=show_ak,
            hawaii=show_hi,
            ak_box=[0.01, 0.02, 0.24, 0.30],
            hi_box=[0.26, 0.03, 0.16, 0.14],
            inset_fontsize=7,
            labels_inside=True,
            inset_frame=False,
        )
        draw_usa_choropleth(
            axes,
            layers,
            table[table["year"] == year],
            value_col,
            cmap,
            norm,
            show_ak=show_ak,
            show_hi=show_hi,
            value_agg="first",
            outline_width=0.0,
            rasterized=True,
            polygon_edgecolor="face",
            polygon_linewidth=0.6,
            inset_focus=False,
        )
        axes[0].text(
            0.0,
            1.02,
            f"({letters[i]})  {year}",
            transform=axes[0].transAxes,
            ha="left",
            va="bottom",
            fontsize=11,
            fontweight="bold",
            clip_on=False,
        )


def scenario_slug(scenario: float) -> str:
    return f"s{int(round(float(scenario) * 100)):02d}"


def selected_scenarios(scenario: float | None) -> tuple[float, ...]:
    if scenario is None:
        return (0.20, 0.40, 0.60, 0.80, 1.00)
    return (float(scenario),)


def load_map_frame(paths: Paths, scenario: float | None = None) -> pd.DataFrame:
    frame = pd.read_parquet(
        paths.out_adoption / "tract_adoption_forecast.parquet",
        columns=["tract_id", "scenario", "year", "penetration", "EV_count", "state_id"],
        filters=[("year", "in", list(MAP_YEARS))],
    )
    frame["tract_id"] = as_geoid(frame["tract_id"], 11)
    frame["state_id"] = as_geoid(frame["state_id"], 2)
    frame["penetration_percent"] = 100.0 * frame["penetration"]
    if scenario is not None:
        frame = frame[np.isclose(frame["scenario"], float(scenario))].copy()
    return frame


def _map_canvas(plt):
    fig = plt.figure(figsize=(11.0, 4.7))
    gs = fig.add_gridspec(
        2,
        3,
        height_ratios=[1.0, 0.06],
        left=0.012,
        right=0.988,
        top=0.90,
        bottom=0.12,
        hspace=0.05,
        wspace=0.04,
    )
    return fig, gs


def fig03_penetration_maps(paths: Paths, plt, dirs: dict[str, Path], dpi: int, scenario: float | None = None) -> None:
    frame = load_map_frame(paths, scenario)
    layers = tract_layers(paths)
    norm = Normalize(vmin=0.0, vmax=100.0)
    for value in selected_scenarios(scenario):
        part = frame[np.isclose(frame["scenario"], value)].copy()
        if part.empty:
            raise SystemExit(f"No penetration rows for scenario {value}")
        fig, gs = _map_canvas(plt)
        draw_three_maps(fig, gs, plt, layers, part, "penetration_percent", CMAP_ADOPTION_RATE, norm)
        cax = fig.add_subplot(gs[1, :])
        sm = plt.cm.ScalarMappable(cmap=CMAP_ADOPTION_RATE, norm=norm)
        sm.set_array([])
        cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
        style_horizontal_colorbar(cbar, "Percent of light-duty vehicles", [0, 20, 40, 60, 80, 100])
        save_named(
            fig,
            plt,
            dirs,
            f"03_penetration_maps_{scenario_slug(value)}",
            part[["tract_id", "scenario", "year", "penetration_percent"]],
            dpi,
        )
        plt.close(fig)


def count_norm(values: np.ndarray):
    kind, vmin, vmax = inspect_count_scale(values)
    if kind == "log":
        norm = LogNorm(vmin=max(vmin, 1.0), vmax=vmax)
        label = "Number of EVs (log scale)"
        ticks = [10, 100, 1000, 10000]
        ticks = [tick for tick in ticks if vmin * 0.8 <= tick <= vmax * 1.05]
    else:
        norm = PowerNorm(gamma=0.5, vmin=0.0, vmax=vmax)
        label = "Number of EVs"
        raw_ticks = np.array([0, 2000, 4000, 6000, 8000, 10000, 12000], dtype=float)
        ticks = raw_ticks[raw_ticks <= float(vmax) + 1.0]
    return norm, label, ticks


def fig04_count_maps(paths: Paths, plt, dirs: dict[str, Path], dpi: int, scenario: float | None = None) -> None:
    frame = load_map_frame(paths, None)
    if scenario is not None:
        frame = frame[np.isclose(frame["scenario"], float(scenario))].copy()
    layers = tract_layers(paths)
    norm, label, ticks = count_norm(frame["EV_count"].to_numpy(dtype=float) if scenario is None else load_map_frame(paths, None)["EV_count"].to_numpy(dtype=float))
    for value in selected_scenarios(scenario):
        part = frame[np.isclose(frame["scenario"], value)].copy()
        if part.empty:
            raise SystemExit(f"No count rows for scenario {value}")
        fig, gs = _map_canvas(plt)
        draw_three_maps(fig, gs, plt, layers, part, "EV_count", CMAP_ADOPTION_COUNT, norm)
        cax = fig.add_subplot(gs[1, :])
        sm = plt.cm.ScalarMappable(cmap=CMAP_ADOPTION_COUNT, norm=norm)
        sm.set_array([])
        cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
        style_horizontal_colorbar(cbar, label, ticks)
        save_named(
            fig,
            plt,
            dirs,
            f"04_ev_count_maps_{scenario_slug(value)}",
            part[["tract_id", "scenario", "year", "EV_count"]],
            dpi,
        )
        plt.close(fig)


def draw_map_cell(fig, spec, plt, layers, table, year, value_col, cmap, norm, heading: str | None) -> None:
    show_ak = layer_has_region(layers, AK_FIPS) and region_has_values(layers, table, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS) and region_has_values(layers, table, HI_FIPS)
    axes = add_usa_panel(
        fig,
        spec,
        plt,
        alaska=show_ak,
        hawaii=show_hi,
        ak_box=[0.01, 0.02, 0.22, 0.28],
        hi_box=[0.24, 0.03, 0.15, 0.13],
        inset_fontsize=5,
        labels_inside=True,
        inset_frame=False,
    )
    draw_usa_choropleth(
        axes,
        layers,
        table[table["year"] == year],
        value_col,
        cmap,
        norm,
        show_ak=show_ak,
        show_hi=show_hi,
        value_agg="first",
        outline_width=0.0,
        rasterized=True,
        polygon_edgecolor="face",
        polygon_linewidth=0.35,
        inset_focus=False,
    )
    if heading:
        axes[0].text(
            0.0,
            1.01,
            heading,
            transform=axes[0].transAxes,
            ha="left",
            va="bottom",
            fontsize=8,
            clip_on=False,
        )


def draw_scenario_grid(fig, gs, plt, layers, frame, value_col, cmap, norm) -> None:
    scenarios = selected_scenarios(None)
    for row, scenario in enumerate(scenarios):
        part = frame[np.isclose(frame["scenario"], scenario)]
        if part.empty:
            raise SystemExit(f"No map rows for scenario {scenario}")
        for col, year in enumerate(MAP_YEARS):
            bits = []
            if row == 0:
                bits.append(str(year))
            if col == 0:
                bits.append(scenario_corner_label(scenario))
            draw_map_cell(
                fig,
                gs[row, col],
                plt,
                layers,
                part,
                year,
                value_col,
                cmap,
                norm,
                "  ".join(bits) if bits else None,
            )


def _all_scenario_canvas(plt):
    fig = plt.figure(figsize=(11.0, 13.6))
    gs = fig.add_gridspec(
        6,
        3,
        height_ratios=[1, 1, 1, 1, 1, 0.045],
        left=0.02,
        right=0.99,
        top=0.975,
        bottom=0.035,
        hspace=0.08,
        wspace=0.03,
    )
    return fig, gs


def fig03_all_scenarios(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    frame = load_map_frame(paths, None)
    layers = tract_layers(paths)
    norm = Normalize(vmin=0.0, vmax=100.0)
    fig, gs = _all_scenario_canvas(plt)
    draw_scenario_grid(fig, gs, plt, layers, frame, "penetration_percent", CMAP_ADOPTION_RATE, norm)
    cax = fig.add_subplot(gs[5, :])
    sm = plt.cm.ScalarMappable(cmap=CMAP_ADOPTION_RATE, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    style_horizontal_colorbar(cbar, "Percent of light-duty vehicles", [0, 20, 40, 60, 80, 100])
    save_named(
        fig,
        plt,
        dirs,
        "03_penetration_maps_all_scenarios",
        frame[["tract_id", "scenario", "year", "penetration_percent"]],
        dpi,
    )
    plt.close(fig)


def fig04_all_scenarios(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    frame = load_map_frame(paths, None)
    layers = tract_layers(paths)
    norm, label, ticks = count_norm(frame["EV_count"].to_numpy(dtype=float))
    fig, gs = _all_scenario_canvas(plt)
    draw_scenario_grid(fig, gs, plt, layers, frame, "EV_count", CMAP_ADOPTION_COUNT, norm)
    cax = fig.add_subplot(gs[5, :])
    sm = plt.cm.ScalarMappable(cmap=CMAP_ADOPTION_COUNT, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    style_horizontal_colorbar(cbar, label, ticks)
    save_named(
        fig,
        plt,
        dirs,
        "04_ev_count_maps_all_scenarios",
        frame[["tract_id", "scenario", "year", "EV_count"]],
        dpi,
    )
    plt.close(fig)


def fig05_concentration(paths: Paths, params: pd.DataFrame, plt, dirs: dict[str, Path], dpi: int) -> None:
    annual = load_annual(paths, params)
    shares = top_decile_shares(annual)
    check_decile_against_table(shares, paths.analysis_tables / "penetration_dispersion.parquet")
    fig, axes = plt.subplots(1, 2, figsize=(7.45, 3.65), sharex=True)
    for scenario, g in shares.groupby("scenario"):
        g = g.sort_values("year")
        color = scenario_color(float(scenario))
        width = 2.4 if np.isclose(scenario, REFERENCE_S) else 1.35
        z = 3 if np.isclose(scenario, REFERENCE_S) else 2
        marker = scenario_marker(float(scenario))
        kw = {"color": color, "lw": width, "zorder": z, "marker": marker, "ms": 4.0, "markevery": 5}
        axes[0].plot(g["year"], g["ev_share_percent"], label=scenario_corner_label(float(scenario)), **kw)
        axes[1].plot(g["year"], g["stock_share_percent"], **kw)
    axes[0].set_ylabel("Percent of national EVs")
    axes[1].set_ylabel("Percent of vehicle stock")
    ev_hi = float(shares["ev_share_percent"].max())
    axes[0].set_ylim(0, max(40.0, np.ceil((ev_hi + 1.0) / 5.0) * 5.0))
    stock = shares["stock_share_percent"]
    stock_pad = max(0.8, 0.35 * float(stock.max() - stock.min()))
    axes[1].set_ylim(float(stock.min()) - stock_pad, float(stock.max()) + stock_pad)
    for ax, letter in zip(axes, ("a", "b")):
        ax.set_xlabel("Year")
        ax.set_xlim(2024.5, 2050.5)
        ax.set_xticks([2025, 2030, 2035, 2040, 2045, 2050])
        finish_axes(ax, grid="y")
        panel_letter(ax, letter, x=-0.08, y=1.04)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.02), ncol=5, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    save_named(fig, plt, dirs, "05_concentration_top_decile", shares, dpi)


def state_rollups(paths: Paths, scenario: float | None) -> pd.DataFrame:
    frame = pd.read_parquet(
        paths.out_adoption / "tract_adoption_forecast.parquet",
        columns=["scenario", "year", "state_id", "EV_count", "V_i_y"],
        filters=[("year", "=", 2050)],
    )
    if scenario is not None:
        frame = frame[np.isclose(frame["scenario"], float(scenario))]
    frame["state_id"] = as_geoid(frame["state_id"], 2)
    missing = sorted(set(frame["state_id"]) - set(POSTAL))
    if missing:
        raise SystemExit(f"No postal abbreviation for state FIPS {missing}")
    grouped = frame.groupby(["scenario", "state_id"], as_index=False).agg(
        EV_count=("EV_count", "sum"),
        vehicle_stock=("V_i_y", "sum"),
    )
    grouped = grouped[grouped["vehicle_stock"] > 0].copy()
    grouped["postal"] = grouped["state_id"].map(POSTAL)
    grouped["penetration_percent"] = 100.0 * grouped["EV_count"] / grouped["vehicle_stock"]
    grouped["ev_millions"] = grouped["EV_count"] / 1e6
    return grouped


def draw_state_bars(plt, grouped: pd.DataFrame, color: str, top_n: int | None) -> tuple:
    by_rate = grouped.sort_values("penetration_percent", ascending=False)
    by_count = grouped.sort_values("ev_millions", ascending=False)
    if top_n is not None:
        by_rate = by_rate.head(top_n)
        by_count = by_count.head(top_n)
    by_rate = by_rate.sort_values("penetration_percent", ascending=True)
    by_count = by_count.sort_values("ev_millions", ascending=True)
    height = 3.15 if top_n else 10.4
    fig, axes = plt.subplots(1, 2, figsize=(7.6, height))
    axes[0].barh(by_rate["postal"], by_rate["penetration_percent"], color=color, height=0.72, zorder=2)
    axes[1].barh(by_count["postal"], by_count["ev_millions"], color=color, height=0.72, zorder=2)
    axes[0].set_xlabel("Stock-weighted penetration (percent)")
    axes[1].set_xlabel("EVs (millions)")
    for ax, letter in zip(axes, ("a", "b")):
        finish_axes(ax)
        ax.grid(True, axis="x", color="#ececec", lw=0.5, zorder=0)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", labelsize=8 if top_n else 7, width=0.6, pad=1)
        ax.set_xlim(left=0)
        ax.margins(y=0.02 if top_n else 0.008)
        panel_letter(ax, letter, x=0.0, y=1.02)
    fig.tight_layout()
    plotted = pd.concat(
        [
            by_rate.assign(panel="penetration"),
            by_count.assign(panel="count"),
        ],
        ignore_index=True,
    )
    return fig, plotted


def fig06_states(paths: Paths, plt, dirs: dict[str, Path], dpi: int, scenario: float | None = None) -> None:
    grouped = state_rollups(paths, scenario)
    for value in selected_scenarios(scenario):
        part = grouped[np.isclose(grouped["scenario"], value)].copy()
        if part.empty:
            raise SystemExit(f"No state rows for scenario {value}")
        color = scenario_color(float(value))
        slug = scenario_slug(value)
        for top_n, suffix in ((None, ""), (10, "_top10")):
            fig, plotted = draw_state_bars(plt, part, color, top_n)
            save_named(fig, plt, dirs, f"06_state_penetration_and_counts_{slug}{suffix}", plotted, dpi)
            plt.close(fig)


def fig07_milestone_map(paths: Paths, params: pd.DataFrame, plt, dirs: dict[str, Path], dpi: int) -> None:
    ref = params[np.isclose(params["scenario"], REFERENCE_S)].copy()
    solved = milestone_year(
        ref["K_i_S"].to_numpy(dtype=float),
        ref["gamma_i_S"].to_numpy(dtype=float),
        0.25,
        ref["y_half"].to_numpy(dtype=float),
        horizon=2050.0,
    )
    ref["crossing_year"] = solved
    ref["reached_by_2050"] = np.isfinite(solved)
    ref["class_code"] = year_class(solved)
    ref["class_label"] = [CLASS_LABELS[int(c)] for c in ref["class_code"]]
    layers = tract_layers(paths)
    colors = class_colors(plt)
    cmap = ListedColormap(colors)
    norm = BoundaryNorm(np.arange(-0.5, 6.5, 1.0), cmap.N)
    fig = plt.figure(figsize=(11.0, 5.15))
    gs = fig.add_gridspec(
        2,
        2,
        height_ratios=[1.0, 0.10],
        width_ratios=[1.48, 0.86],
        left=0.04,
        right=0.98,
        top=0.90,
        bottom=0.10,
        hspace=0.18,
        wspace=0.16,
    )
    show_ak = layer_has_region(layers, AK_FIPS) and region_has_values(layers, ref, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS) and region_has_values(layers, ref, HI_FIPS)
    axes = add_usa_panel(
        fig,
        gs[0, 0],
        plt,
        alaska=show_ak,
        hawaii=show_hi,
        ak_box=[0.0, 0.0, 0.30, 0.30],
        hi_box=[0.32, 0.02, 0.20, 0.16],
        inset_fontsize=7,
        labels_inside=True,
    )
    draw_usa_choropleth(
        axes,
        layers,
        ref,
        "class_code",
        cmap,
        norm,
        show_ak=show_ak,
        show_hi=show_hi,
        value_agg="first",
        outline_width=0.4,
        rasterized=False,
    )
    axes[0].text(
        0.0,
        1.02,
        "(a)",
        transform=axes[0].transAxes,
        ha="left",
        va="bottom",
        fontsize=11,
        fontweight="bold",
        clip_on=False,
    )
    cax = fig.add_subplot(gs[1, 0])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    cbar.set_ticks(range(6))
    cbar.set_ticklabels(list(CLASS_LABELS))
    finish_colorbar(cbar, label="Year reaching 25 percent")
    cbar.ax.tick_params(labelsize=7)

    ax = fig.add_subplot(gs[0, 1])
    reached = ref.loc[ref["reached_by_2050"], "crossing_year"].to_numpy(dtype=float)
    bins = np.arange(np.floor(reached.min()) - 0.5, 2050.5 + 1.0, 1.0)
    ax.hist(reached, bins=bins, color=scenario_color(REFERENCE_S), label="Reached by 2050")
    n_never = int((~ref["reached_by_2050"]).sum())
    never_x = 2058.0
    ax.bar([never_x], [n_never], width=1.4, color=NEVER_COLOR, label="Not by 2050")
    ax.annotate(
        f"{n_never:,}",
        xy=(never_x, n_never),
        xytext=(0, 5),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontsize=7,
        color=NEVER_COLOR,
        clip_on=False,
    )
    ax.set_xlabel("Year")
    ax.set_ylabel("Tracts")
    ax.set_xlim(2022.5, 2062.0)
    ax.set_xticks([2025, 2030, 2035, 2040, 2045, 2050, never_x])
    ax.set_xticklabels(["2025", "2030", "2035", "2040", "2045", "2050", "Not by\n2050"])
    finish_axes(ax, grid="y")
    ax.tick_params(axis="x", labelsize=7, pad=2)
    panel_letter(ax, "b", x=-0.12, y=1.02)
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    plotted = ref[["tract_id", "crossing_year", "reached_by_2050", "class_code", "class_label"]]
    save_named(fig, plt, dirs, "07_milestone_year_map_s60", plotted, dpi)


def fig08_milestone_shares(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    summary = pd.read_parquet(paths.analysis_tables / "milestone_crossing.parquet")
    thresholds = tuple(sorted(float(t) for t in summary["threshold"].unique()))
    if tuple(np.round(thresholds, 2)) != tuple(np.round(MILESTONE_THRESHOLDS, 2)):
        raise SystemExit(f"Unexpected milestone thresholds {thresholds}")
    fig = plt.figure(figsize=(7.45, 5.85))
    gs = fig.add_gridspec(2, 3, height_ratios=[1.35, 1.0], hspace=0.38, wspace=0.28, left=0.08, right=0.98, top=0.86, bottom=0.10)
    letters = ("a", "b", "c")
    for i, threshold in enumerate(MILESTONE_THRESHOLDS):
        ax = fig.add_subplot(gs[0, i])
        part = summary[np.isclose(summary["threshold"], threshold)]
        for scenario, g in part.groupby("scenario"):
            g = g.sort_values("year")
            ax.plot(
                g["year"],
                100.0 * g["share_of_tracts"],
                color=scenario_color(float(scenario)),
                lw=1.7,
                marker=scenario_marker(float(scenario)),
                ms=4.0,
                label=scenario_corner_label(float(scenario)),
            )
        ax.set_ylim(-3, 108)
        ax.set_yticks([0, 20, 40, 60, 80, 100])
        ax.set_xticks(sorted(int(y) for y in part["year"].unique()))
        ax.tick_params(axis="x", labelrotation=0, labelsize=7)
        if i == 0:
            ax.set_ylabel("Percent of tracts")
        ax.set_xlabel("Year")
        finish_axes(ax, grid="y")
        ax.text(
            0.0,
            1.04,
            f"({letters[i]})  {int(round(100 * threshold))}%",
            transform=ax.transAxes,
            ha="left",
            va="bottom",
            fontsize=11,
            fontweight="bold",
            clip_on=False,
        )
    ax = fig.add_subplot(gs[1, :])
    never = summary.drop_duplicates(["scenario", "threshold"]).copy()
    x = np.arange(len(MILESTONE_THRESHOLDS))
    width = 0.14
    scenarios = sorted(float(s) for s in never["scenario"].unique())
    for j, scenario in enumerate(scenarios):
        heights = []
        for threshold in MILESTONE_THRESHOLDS:
            row = never[np.isclose(never["scenario"], scenario) & np.isclose(never["threshold"], threshold)]
            heights.append(100.0 * float(row["share_never_by_2050_tracts"].iloc[0]))
        ax.bar(
            x + (j - 2) * width,
            heights,
            width=width,
            color=scenario_color(scenario),
            zorder=2,
        )
    ax.set_xticks(x, [f"{int(round(100 * t))}%" for t in MILESTONE_THRESHOLDS])
    ax.set_ylabel("Percent of tracts not reaching\nthe threshold by 2050")
    ax.set_xlabel("Threshold")
    finish_axes(ax, grid="y")
    panel_letter(ax, "d", x=-0.06, y=1.04)
    handles, labels = fig.axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.995), ncol=5, frameon=False, fontsize=8)
    plotted = summary[
        [
            "scenario",
            "threshold",
            "year",
            "share_of_tracts",
            "share_never_by_2050_tracts",
        ]
    ].copy()
    plotted["share_of_tracts_percent"] = 100.0 * plotted["share_of_tracts"]
    plotted["never_by_2050_percent"] = 100.0 * plotted["share_never_by_2050_tracts"]
    save_named(
        fig,
        plt,
        dirs,
        "08_milestone_shares",
        plotted[["scenario", "threshold", "year", "share_of_tracts_percent", "never_by_2050_percent"]],
        dpi,
    )


def fig09_eap_quintiles(params: pd.DataFrame, paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    ref = params[np.isclose(params["scenario"], REFERENCE_S)][["tract_id", "R_i", "y_half"]].drop_duplicates("tract_id")
    universe = params.drop_duplicates("tract_id")[["tract_id", "R_i"]]
    ref = ref.drop(columns=["R_i"]).merge(universe, on="tract_id", how="left")
    ref["quintile"] = pd.qcut(ref["R_i"], 5, labels=[1, 2, 3, 4, 5]).astype(int)
    pen = pd.read_parquet(
        paths.out_adoption / "tract_adoption_forecast.parquet",
        columns=["tract_id", "scenario", "year", "penetration"],
        filters=[("scenario", "=", REFERENCE_S), ("year", "=", 2050)],
    )
    pen["tract_id"] = as_geoid(pen["tract_id"], 11)
    ref = ref.merge(pen[["tract_id", "penetration"]], on="tract_id", how="left")
    rows = []
    for quintile, g in ref.groupby("quintile"):
        y = g["y_half"].to_numpy(dtype=float)
        p = 100.0 * g["penetration"].to_numpy(dtype=float)
        yq = np.nanpercentile(y, [10, 25, 50, 75, 90])
        pq = np.nanpercentile(p, [10, 25, 50, 75, 90])
        rows.append(
            {
                "quintile": int(quintile),
                "n_tracts": int(len(g)),
                "y_half_p10": float(yq[0]),
                "y_half_p25": float(yq[1]),
                "y_half_p50": float(yq[2]),
                "y_half_p75": float(yq[3]),
                "y_half_p90": float(yq[4]),
                "penetration_2050_p10": float(pq[0]),
                "penetration_2050_p25": float(pq[1]),
                "penetration_2050_p50": float(pq[2]),
                "penetration_2050_p75": float(pq[3]),
                "penetration_2050_p90": float(pq[4]),
            }
        )
    stats = pd.DataFrame(rows).sort_values("quintile")
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.85))
    color = scenario_color(REFERENCE_S)
    specs = (
        ("y_half_p10", "y_half_p25", "y_half_p50", "y_half_p75", "y_half_p90", "Fitted midpoint year"),
        (
            "penetration_2050_p10",
            "penetration_2050_p25",
            "penetration_2050_p50",
            "penetration_2050_p75",
            "penetration_2050_p90",
            "2050 penetration (percent)",
        ),
    )
    x = stats["quintile"].to_numpy()
    for ax, spec, letter in zip(axes, specs, ("a", "b")):
        p10, p25, p50, p75, p90, ylabel = spec
        ax.vlines(x, stats[p10], stats[p90], color="#bdbdbd", lw=3.0, zorder=2)
        ax.vlines(x, stats[p25], stats[p75], color=color, lw=7.0, zorder=3)
        ax.scatter(x, stats[p50], color="black", s=22, zorder=4)
        ax.set_xticks([1, 2, 3, 4, 5])
        ax.set_xlabel("EV adoption potential quintile\n(1 = lowest)")
        ax.set_ylabel(ylabel)
        finish_axes(ax, grid="y")
        panel_letter(ax, letter, x=-0.08, y=1.03)
    handles = [
        Line2D([0], [0], color="#bdbdbd", lw=3, label="10th–90th percentile"),
        Line2D([0], [0], color=color, lw=7, label="Interquartile range"),
        Line2D([0], [0], color="black", marker="o", lw=0, ms=5, label="Median"),
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.04), ncol=3, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    save_named(fig, plt, dirs, "09_eap_quintile_timing_and_level", stats, dpi)


def _ecdf(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    kept = np.sort(values[np.isfinite(values)])
    if kept.size == 0:
        return np.array([]), np.array([])
    share = np.arange(1, kept.size + 1) / kept.size
    return kept, share


def _draw_cdf_panel(ax, frame: pd.DataFrame, year: int, column: str, scale: str) -> None:
    part = frame[frame["year"] == year]
    for scenario, g in part.groupby("scenario"):
        x, y = _ecdf(g[column].to_numpy(dtype=float))
        if scale == "log":
            positive = x > 0
            x, y = x[positive], y[positive]
        ax.plot(x, 100.0 * y, color=scenario_color(float(scenario)), lw=1.6, label=scenario_corner_label(float(scenario)))
    ax.set_xlabel("Penetration (percent)" if column == "penetration_percent" else "EVs per tract")
    ax.set_ylabel("Cumulative share of tracts (percent)")
    ax.set_ylim(0, 100)
    if scale == "log":
        ax.set_xscale("log")
    finish_axes(ax, grid="y")


def fig10_cdf_penetration(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    frame = pd.read_parquet(
        paths.out_adoption / "tract_adoption_forecast.parquet",
        columns=["scenario", "year", "penetration"],
        filters=[("year", "in", [2030, 2050])],
    )
    frame["penetration_percent"] = 100.0 * frame["penetration"]
    fig, axes = plt.subplots(1, 2, figsize=(7.45, 3.55), sharey=True)
    for ax, year, letter in zip(axes, (2030, 2050), ("a", "b")):
        _draw_cdf_panel(ax, frame, year, "penetration_percent", "linear")
        panel_letter(ax, letter, x=0.0, y=1.03)
        ax.text(0.10, 1.03, str(year), transform=ax.transAxes, ha="left", va="bottom", fontsize=11)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.02), ncol=5, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    save_named(fig, plt, dirs, "10_cdf_tract_penetration", frame[["scenario", "year", "penetration_percent"]], dpi)


def fig11_cdf_counts(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    frame = pd.read_parquet(
        paths.out_adoption / "tract_adoption_forecast.parquet",
        columns=["scenario", "year", "EV_count"],
        filters=[("year", "in", [2030, 2050])],
    )
    fig, axes = plt.subplots(1, 2, figsize=(7.45, 3.55), sharey=True)
    for ax, year, letter in zip(axes, (2030, 2050), ("a", "b")):
        _draw_cdf_panel(ax, frame, year, "EV_count", "log")
        panel_letter(ax, letter, x=0.0, y=1.03)
        ax.text(0.10, 1.03, str(year), transform=ax.transAxes, ha="left", va="bottom", fontsize=11)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.02), ncol=5, frameon=False, fontsize=8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    save_named(fig, plt, dirs, "11_cdf_tract_ev_counts", frame, dpi)


def _paint_violins(ax, groups: list[np.ndarray], colors: list[str], span_floor: float) -> None:
    positions = list(range(1, len(groups) + 1))
    for position, values, color in zip(positions, groups, colors):
        values = np.asarray(values, dtype=float)
        lo, hi = float(np.min(values)), float(np.max(values))
        if hi - lo < span_floor:
            ax.scatter([position], [float(np.median(values))], s=22, color=color, zorder=3)
        else:
            grid = np.linspace(lo, hi, 256)
            try:
                density = gaussian_kde(values)(grid)
            except np.linalg.LinAlgError:
                ax.scatter([position], [float(np.median(values))], s=22, color=color, zorder=3)
                density = None
            if density is not None:
                half = density / density.max() * 0.36
                ax.fill_betweenx(grid, position - half, position + half, facecolor=color, edgecolor="none", alpha=0.9, zorder=2)
        q1, median, q3 = np.percentile(values, [25, 50, 75])
        ax.vlines(position, q1, q3, color="#1a1a1a", lw=1.8, zorder=4)
        ax.scatter([position], [median], s=14, color="black", zorder=5)
    ax.set_xticks(positions)
    ax.set_xticklabels([scenario_corner_label(s).replace("S = ", "") for s in selected_scenarios(None)])
    ax.set_xlim(0.4, len(groups) + 0.6)
    ax.set_xlabel("Scenario")


def fig12_penetration_violins(paths: Paths, plt, dirs: dict[str, Path], dpi: int) -> None:
    frame = pd.read_parquet(
        paths.out_adoption / "tract_adoption_forecast.parquet",
        columns=["scenario", "year", "penetration"],
        filters=[("year", "in", list(MAP_YEARS))],
    )
    frame["penetration_percent"] = 100.0 * frame["penetration"]
    colors = [scenario_color(s) for s in selected_scenarios(None)]
    fig, axes = plt.subplots(1, 3, figsize=(11.0, 3.7), sharey=True)
    summaries = []
    for ax, year, letter in zip(axes, MAP_YEARS, ("a", "b", "c")):
        groups = []
        for scenario in selected_scenarios(None):
            values = frame.loc[
                np.isclose(frame["scenario"], scenario) & (frame["year"] == year),
                "penetration_percent",
            ].to_numpy(dtype=float)
            values = values[np.isfinite(values)]
            groups.append(values)
            q1, median, q3 = np.percentile(values, [25, 50, 75])
            summaries.append(
                {
                    "year": int(year),
                    "scenario": float(scenario),
                    "n": int(values.size),
                    "p25": float(q1),
                    "p50": float(median),
                    "p75": float(q3),
                }
            )
        _paint_violins(ax, groups, colors, span_floor=0.4)
        ax.set_ylim(0, 103)
        finish_axes(ax, grid="y")
        panel_letter(ax, letter, x=0.0, y=1.02)
        ax.text(0.10, 1.02, str(year), transform=ax.transAxes, ha="left", va="bottom", fontsize=11)
    axes[0].set_ylabel("Tract penetration (percent)")
    fig.tight_layout()
    save_named(fig, plt, dirs, "12_violin_tract_penetration", pd.DataFrame(summaries), dpi)


def fig13_midpoint_violins(params: pd.DataFrame, plt, dirs: dict[str, Path], dpi: int) -> None:
    colors = [scenario_color(s) for s in selected_scenarios(None)]
    groups = []
    summaries = []
    for scenario in selected_scenarios(None):
        values = params.loc[np.isclose(params["scenario"], scenario), "y_half"].to_numpy(dtype=float)
        values = values[np.isfinite(values)]
        groups.append(values)
        q1, median, q3 = np.percentile(values, [25, 50, 75])
        summaries.append(
            {
                "scenario": float(scenario),
                "n": int(values.size),
                "p25": float(q1),
                "p50": float(median),
                "p75": float(q3),
            }
        )
    fig, ax = plt.subplots(figsize=(6.4, 3.7))
    _paint_violins(ax, groups, colors, span_floor=0.05)
    low = min(float(np.min(g)) for g in groups)
    high = max(float(np.max(g)) for g in groups)
    pad = max(0.4, 0.08 * (high - low))
    ax.set_ylim(low - pad, high + pad)
    ax.set_ylabel("Fitted midpoint year")
    finish_axes(ax, grid="y")
    fig.tight_layout()
    save_named(fig, plt, dirs, "13_violin_midpoint_year", pd.DataFrame(summaries), dpi)


def write_index(paths: Paths, dirs: dict[str, Path]) -> None:
    summary = pd.read_parquet(paths.analysis_tables / "calibration_summary.parquet")
    parent = summary[(summary["series"] == "measured_parent") & (summary["group"] != "all")]
    bits = []
    for group, g in parent.groupby("group"):
        lo = float(g["normalized_error"].min())
        hi = float(g["normalized_error"].max())
        bits.append(f"{PARENT_LABEL.get(str(group), str(group)).lower()} {lo:.2f}–{hi:.2f}")
    span = "; ".join(bits)
    text = f"""# Results section figures

EAP-rate logistic with a free midpoint. Every panel is drawn from `data/outputs/adoption/tract_adoption_forecast.parquet` (and the historical file for the parent comparison) or from `analysis/tables/` built from that forecast. Not from `analysis/curves/free_rate/` and not from the locked-midpoint archive.

Scenario colors match `evload.figures.style.SCENARIO_COLOR`. Reference maps and the state chart use S = 0.60. National, concentration, and milestone charts use S = 0.20, 0.40, 0.60, 0.80, and 1.00.

PNG is 600 dpi. PDF and SVG are vector (tract polygons are not rasterized). Plotted-value parquets have no polygon geometries. Census tract maps use 2021 cartographic boundaries at 1:500,000, Albers equal-area CONUS, with Alaska and Hawaii insets. That layer does not include Puerto Rico. Puerto Rico tracts in the forecast have zero vehicle stock, so they are omitted from the state chart as well.

| File | What it shows | Source | Scenario | Years |
| --- | --- | --- | --- | --- |
| `01_historical_parent_fit` | Observed versus fitted parent EV counts, and the cumulative distribution of signed percent error. Points are parents that reported registrations, after tract fitted counts are summed to that parent. Both panels use parents with a positive observed count, which is required for a percent error and for the log axes. | `analysis/tables/calibration_parent_errors.parquet` | S = 0.60 | 2010–2024 |
| `02_national_trajectories` | National EV stock and annual net additions. Additions start in 2026; 2025 is the stock-path splice and is left blank. | `analysis/tables/national_trajectories.parquet` | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2025–2050 |
| `03_penetration_maps_s20` through `s100` | Tract penetration with no state, county, or tract borders. Alaska and Hawaii insets show the full projected extent. One shared 0–100 percent scale. | `data/outputs/adoption/tract_adoption_forecast.parquet` | one file per S | 2030, 2040, 2050 |
| `03_penetration_maps_all_scenarios` | The five penetration maps on one page. Rows are scenarios. Columns are 2030, 2040, and 2050. One shared 0–100 percent scale. | `data/outputs/adoption/tract_adoption_forecast.parquet` | all five S | 2030, 2040, 2050 |
| `04_ev_count_maps_s20` through `s100` | Tract EV counts, same borderless maps. One color scale shared across every scenario and the three years. | `data/outputs/adoption/tract_adoption_forecast.parquet` | one file per S | 2030, 2040, 2050 |
| `04_ev_count_maps_all_scenarios` | The five count maps on one page. Rows are scenarios. Columns are 2030, 2040, and 2050. Same shared count scale as the separate count maps. | `data/outputs/adoption/tract_adoption_forecast.parquet` | all five S | 2030, 2040, 2050 |
| `05_concentration_top_decile` | Share of national EVs, and share of vehicle stock, held by the top 10 percent of tracts ranked by penetration each year. S = 0.60 is the heavier line. Panel (b) is scaled to the stock-share range so the five scenarios remain separable. The annual path is `tract_adoption_annual.parquet`, evaluated from the stored logistic parameters. Overlapping years match `analysis/tables/penetration_dispersion.parquet`. | `data/outputs/adoption/tract_adoption_annual.parquet` | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2025–2050 |
| `06_state_penetration_and_counts_s20` through `s100` | All states plus DC in 2050. Each panel is sorted by its own metric. Puerto Rico has zero vehicle stock and is omitted. | `data/outputs/adoption/tract_adoption_forecast.parquet` | one file per S | 2050 |
| `06_state_penetration_and_counts_s20_top10` through `s100_top10` | The ten highest states on each panel. Penetration rank and count rank are chosen separately. | `data/outputs/adoption/tract_adoption_forecast.parquet` | one file per S | 2050 |
| `07_milestone_year_map_s60` | Calendar year each tract reaches 25 percent penetration, from year = y_half − ln(K/0.25 − 1) / gamma. Tracts that never reach 25 percent by 2050 are a separate class on the map and a separate bar on the histogram. | `data/outputs/adoption/tract_adoption_forecast.parquet` | S = 0.60 | solved year, horizon 2050 |
| `08_milestone_shares` | Percent of tracts that have reached 10, 25, and 50 percent penetration by each reported year, and the percent that have not reached each threshold by 2050. Vehicle-stock shares are in `analysis/tables/milestone_crossing.parquet` and are not drawn. | `analysis/tables/milestone_crossing.parquet` | S = 0.20, 0.40, 0.60, 0.80, 1.00 | 2030, 2035, 2040, 2045, 2050 |
| `09_eap_quintile_timing_and_level` | Fitted midpoint year and 2050 penetration by quintile of R_i. Quintile edges are computed once on the tract universe. This is the fitted surface, not a causal income effect. | `data/outputs/adoption/tract_adoption_forecast.parquet` | S = 0.60 | midpoint; 2050 |
| `10_cdf_tract_penetration` | Continuous empirical CDF of tract penetration in 2030 and 2050. | `data/outputs/adoption/tract_adoption_forecast.parquet` | all five S | 2030, 2050 |
| `11_cdf_tract_ev_counts` | Continuous empirical CDF of tract EV counts in 2030 and 2050. Count axis is logarithmic. | `data/outputs/adoption/tract_adoption_forecast.parquet` | all five S | 2030, 2050 |
| `12_violin_tract_penetration` | Distribution of tract penetration. One panel per year, one violin per scenario. The white bar is the interquartile range and the point is the median. | `data/outputs/adoption/tract_adoption_forecast.parquet` | all five S | 2030, 2040, 2050 |
| `13_violin_midpoint_year` | Distribution of the fitted midpoint year. The rate is held at the EAP rate, so the midpoint is the parameter that moves. | `data/outputs/adoption/tract_adoption_forecast.parquet` | all five S | fitted midpoint |

Figure 01 is S = 0.60 only. Normalized parent error (mean absolute error divided by mean observed count) across S = 0.20–1.00 is {span}. The parent-type ordering is stable, so the five scenarios are not faceted on that figure.
"""
    (dirs["root"] / "README.md").write_text(text)


FIGURES = {
    "01": "fig01",
    "02": "fig02",
    "03": "fig03",
    "03all": "fig03all",
    "04": "fig04",
    "04all": "fig04all",
    "05": "fig05",
    "06": "fig06",
    "07": "fig07",
    "08": "fig08",
    "09": "fig09",
    "10": "fig10",
    "11": "fig11",
    "12": "fig12",
    "13": "fig13",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Plot Manuscript 1 results-section figures.")
    parser.add_argument("--only", nargs="*", default=None, help="Stems to draw, e.g. 01 02")
    parser.add_argument("--scenario", type=float, default=None)
    parser.add_argument("--dpi", type=int, default=600)
    parser.add_argument("--index", action="store_true")
    args = parser.parse_args()
    paths = Paths(ROOT)
    plt = maybe_mpl()
    plt.rcParams["agg.path.chunksize"] = 20000
    dirs = output_dirs(paths)
    params = load_parameters(paths.out_adoption / "tract_adoption_forecast.parquet")
    selected = list(FIGURES) if not args.only else [item if not item.isdigit() else item.zfill(2) for item in args.only]
    unknown = [item for item in selected if item not in FIGURES]
    if unknown:
        raise SystemExit(f"Unknown figure ids {unknown}")
    runners = {
        "01": lambda: fig01_parent_fit(paths, plt, dirs, args.dpi),
        "02": lambda: fig02_national(paths, plt, dirs, args.dpi),
        "03": lambda: fig03_penetration_maps(paths, plt, dirs, args.dpi, args.scenario),
        "03all": lambda: fig03_all_scenarios(paths, plt, dirs, args.dpi),
        "04": lambda: fig04_count_maps(paths, plt, dirs, args.dpi, args.scenario),
        "04all": lambda: fig04_all_scenarios(paths, plt, dirs, args.dpi),
        "05": lambda: fig05_concentration(paths, params, plt, dirs, args.dpi),
        "06": lambda: fig06_states(paths, plt, dirs, args.dpi, args.scenario),
        "07": lambda: fig07_milestone_map(paths, params, plt, dirs, args.dpi),
        "08": lambda: fig08_milestone_shares(paths, plt, dirs, args.dpi),
        "09": lambda: fig09_eap_quintiles(params, paths, plt, dirs, args.dpi),
        "10": lambda: fig10_cdf_penetration(paths, plt, dirs, args.dpi),
        "11": lambda: fig11_cdf_counts(paths, plt, dirs, args.dpi),
        "12": lambda: fig12_penetration_violins(paths, plt, dirs, args.dpi),
        "13": lambda: fig13_midpoint_violins(params, plt, dirs, args.dpi),
    }
    for key in selected:
        print(f"drawing {key}", flush=True)
        runners[key]()
    if args.index or not args.only:
        write_index(paths, dirs)
    print(dirs["root"], flush=True)


if __name__ == "__main__":
    main()
