"""Figures for the Manuscript 1 results package.

Figure numbers start at 50 so they stay clear of Manuscript 2's catalog.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap, LogNorm, Normalize, PowerNorm
from matplotlib.lines import Line2D

from evload.figures.geo import AK_FIPS, HI_FIPS, GeoBundle, add_usa_panel, draw_usa_choropleth, layer_has_region
from evload.figures.style import (
    CMAP_ADOPTION_COUNT,
    CMAP_ADOPTION_RATE,
    SCENARIO_COLOR,
    SCENARIO_LABELS,
    inspect_count_scale,
    finish_axes,
    finish_colorbar,
    legend_under,
    maybe_mpl,
    save_figure,
    save_plot_data,
)
from evload.paths import Paths

REFERENCE_S = 0.60
MAP_YEARS = (2030, 2040, 2050)


def _save(paths: Paths, fig, plt, name: str, table: pd.DataFrame) -> None:
    stem = paths.out_figures_images / name
    dpi = getattr(paths, "figure_dpi", None)
    pad = 0.04 if dpi else None
    save_figure(fig, stem, plt, pdf_dir=paths.out_figures_pdf, svg_dir=paths.out_figures_svg, dpi=dpi, pad_inches=pad)
    save_plot_data(table, stem, data_dir=paths.out_figures_data)


def _scenario_color(s: float) -> str:
    for key, color in SCENARIO_COLOR.items():
        if np.isclose(s, key):
            return color
    return "#333333"


def fig50_calibration(paths: Paths, tables: Path, plt, search_label: str | None = None) -> None:
    del search_label
    parent = pd.read_parquet(tables / "calibration_parent_errors.parquet")
    observed = parent[np.isclose(parent["scenario"], REFERENCE_S)].groupby("year", as_index=False)["EV_observed"].sum()
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.35))
    ax = axes[0]
    ax.plot(observed["year"], observed["EV_observed"] / 1e6, color="black", lw=2.0, label="Registrations")
    plotted = [observed.assign(series="observed")]
    for scenario, g in parent.groupby("scenario"):
        fitted = g.groupby("year", as_index=False)["EV_fitted"].sum()
        label = SCENARIO_LABELS.get(float(scenario), f"S{int(round(float(scenario) * 100))}")
        ax.plot(fitted["year"], fitted["EV_fitted"] / 1e6, color=_scenario_color(float(scenario)), lw=1.6, label=label)
        plotted.append(fitted.assign(scenario=float(scenario), series="fitted"))
    ax.set_xlabel("Year")
    ax.set_ylabel("EVs (millions)")
    ax.set_title("Registrations")
    finish_axes(ax, grid="both")
    legend_under(ax, ncol=3)

    s60 = parent[np.isclose(parent["scenario"], REFERENCE_S)].copy()
    s60 = s60[s60["EV_observed"] > 0]
    s60["relative_error"] = s60["error"] / s60["EV_observed"]
    ax = axes[1]
    bins = np.linspace(-1.0, 1.0, 41)
    outside = float((s60["relative_error"].abs() > 1).mean())
    for ptype, g in s60.groupby("parent_type"):
        ax.hist(
            g["relative_error"],
            bins=bins,
            range=(-1.0, 1.0),
            histtype="step",
            lw=1.6,
            label=str(ptype),
            density=True,
        )
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Relative error")
    ax.set_ylabel("Density")
    ax.set_title(f"S60 parent error, {outside:.0%} beyond ±100%")
    finish_axes(ax)
    legend_under(ax, ncol=3)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.90, bottom=0.24, wspace=0.28)
    _save(paths, fig, plt, "figure_50_calibration", pd.concat(plotted, ignore_index=True))


def fig51_trajectories(paths: Paths, tables: Path, plt, search_label: str | None = None) -> None:
    del search_label
    national = pd.read_parquet(tables / "national_trajectories.parquet").sort_values(["scenario", "year"])
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.35))
    for scenario, g in national.groupby("scenario"):
        color = _scenario_color(float(scenario))
        label = SCENARIO_LABELS.get(float(scenario), g["scenario_label"].iloc[0])
        axes[0].plot(g["year"], g["EV_count"] / 1e6, color=color, lw=1.8, label=label)
        axes[1].plot(g["year"], g["annual_net_additions"] / 1e6, color=color, lw=1.8, label=label)
    axes[0].set_ylabel("EVs (millions)")
    axes[0].set_title("EV population")
    axes[1].set_ylabel("Added EVs (millions)")
    axes[1].set_title("Net additions")
    for ax in axes:
        ax.set_xlabel("Year")
        finish_axes(ax, grid="both")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, 0.01), fontsize=8)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.90, bottom=0.20, wspace=0.24)
    _save(paths, fig, plt, "figure_51_national_trajectories", national)


def _choropleth_row(
    paths: Paths,
    plt,
    layers,
    table: pd.DataFrame,
    value_col: str,
    cmap: str,
    norm,
    label: str,
    name: str,
) -> None:
    fig = plt.figure(figsize=(13.4, 4.45))
    gs = fig.add_gridspec(
        1,
        4,
        width_ratios=[1, 1, 1, 0.045],
        left=0.01,
        right=0.985,
        top=0.90,
        bottom=0.02,
        wspace=0.05,
    )
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)
    for i, year in enumerate(MAP_YEARS):
        axes = add_usa_panel(
            fig,
            gs[0, i],
            plt,
            alaska=show_ak,
            hawaii=show_hi,
            ak_box=[0.0, 0.0, 0.34, 0.32],
            hi_box=[0.36, 0.02, 0.24, 0.18],
        )
        sub = table[table["year"] == year]
        draw_usa_choropleth(
            axes,
            layers,
            sub,
            value_col,
            cmap,
            norm,
            show_ak=show_ak,
            show_hi=show_hi,
            value_agg="first",
            outline_width=0.55,
        )
        axes[0].set_title(str(year), fontsize=12, fontweight="bold", pad=2)
    cax = fig.add_subplot(gs[0, 3])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    finish_colorbar(fig.colorbar(sm, cax=cax), label=label)
    _save(paths, fig, plt, name, table)


def fig42_maps(paths: Paths, plt, search_label: str | None = None) -> None:
    del search_label
    annual = pd.read_parquet(paths.out_adoption / "tract_adoption_annual.parquet")
    s60 = annual[np.isclose(annual["scenario"], REFERENCE_S) & annual["year"].isin(MAP_YEARS)].copy()
    s60["tract_id"] = s60["tract_id"].astype(str).str.zfill(11)
    s60["penetration_pct"] = 100.0 * s60["penetration"]
    geo = GeoBundle(paths)
    layers = geo.tracts()
    _choropleth_row(
        paths,
        plt,
        layers,
        s60,
        "penetration_pct",
        CMAP_ADOPTION_RATE,
        Normalize(0, 100),
        "Penetration (%)",
        "figure_52_penetration_maps",
    )
    kind, vmin, count_max = inspect_count_scale(s60["EV_count"].to_numpy(dtype=float))
    count_norm = LogNorm(vmin=max(vmin, 1e-3), vmax=count_max) if kind == "log" else PowerNorm(gamma=0.5, vmin=0.0, vmax=count_max)
    _choropleth_row(
        paths,
        plt,
        layers,
        s60,
        "EV_count",
        CMAP_ADOPTION_COUNT,
        count_norm,
        "EV count",
        "figure_52b_ev_count_maps",
    )


def fig53_dispersion(paths: Paths, tables: Path, plt, search_label: str | None = None) -> None:
    del search_label
    flag_path = tables / "dispersion_figure_flag.json"
    flag = json.loads(flag_path.read_text()) if flag_path.exists() else {"keep_dispersion_figure": False}
    disp = pd.read_parquet(tables / "penetration_dispersion.parquet")
    if not flag.get("keep_dispersion_figure"):
        return
    use = disp[disp["year"].isin(MAP_YEARS)].copy()
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    years = list(MAP_YEARS)
    x = np.arange(len(years))
    s60 = use[np.isclose(use["scenario"], REFERENCE_S)].set_index("year")
    width = 0.35
    ax.bar(x - width / 2, [s60.loc[y, "top10_ev_share"] * 100 for y in years], width, label="Share of EVs", color="#25848E")
    ax.bar(x + width / 2, [s60.loc[y, "top10_vehicle_stock_share"] * 100 for y in years], width, label="Share of vehicle stock", color="#bdbdbd")
    ax.set_xticks(x, [str(y) for y in years])
    ax.set_xlabel("Year")
    ax.set_ylabel("Share (%)")
    ax.set_title("Top 10% of tracts")
    finish_axes(ax, grid="y")
    legend_under(ax, ncol=2)
    fig.subplots_adjust(left=0.12, right=0.98, top=0.90, bottom=0.22)
    _save(paths, fig, plt, "figure_53_penetration_dispersion", use)


def fig54_milestones(paths: Paths, tables: Path, plt, search_label: str | None = None) -> None:
    del search_label
    tracts = pd.read_parquet(tables / "milestone_tracts_S60.parquet")
    summary = pd.read_parquet(tables / "milestone_crossing.parquet")
    tracts = tracts.copy()
    tracts["tract_id"] = tracts["tract_id"].astype(str).str.zfill(11)
    map_value = tracts["crossing_year"].to_numpy(dtype=float)
    never = ~np.isfinite(map_value)
    map_value = np.where(never, 2051.5, map_value)
    tracts["map_year"] = map_value
    geo = GeoBundle(paths)
    layers = geo.tracts()
    fig = plt.figure(figsize=(13.2, 5.6))
    gs = fig.add_gridspec(1, 2, left=0.02, right=0.98, top=0.90, bottom=0.16, wspace=0.34, width_ratios=[1.35, 1])
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)
    axes = add_usa_panel(
        fig,
        gs[0, 0],
        plt,
        alaska=show_ak,
        hawaii=show_hi,
        ak_box=[0.0, 0.0, 0.32, 0.30],
        hi_box=[0.34, 0.02, 0.22, 0.16],
    )
    bounds = [2025, 2030, 2035, 2040, 2045, 2050, 2051, 2060]
    base = plt.colormaps["viridis"].resampled(6)
    colors = [base(i) for i in range(6)] + [(0.75, 0.75, 0.75, 1.0)]
    cmap = ListedColormap(colors)
    norm = BoundaryNorm(bounds, cmap.N)
    draw_usa_choropleth(
        axes,
        layers,
        tracts,
        "map_year",
        cmap,
        norm,
        show_ak=show_ak,
        show_hi=show_hi,
        value_agg="first",
        outline_width=0.55,
    )
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=axes[0], fraction=0.045, pad=0.04)
    cbar.set_ticks([2027.5, 2032.5, 2037.5, 2042.5, 2047.5, 2050.5, 2055.5])
    cbar.set_ticklabels(["2025–30", "2030–35", "2035–40", "2040–45", "2045–50", "2050", "Not by 2050"])
    cbar.ax.tick_params(labelsize=7, width=0.6)
    for tick_label in cbar.ax.get_yticklabels():
        tick_label.set_fontweight("bold")
    axes[0].set_title("Reaches 25%", fontsize=12, fontweight="bold", pad=2)

    ax = fig.add_subplot(gs[0, 1])
    reached = tracts.loc[~never, "crossing_year"].to_numpy(dtype=float)
    bins = np.arange(2024.5, 2051.5, 1.0)
    ax.hist(reached, bins=bins, color="#25848E", label="Reached by 2050")
    ax.bar([2052], [int(never.sum())], width=1.2, color="#bdbdbd", label="Not by 2050")
    ax.set_xlabel("Year")
    ax.set_ylabel("Tracts")
    ax.set_title("S60 tracts")
    finish_axes(ax)
    legend_under(ax, ncol=1)
    _save(paths, fig, plt, "figure_54_milestone_25", summary)


def fig55_income(paths: Paths, tables: Path, plt, search_label: str | None = None) -> None:
    del search_label
    q = pd.read_parquet(tables / "income_quintile_penetration.parquet")
    s60 = q[np.isclose(q["scenario"], REFERENCE_S) & q["year"].isin(MAP_YEARS)]
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 4.15), sharey=True)
    for ax, year in zip(axes, MAP_YEARS):
        g = s60[s60["year"] == year].sort_values("income_quintile")
        x = g["income_quintile"].to_numpy()
        ax.vlines(x, g["penetration_p10"] * 100, g["penetration_p90"] * 100, color="#bdbdbd", lw=4)
        ax.vlines(x, g["penetration_p25"] * 100, g["penetration_p75"] * 100, color="#25848E", lw=8)
        ax.scatter(x, g["penetration_p50"] * 100, color="black", s=22, zorder=3)
        ax.set_xticks(list(x))
        ax.set_xlabel("Income quintile")
        ax.set_title(str(year))
        finish_axes(ax)
    axes[0].set_ylabel("Penetration (%)")
    finish_axes(axes[0])
    handles = [
        Line2D([0], [0], color="#bdbdbd", lw=4, label="10th–90th"),
        Line2D([0], [0], color="#25848E", lw=8, label="25th–75th"),
        Line2D([0], [0], color="black", marker="o", lw=0, ms=5, label="Median"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.01), fontsize=8)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.90, bottom=0.20, wspace=0.12)
    _save(paths, fig, plt, "figure_55_income_quintiles", s60)


def write_adoption_result_figures(paths: Paths, tables: Path, search_label: str | None = None) -> None:
    plt = maybe_mpl()
    fig50_calibration(paths, tables, plt, search_label=search_label)
    fig51_trajectories(paths, tables, plt, search_label=search_label)
    fig42_maps(paths, plt, search_label=search_label)
    fig53_dispersion(paths, tables, plt, search_label=search_label)
    fig54_milestones(paths, tables, plt, search_label=search_label)
    fig55_income(paths, tables, plt, search_label=search_label)
    readme = paths.out_figures / "README.md"
    section = """

## Manuscript 1 results package

Figures 50–55 are the adoption results package. Numbers through 41 stay with the earlier catalog, including Manuscript 2.

| Figure | File | Content |
|---|---|---|
| 50 | figure_50_calibration | Historical parent registrations and S20–S100 fitted totals; S60 parent error distribution |
| 51 | figure_51_national_trajectories | Annual EV population and net additions, 2025–2050 |
| 52 | figure_52_penetration_maps | S60 tract penetration in 2030, 2040, and 2050, one color scale |
| 52b | figure_52b_ev_count_maps | S60 tract EV counts in 2030, 2040, and 2050, one color scale |
| 53 | figure_53_penetration_dispersion | Written when the S60 2050 top-decile EV share and stock share differ by more than 2 percentage points |
| 54 | figure_54_milestone_25 | Year each tract reaches 25% penetration at S60, with tracts that never do so by 2050 |
| 55 | figure_55_income_quintiles | S60 penetration percentiles by income-index quintile |

The historical panel compares fitted curves with registrations. It is not evidence about 2050. S is the saturation target for K, not realized 2050 penetration.
"""
    existing = readme.read_text() if readme.exists() else ""
    if "figure_50_calibration" not in existing:
        readme.write_text(existing.rstrip() + section)
