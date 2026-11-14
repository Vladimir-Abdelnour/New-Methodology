"""Manuscript heatmap of FERC-714 summer maximum-demand hour by local time zone."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from evload.analysis.manuscript.ferc714_peak_hour import (
    ROW_ORDER,
    heatmap_tables,
    load_continental_peaks,
)
from evload.figures.publication import _meta, _save_figure, _stem
from evload.figures.style import CMAP_PEAK, save_plot_data
from evload.metrics.peak_window import peak_window_hours
from evload.paths import Paths

PAGE_W = 7.2


def share_matrix(cells: pd.DataFrame) -> np.ndarray:
    grid = np.zeros((len(ROW_ORDER), 24), dtype=float)
    for i, region in enumerate(ROW_ORDER):
        g = cells[cells["region"] == region].sort_values("peak_hour_local")
        grid[i, :] = g["share"].to_numpy(dtype=float)
    return grid


def fig36_ferc714_peak_hour_heatmap(paths: Paths, plt) -> dict:
    start_h, end_h = peak_window_hours(paths)
    lo, hi = int(start_h), int(end_h)
    peaks = load_continental_peaks(paths)
    cells, summary = heatmap_tables(peaks, start_hour=start_h, end_hour=end_h)
    grid = share_matrix(cells)
    all_row = summary[summary["region"] == "All Regions"].iloc[0]
    window_pct = float(all_row["pct_in_peak_window"])

    fig, ax = plt.subplots(figsize=(PAGE_W, 3.15))
    im = ax.imshow(
        grid,
        cmap=CMAP_PEAK,
        aspect="auto",
        vmin=0.0,
        vmax=float(np.nanmax(grid)),
        interpolation="nearest",
        origin="upper",
    )
    ax.set_yticks(range(len(ROW_ORDER)))
    ax.set_yticklabels(list(ROW_ORDER))
    ax.set_xticks([0, 4, 8, 12, 16, 20, 23])
    ax.set_xticklabels(["00:00", "04:00", "08:00", "12:00", "16:00", "20:00", "23:00"])
    ax.set_xlabel("Local hour of summer maximum demand")
    ax.set_xlim(-0.5, 23.5)
    ax.set_ylim(len(ROW_ORDER) - 0.5, -0.5)
    ax.axhline(3.5, color="#333333", lw=0.7, zorder=3)
    rect = Rectangle(
        (lo - 0.5, -0.5),
        hi - lo,
        len(ROW_ORDER),
        fill=False,
        edgecolor="#222222",
        linewidth=1.35,
        zorder=4,
    )
    ax.add_patch(rect)
    ax.text(
        (lo + hi) / 2 - 0.5,
        -0.92,
        f"{lo:02d}:00–{hi:02d}:00",
        ha="center",
        va="bottom",
        fontsize=8,
        color="#222222",
    )
    ax.text(
        (lo + hi) / 2 - 0.5,
        4.0,
        f"{window_pct:.1f}% of observations",
        ha="center",
        va="center",
        fontsize=7.5,
        color="white",
        fontweight="bold",
        zorder=5,
    )
    ax.tick_params(length=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_visible(False)
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Share of summer maximum demand observations")
    cbar.outline.set_visible(False)
    fig.subplots_adjust(left=0.16, right=0.88, top=0.88, bottom=0.18)

    tables = paths.root / "analysis" / "tables"
    tables.mkdir(parents=True, exist_ok=True)
    cells.to_csv(tables / "ferc714_summer_peak_hour_heatmap.csv", index=False)
    summary.to_csv(tables / "ferc714_summer_peak_hour_summary.csv", index=False)

    stem = _stem(paths, "figure_36_ferc714_summer_peak_hour_heatmap")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(cells, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="36",
        filename=f"images/{Path(paths_out['png']).name}",
        source="analysis/peak_hours/out_ferc714__hourly_planning_area_demand.parquet",
        geo_unit="FERC Form 714 planning-area respondent-years (non-map)",
        variable="share of June–September annual maxima by local hour",
        scenario="Continental U.S. time zones; 12:00–20:00 window",
        year="2006–2025",
        units="share of observations",
        extra={
            "pdf": f"pdf/{Path(paths_out['pdf']).name}",
            "svg": f"svg/{Path(paths_out['svg']).name}",
            "plotted_data": f"data/{data_path.name}",
            "n_observations": int(all_row["n_observations"]),
            "pct_in_peak_window": window_pct,
        },
    )
