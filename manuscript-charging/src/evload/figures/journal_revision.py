"""Journal-revision figures drawn from existing substation metrics.

Layout and labeling only. Peak, energy, and deferral values are not recomputed
from charging profiles.
"""

from __future__ import annotations

from pathlib import Path
import textwrap

import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm

from evload.analysis.manuscript.journal_revision import HIGH_ADOPTION, X_UNMANAGED
from evload.figures.geo import (
    AK_FIPS,
    HI_FIPS,
    add_usa_panel,
    draw_usa_choropleth,
    layer_has_region,
)
from evload.figures.style import (
    CMAP_PEAK,
    CHARGING_COLOR,
    FORECAST_YEARS,
    MANAGED_MAROON,
    REF_GRAY,
    SMART_X,
    save_figure,
    save_plot_data,
)
from evload.paths import Paths

PAGE_W = 7.2
CLEAN_VIOLIN_DPI = 1200
BAR_DPI = 600
# Companion to figure 7: three years, larger panels, twice the PNG resolution.
THREE_YEAR_MAP_YEARS = (2025, 2035, 2050)
THREE_YEAR_MAP_DPI = 600
THREE_YEAR_MAP_STEM = "figure_07_regular_peak_maps_2025_2035_2050"
X_TICKS = (0.0, 0.25, 0.50, 0.75, 1.00)
X_TICK_LABELS = ["0", "0.25", "0.50", "0.75", "1.00"]


def _finish_panels(fig, axes, *, ylab: str, xlab: str, note: str, handles) -> None:
    if axes.ndim == 2:
        for ax in axes[0]:
            ax.tick_params(labelbottom=False)
    fig.supylabel(ylab)
    fig.subplots_adjust(left=0.12, right=0.985, top=0.94, bottom=0.30, hspace=0.38, wspace=0.16)
    if xlab:
        fig.supxlabel(xlab, y=0.19)
    if note:
        fig.text(0.5, 0.11, note, ha="center", va="center", fontsize=6.4, color="#333333")
    if handles:
        fig.legend(
            handles=handles,
            loc="upper center",
            ncol=5,
            frameon=False,
            bbox_to_anchor=(0.5, 0.03),
            borderaxespad=0.0,
        )


def _log_mw_tick_labels(exponents: list[int]) -> list[str]:
    return [r"$1$" if t == 0 else rf"$10^{{{t}}}$" for t in exponents]


def _finish_violin_panels(
    fig,
    axes,
    *,
    ylab: str,
    xlab: str,
    note: str,
    handles,
    compact_footer: bool = False,
) -> None:
    """Six-panel violins: leave room for ylab, footnote, and a five-column X legend."""
    if axes.ndim == 2:
        for ax in axes[0]:
            ax.tick_params(labelbottom=False)
        for ax in axes[:, 1:].ravel():
            ax.tick_params(labelleft=False)
        for ax in axes[1]:
            ax.tick_params(axis="x", pad=6)
    fig.supylabel(ylab, x=0.015, fontsize=9.5)
    if compact_footer:
        bottom = 0.19
        xlab_y = None
        legend_y = 0.055
    elif not note:
        bottom = 0.145
        xlab_y = 0.105
        legend_y = 0.055
    else:
        bottom = 0.215
        xlab_y = 0.135
        legend_y = 0.045
    fig.subplots_adjust(left=0.115, right=0.99, top=0.95, bottom=bottom, hspace=0.30, wspace=0.10)
    if xlab and not compact_footer:
        fig.supxlabel(xlab, y=xlab_y, fontsize=9.5)
    if compact_footer and xlab and axes.ndim == 2:
        for ax in axes[1]:
            ax.set_xlabel("")
        axes[1, 1].set_xlabel(xlab, fontsize=9.5, labelpad=18)
    if note:
        fig.text(
            0.5,
            0.085,
            textwrap.fill(note, width=108),
            ha="center",
            va="center",
            fontsize=6.2,
            color="#333333",
        )
    if handles:
        fig.legend(
            handles=handles,
            loc="upper center",
            ncol=5,
            frameon=False,
            fontsize=7.8,
            columnspacing=1.1,
            handletextpad=0.45,
            bbox_to_anchor=(0.5, legend_y),
            borderaxespad=0.0,
        )


def _style(ax, *, grid: bool = True) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    if grid:
        ax.grid(True, color="#e6e6e6", lw=0.5, zorder=0)


def _save(
    paths: Paths,
    fig,
    name: str,
    plt,
    *,
    dpi: int | None = None,
    pad_inches: float | None = None,
) -> dict[str, Path]:
    return save_figure(
        fig,
        paths.out_figures_images / name,
        plt,
        pdf_dir=paths.out_figures_pdf,
        svg_dir=paths.out_figures_svg,
        dpi=dpi,
        pad_inches=pad_inches,
    )


def _legend_handles(plt):
    return [
        plt.Line2D(
            [0],
            [0],
            color=CHARGING_COLOR[float(x)],
            lw=6,
            solid_capstyle="butt",
            label=rf"$X = {float(x):.2f}$" if float(x) else r"$X = 0$",
        )
        for x in SMART_X
    ]


def _slice(peaks: pd.DataFrame, year: int, x: float) -> np.ndarray:
    return peaks.loc[
        (peaks["year"] == int(year)) & np.isclose(peaks["smart_pct"].astype(float), float(x)),
        "peak_mw",
    ].to_numpy(dtype=float)


def _positive_floor(peaks: pd.DataFrame) -> float:
    vals = peaks["peak_mw"].to_numpy(dtype=float)
    pos = vals[np.isfinite(vals) & (vals > 0)]
    return float(pos.min()) if pos.size else 1e-6


def peak_violin_panels(paths: Paths, plt, peaks: pd.DataFrame, *, log: bool, clean: bool = False) -> dict:
    """2×3 violins of annual peak MW. Shared axis. Zeros stay in the quantiles."""
    if clean and not log:
        raise ValueError("clean variant is defined for the logarithmic figure only")
    years = list(FORECAST_YEARS)
    floor = _positive_floor(peaks)
    ymax = float(peaks["peak_mw"].max())
    n_zero = int((peaks["peak_mw"] == 0).sum() // (len(years) * len(SMART_X)))
    fig_h = 6.0 if clean else 5.4
    fig, axes = plt.subplots(2, 3, figsize=(PAGE_W, fig_h), sharey=True)
    summary_rows = []
    for ax, year in zip(axes.ravel(), years):
        data = []
        positions = []
        for i, x in enumerate(X_TICKS):
            vals = _slice(peaks, year, x)
            vals = vals[np.isfinite(vals)]
            plotted = vals[vals > 0] if log else vals
            if log:
                plotted = np.log10(plotted)
            data.append(plotted if plotted.size else np.array([np.nan]))
            positions.append(i)
            q1, med, q3 = np.percentile(vals, [25, 50, 75])
            summary_rows.append({"year": year, "smart_pct": float(x), "n": int(vals.size), "p25": q1, "p50": med, "p75": q3, "max": float(vals.max())})
            if log:
                y1, y2, ym = (np.log10(q1) if q1 > 0 else np.nan, np.log10(q3) if q3 > 0 else np.nan, np.log10(med) if med > 0 else np.nan)
            else:
                y1, y2, ym = q1, q3, med
            if np.isfinite(y1) and np.isfinite(y2):
                ax.plot([i, i], [y1, y2], color="#111111", lw=2.2, solid_capstyle="butt", zorder=4)
            if np.isfinite(ym):
                ax.plot([i - 0.16, i + 0.16], [ym, ym], color="#111111", lw=1.5, zorder=5)
            y_max = np.log10(vals.max()) if log and vals.max() > 0 else vals.max()
            ax.scatter([i], [y_max], s=7, color="#111111", zorder=6)
        parts = ax.violinplot(data, positions=positions, widths=0.72, showmedians=False, showextrema=False)
        for body, x in zip(parts["bodies"], X_TICKS):
            body.set_facecolor(CHARGING_COLOR[float(x)])
            body.set_edgecolor(CHARGING_COLOR[float(x)])
            body.set_alpha(0.82)
            body.set_zorder(2)
        ax.set_xlim(-0.58, 4.72)
        ax.set_xticks(list(positions))
        ax.set_xticklabels(X_TICK_LABELS)
        ax.set_title(str(year), fontsize=10, pad=3)
        _style(ax, grid=not clean)
        ax.set_axisbelow(True)
        ax.autoscale(False)
    if log:
        lo = np.floor(np.log10(floor)) - 0.15
        hi = np.log10(ymax) + 0.12
        ticks = list(range(int(np.floor(np.log10(floor))), int(np.ceil(np.log10(ymax))) + 1))
        tick_labels = _log_mw_tick_labels(ticks)
        for ax in axes.ravel():
            ax.set_ylim(lo, hi)
            ax.set_yticks(ticks)
            ax.set_yticklabels(tick_labels)
            ax.tick_params(axis="y", labelsize=8)
        ylab = "Annual peak EV load addition [MW] (log scale)"
        note = (
            f"Bar: interquartile range. Line: median. Point: maximum. "
            f"{n_zero:,} substations at 0 MW stay in every sample; a logarithmic axis cannot draw that point mass."
        )
        stem = "figure_23_peak_mw_violins_clean" if clean else "figure_23_peak_mw_violins"
    else:
        for ax in axes.ravel():
            ax.set_ylim(0, ymax * 1.03)
        ylab = "Annual peak EV load addition [MW]"
        note = "Linear scale. The body of each distribution sits on the axis because of the upper tail."
        stem = "figure_23_peak_mw_violins_linear"
    if clean:
        note = ""
    handles = None if clean else _legend_handles(plt)
    _finish_violin_panels(
        fig,
        axes,
        ylab=ylab,
        xlab="Managed charging fraction, $X$",
        note=note,
        handles=handles,
        compact_footer=clean,
    )
    if axes.ndim == 2:
        fig.align_ylabels(axes[:, 0])
    dpi = CLEAN_VIOLIN_DPI if clean else None
    pad = 0.14 if clean else None
    paths_out = _save(paths, fig, stem, plt, dpi=dpi, pad_inches=pad)
    side = save_plot_data(pd.DataFrame(summary_rows), paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return {
        "figure": "23" if log else "23-linear",
        "filename": f"images/{paths_out['png'].name}",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": r"distribution of annual peak EV load addition",
        "scenario": r"S = 1.00; all five X",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW",
        "pdf": f"pdf/{paths_out['pdf'].name}",
        "svg": f"svg/{paths_out['svg'].name}",
        "plotted_data": f"data/{side.name}",
        "scale": "logarithmic" if log else "linear",
    }


def _ecdf_xy(vals: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    v = np.sort(np.asarray(vals, dtype=float))
    v = v[np.isfinite(v)]
    if v.size == 0:
        return v, v
    y = np.arange(1, v.size + 1, dtype=float) / float(v.size)
    return v, y


def peak_cdf_panels(paths: Paths, plt, peaks: pd.DataFrame, *, log: bool) -> dict:
    """2×3 empirical CDFs. One curve per X. No smoothing."""
    years = list(FORECAST_YEARS)
    floor = _positive_floor(peaks)
    xmax = float(peaks["peak_mw"].max())
    fig, axes = plt.subplots(2, 3, figsize=(PAGE_W, 5.7), sharex=True, sharey=True)
    plotted = []
    for ax, year in zip(axes.ravel(), years):
        for x in X_TICKS:
            vals = _slice(peaks, year, x)
            xs, ys = _ecdf_xy(vals)
            draw_x = xs[xs > 0] if log else xs
            draw_y = ys[xs > 0] if log else ys
            ax.step(draw_x, draw_y, where="post", color=CHARGING_COLOR[float(x)], lw=1.35)
            plotted.append(pd.DataFrame({"year": year, "smart_pct": float(x), "peak_mw": xs[:: max(len(xs) // 800, 1)], "cdf": ys[:: max(len(ys) // 800, 1)]}))
        ax.set_title(str(year), fontsize=10, pad=3)
        ax.set_ylim(0, 1)
        _style(ax)
    if log:
        for ax in axes.ravel():
            ax.set_xscale("log")
            ax.set_xlim(floor * 0.85, xmax * 1.05)
        xlab = "Annual peak EV load addition [MW], logarithmic scale"
        stem = "figure_32_peak_mw_cdf_panels"
    else:
        for ax in axes.ravel():
            ax.set_xlim(0, xmax * 1.02)
        xlab = "Annual peak EV load addition [MW]"
        stem = "figure_32_peak_mw_cdf_panels_linear"
    _finish_panels(
        fig,
        axes,
        ylab="Cumulative share of substations",
        xlab=xlab,
        note="",
        handles=_legend_handles(plt),
    )
    paths_out = _save(paths, fig, stem, plt)
    side = save_plot_data(pd.concat(plotted, ignore_index=True), paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return {
        "figure": "32" if log else "32-linear",
        "filename": f"images/{paths_out['png'].name}",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "empirical CDF of annual peak EV load addition",
        "scenario": r"S = 1.00; all five X",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW; share of substations",
        "pdf": f"pdf/{paths_out['pdf'].name}",
        "svg": f"svg/{paths_out['svg'].name}",
        "plotted_data": f"data/{side.name}",
        "scale": "logarithmic x" if log else "linear x",
    }


def _year_colors(plt, n: int):
    cmap = plt.get_cmap("viridis")
    return [cmap(0.15 + 0.75 * i / (n - 1)) for i in range(n)]


def unmanaged_year_cdf(paths: Paths, plt, peaks: pd.DataFrame, *, log: bool, complementary: bool) -> dict:
    """One empirical curve per year at X = 0. CDF or CCDF."""
    years = list(FORECAST_YEARS)
    colors = _year_colors(plt, len(years))
    floor = _positive_floor(peaks[np.isclose(peaks["smart_pct"].astype(float), X_UNMANAGED)])
    part = peaks[np.isclose(peaks["smart_pct"].astype(float), X_UNMANAGED)]
    xmax = float(part["peak_mw"].max())
    fig, ax = plt.subplots(figsize=(PAGE_W * 0.92, 4.5))
    plotted = []
    for year, color in zip(years, colors):
        vals = _slice(peaks, year, X_UNMANAGED)
        xs, cdf = _ecdf_xy(vals)
        ys = (1.0 - cdf) if complementary else cdf
        draw = xs > 0 if log else np.ones(xs.shape, dtype=bool)
        ax.step(xs[draw], ys[draw], where="post", color=color, lw=1.8, label=str(year))
        step = max(len(xs) // 900, 1)
        plotted.append(pd.DataFrame({"year": year, "peak_mw": xs[::step], "cdf": cdf[::step], "ccdf": (1.0 - cdf)[::step]}))
    if log:
        ax.set_xscale("log")
        ax.set_xlim(floor * 0.85, xmax * 1.05)
        xlab = "Annual peak EV load addition [MW] (logarithmic scale)"
    else:
        ax.set_xlim(0, xmax * 1.02)
        xlab = "Annual peak EV load addition [MW]"
    ax.set_ylim(0, 1)
    ax.set_xlabel(xlab)
    if complementary:
        ax.set_ylabel("Share of substations exceeding the indicated load addition")
        stem = "figure_33_peak_mw_ccdf_by_year" + ("" if log else "_linear")
        figure_id = "33" if log else "33-linear"
        variable = r"CCDF of ΔP_sub at X = 0"
    else:
        ax.set_ylabel("Cumulative share of substations")
        stem = "figure_24_peak_mw_cdf_by_year" + ("" if log else "_linear")
        figure_id = "24" if log else "24-linear"
        variable = r"empirical CDF of ΔP_sub at X = 0"
    ax.legend(frameon=False, ncol=3, title=r"Unmanaged charging, $X = 0$")
    _style(ax)
    fig.tight_layout()
    paths_out = _save(paths, fig, stem, plt)
    side = save_plot_data(pd.concat(plotted, ignore_index=True), paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return {
        "figure": figure_id,
        "filename": f"images/{paths_out['png'].name}",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": variable,
        "scenario": r"S = 1.00; unmanaged charging, X = 0",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW; share of substations",
        "pdf": f"pdf/{paths_out['pdf'].name}",
        "svg": f"svg/{paths_out['svg'].name}",
        "plotted_data": f"data/{side.name}",
    }


def deferral_lines(paths: Paths, plt, summary: pd.DataFrame) -> dict:
    fig, ax = plt.subplots(figsize=(PAGE_W * 0.92, 4.4))
    for x in (0.25, 0.50, 0.75, 1.00):
        g = summary[np.isclose(summary["smart_pct"], x)].sort_values("threshold_mw")
        ax.plot(
            g["threshold_mw"],
            100.0 * g["share_delayed_ge_5"],
            color=CHARGING_COLOR[float(x)],
            lw=2.0,
            marker="o",
            ms=3.5,
            label=rf"$X = {x:.2f}$",
        )
    ax.set_xlabel("Peak addition threshold [MW]")
    ax.set_ylabel("Share of substations delayed ≥ 5 years (%)")
    ax.set_xlim(0, float(summary["threshold_mw"].max()) * 1.02)
    ax.set_ylim(0, max(5.0, float(100.0 * summary["share_delayed_ge_5"].max()) * 1.08))
    ax.legend(frameon=False, title="Managed charging fraction, $X$\n(reference is $X = 0$)")
    _style(ax)
    fig.tight_layout()
    stem = "figure_34_deferral_delay_all_x"
    paths_out = _save(paths, fig, stem, plt)
    side = save_plot_data(summary, paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return _chart_meta("34", paths_out, side, "share delayed ≥ 5 years vs threshold", "percent of substations", stem)


def deferral_heatmap(paths: Paths, plt, summary: pd.DataFrame, thresholds: tuple[float, ...]) -> dict:
    xs = [0.25, 0.50, 0.75, 1.00]
    grid = np.full((len(xs), len(thresholds)), np.nan)
    for i, x in enumerate(xs):
        for j, thr in enumerate(thresholds):
            hit = summary[np.isclose(summary["smart_pct"], x) & np.isclose(summary["threshold_mw"], thr)]
            if len(hit):
                grid[i, j] = 100.0 * float(hit["share_delayed_ge_5"].iloc[0])
    fig, ax = plt.subplots(figsize=(PAGE_W * 0.85, 3.5))
    im = ax.imshow(grid, cmap="YlOrRd", aspect="auto", vmin=0, vmax=max(np.nanmax(grid), 1.0))
    ax.set_xticks(range(len(thresholds)))
    ax.set_xticklabels([f"{t:g}" for t in thresholds])
    ax.set_yticks(range(len(xs)))
    ax.set_yticklabels([f"{x:.2f}" for x in xs])
    ax.set_xlabel("Peak addition threshold [MW]")
    ax.set_ylabel("Managed charging fraction, $X$")
    for i in range(len(xs)):
        for j in range(len(thresholds)):
            val = grid[i, j]
            if np.isfinite(val):
                ax.text(j, i, f"{val:.1f}%", ha="center", va="center", fontsize=8, color="#111111" if val < 0.62 * np.nanmax(grid) else "white")
    cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    cbar.set_label("Share of substations delayed ≥ 5 years (%)")
    fig.tight_layout()
    stem = "figure_35_deferral_delay_heatmap"
    paths_out = _save(paths, fig, stem, plt)
    side = save_plot_data(summary, paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return _chart_meta("35", paths_out, side, "heatmap of share delayed ≥ 5 years", "percent of substations", stem)


def _chart_meta(figure: str, paths_out: dict, side: Path, variable: str, units: str, stem: str) -> dict:
    return {
        "figure": figure,
        "filename": f"images/{Path(paths_out['png']).name}",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": variable,
        "scenario": r"S = 1.00; X > 0 relative to X = 0",
        "year": "2025–2050",
        "units": units,
        "pdf": f"pdf/{Path(paths_out['pdf']).name}",
        "svg": f"svg/{Path(paths_out['svg']).name}",
        "plotted_data": f"data/{side.name}",
    }


def _mw_ticks(vmin: float, vmax: float) -> list[float]:
    candidates = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200]
    ticks = [t for t in candidates if vmin * 1.001 <= t <= vmax * 0.999]
    if len(ticks) < 3:
        ticks = [float(v) for v in np.geomspace(vmin, vmax, 4)]
    return ticks


def _fmt_mw(v: float) -> str:
    if v >= 10:
        return f"{v:.0f}"
    if v >= 1:
        return f"{v:g}"
    return f"{v:g}"


def unmanaged_peak_maps(paths: Paths, geo, plt, table: pd.DataFrame, norm=None) -> dict:
    """Compact 2×3 unmanaged peak map with one shared logarithmic MW scale.

    The previous ratio-sensitive scale placed nearly all of its color range
    between about 0.5 and 2 MW, so later-year growth was a single dark color.
    ``norm`` is accepted for call compatibility and is not used.
    """
    del norm
    years = list(FORECAST_YEARS)
    table = (
        table.groupby(["Voronoi_ID", "year"], as_index=False)["peak_mw"]
        .sum()
        .assign(smart_pct=0.0)
    )
    layers = geo.voronoi()
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)
    norm = _unmanaged_log_norm(table)
    cmap = plt.get_cmap(CMAP_PEAK).copy()
    cmap.set_under("#d0d0d0")
    draw = table.copy()
    draw.loc[draw["peak_mw"] <= 0, "peak_mw"] = float(norm.vmin) / 100.0
    fig = plt.figure(figsize=(PAGE_W, 4.55))
    gs = fig.add_gridspec(2, 3, left=0.01, right=0.99, top=0.94, bottom=0.16, wspace=0.012, hspace=0.045)
    for i, year in enumerate(years):
        r, c = divmod(i, 3)
        axes = add_usa_panel(fig, gs[r, c], plt)
        sub = draw[draw["year"] == int(year)]
        draw_usa_choropleth(axes, layers, sub, "peak_mw", cmap, norm, show_ak=show_ak, show_hi=show_hi)
        axes[0].set_title(str(year), fontsize=9, pad=1)
    cax = fig.add_axes([0.18, 0.055, 0.64, 0.028])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    ticks = [t for t in (0.01, 0.1, 1, 10, 100, 500) if float(norm.vmin) <= t <= float(norm.vmax)]
    cbar.set_ticks(ticks)
    cbar.ax.set_xticklabels([_fmt_mw(t) for t in ticks], fontsize=7)
    cbar.set_label("Annual peak EV load addition [MW], logarithmic scale", fontsize=8)
    fig.text(0.5, 0.985, "Unmanaged charging, $X = 0$", ha="center", va="top", fontsize=9)
    stem = "figure_07_regular_peak_maps"
    paths_out = _save(paths, fig, stem, plt)
    # Sidecar is the polygon values already on the map, without geometries.
    side = save_plot_data(
        table[["Voronoi_ID", "year", "smart_pct", "peak_mw"]].drop_duplicates(),
        paths.out_figures_images / stem,
        data_dir=paths.out_figures_data,
    )
    return {
        "figure": "7",
        "filename": f"images/{paths_out['png'].name}",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_sub at X = 0",
        "scenario": "S = 1.00; unmanaged charging, X = 0",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW",
        "pdf": f"pdf/{paths_out['pdf'].name}",
        "svg": f"svg/{paths_out['svg'].name}",
        "plotted_data": f"data/{side.name}",
        "color_scale": "logarithmic MW, shared across years; zero additions in gray",
        "color_vmin_mw": float(norm.vmin),
        "color_vmax_mw": float(norm.vmax),
    }


def _unmanaged_log_norm(table: pd.DataFrame):
    """Shared logarithmic MW scale used by the unmanaged peak maps.

    ``vmin`` is fixed at 0.01 MW. ``vmax`` is the largest positive peak in
    ``table``, so a three-year subset still matches the six-year figure when
    the full year set is passed in.
    """
    positive = table.loc[table["peak_mw"] > 0, "peak_mw"]
    vmin = 0.01
    vmax = float(positive.max()) if len(positive) else 1.0
    return LogNorm(vmin=vmin, vmax=max(vmax, vmin * 10), clip=False)


def unmanaged_peak_maps_three_year(paths: Paths, geo, plt, table: pd.DataFrame) -> dict:
    """1×3 unmanaged peak map for 2025, 2035, and 2050 at 600 dpi.

    Uses the same logarithmic MW scale as ``unmanaged_peak_maps``. Writes
    ``figure_07_regular_peak_maps_2025_2035_2050`` and leaves the six-year
    figure in place.
    """
    scale_source = (
        table.groupby(["Voronoi_ID", "year"], as_index=False)["peak_mw"]
        .sum()
        .assign(smart_pct=0.0)
    )
    norm = _unmanaged_log_norm(scale_source)
    cmap = plt.get_cmap(CMAP_PEAK).copy()
    cmap.set_under("#d0d0d0")
    draw = scale_source.copy()
    draw.loc[draw["peak_mw"] <= 0, "peak_mw"] = float(norm.vmin) / 100.0
    draw = draw[draw["year"].isin(THREE_YEAR_MAP_YEARS)]
    layers = geo.voronoi()
    show_hi = layer_has_region(layers, HI_FIPS)
    minx, miny, maxx, maxy = layers.conus.total_bounds
    data_aspect = (maxx - minx) / max(maxy - miny, 1.0)
    fig_w = PAGE_W * 1.5
    left, right, top, bottom = 0.0, 1.0, 0.87, 0.078
    wspace = 0.012
    panel_w = fig_w * (right - left) / (3.0 + 2.0 * wspace)
    fig_h = (panel_w / data_aspect) / (top - bottom)
    fig = plt.figure(figsize=(fig_w, fig_h))
    gs = fig.add_gridspec(1, 3, left=left, right=right, top=top, bottom=bottom, wspace=wspace)
    pad_x = 0.006 * (maxx - minx)
    pad_y = 0.006 * (maxy - miny)
    for i, year in enumerate(THREE_YEAR_MAP_YEARS):
        axes = add_usa_panel(fig, gs[0, i], plt, alaska=False)
        sub = draw[draw["year"] == int(year)]
        draw_usa_choropleth(axes, layers, sub, "peak_mw", cmap, norm, show_ak=False, show_hi=show_hi)
        axes[0].set_xlim(minx - pad_x, maxx + pad_x)
        axes[0].set_ylim(miny - pad_y, maxy + pad_y)
        axes[0].set_title(str(year), fontsize=11, pad=2)
    cax = fig.add_axes([0.22, 0.012, 0.56, 0.028])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    ticks = [t for t in (0.01, 0.1, 1, 10, 100, 500) if float(norm.vmin) <= t <= float(norm.vmax)]
    cbar.set_ticks(ticks)
    cbar.ax.set_xticklabels([_fmt_mw(t) for t in ticks], fontsize=8)
    cbar.set_label("Annual peak EV load addition [MW], logarithmic scale", fontsize=9, labelpad=1)
    fig.text(0.5, 0.99, "Unmanaged charging, $X = 0$", ha="center", va="top", fontsize=11)
    paths_out = _save(paths, fig, THREE_YEAR_MAP_STEM, plt, dpi=THREE_YEAR_MAP_DPI, pad_inches=0.02)
    plotted = scale_source.loc[
        scale_source["year"].isin(THREE_YEAR_MAP_YEARS),
        ["Voronoi_ID", "year", "smart_pct", "peak_mw"],
    ].drop_duplicates()
    side = save_plot_data(plotted, paths.out_figures_images / THREE_YEAR_MAP_STEM, data_dir=paths.out_figures_data)
    return {
        "figure": "7b",
        "filename": f"images/{paths_out['png'].name}",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_sub at X = 0",
        "scenario": "S = 1.00; unmanaged charging, X = 0; same logarithmic MW scale as figure 7",
        "year": "2025, 2035, 2050",
        "units": "MW",
        "pdf": f"pdf/{paths_out['pdf'].name}",
        "svg": f"svg/{paths_out['svg'].name}",
        "plotted_data": f"data/{side.name}",
        "color_scale": "logarithmic MW, shared with the six-year unmanaged map; zero additions in gray",
        "color_vmin_mw": float(norm.vmin),
        "color_vmax_mw": float(norm.vmax),
        "dpi": THREE_YEAR_MAP_DPI,
    }


def energy_distribution(paths: Paths, plt, metrics: pd.DataFrame) -> dict:
    """2×3 violins of annual energy at X = 0 for the high-adoption scenario."""
    part = metrics[
        np.isclose(metrics["scenario"].astype(float), HIGH_ADOPTION)
        & np.isclose(metrics["smart_pct"].astype(float), X_UNMANAGED)
    ]
    years = list(FORECAST_YEARS)
    pos = part.loc[part["energy_gwh"] > 0, "energy_gwh"]
    floor = float(pos.min()) if len(pos) else 1e-6
    ymax = float(part["energy_gwh"].max())
    body_color = "#0072B2"
    ink = "#1a1a1a"
    fig, axes = plt.subplots(2, 3, figsize=(PAGE_W, 4.6), sharey=True)
    for ax, year in zip(axes.ravel(), years):
        vals = part.loc[part["year"] == int(year), "energy_gwh"].to_numpy(dtype=float)
        vals = vals[np.isfinite(vals)]
        plotted = np.log10(vals[vals > 0])
        parts = ax.violinplot([plotted], positions=[0], widths=0.75, showmedians=False, showextrema=False)
        for body in parts["bodies"]:
            body.set_facecolor(body_color)
            body.set_edgecolor("none")
            body.set_alpha(0.75)
        q1, med, q3 = np.percentile(vals, [25, 50, 75])
        ax.plot([0, 0], [np.log10(q1), np.log10(q3)], color=ink, lw=2.6, solid_capstyle="butt", zorder=4)
        ax.plot([-0.14, 0.14], [np.log10(med), np.log10(med)], color=ink, lw=1.4, zorder=5)
        ax.scatter([0], [np.log10(vals.max())], s=10, color=ink, zorder=6, linewidths=0)
        ax.set_xlim(-0.8, 0.8)
        ax.set_xticks([])
        ax.set_title(str(year), fontsize=9.5, pad=3)
        ax.spines[["top", "right", "bottom"]].set_visible(False)
        ax.spines["left"].set_linewidth(0.8)
        ax.tick_params(axis="y", labelsize=8.5, direction="out", length=3, width=0.8)
        ax.grid(True, axis="y", color="#ebebeb", lw=0.5, zorder=0)
        ax.set_axisbelow(True)
        ax.autoscale(False)
    lo = np.log10(floor) - 0.1
    hi = np.log10(ymax) + 0.15
    ticks = list(range(int(np.ceil(lo)), int(np.floor(hi)) + 1))
    for ax in axes.ravel():
        ax.set_ylim(lo, hi)
        ax.set_yticks(ticks)
        ax.set_yticklabels([rf"$10^{{{t}}}$" for t in ticks])
    handles = [
        plt.Line2D([0], [0], color=ink, lw=1.4, label="Median"),
        plt.Line2D([0], [0], color=ink, lw=2.6, solid_capstyle="butt", label="Interquartile range"),
        plt.Line2D([0], [0], color=ink, marker="o", markersize=3.5, lw=0, label="Maximum"),
        plt.Rectangle((0, 0), 1, 1, facecolor=body_color, alpha=0.75, edgecolor="none", label="Distribution"),
    ]
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=4,
        frameon=False,
        fontsize=8.5,
        bbox_to_anchor=(0.54, 1.0),
        handlelength=1.4,
        columnspacing=1.6,
    )
    fig.supylabel("Annual EV energy throughput (GWh per year)", fontsize=9.5, x=0.01)
    fig.subplots_adjust(left=0.11, right=0.99, top=0.88, bottom=0.03, hspace=0.25, wspace=0.12)
    stem = "figure_37_energy_distribution"
    paths_out = _save(paths, fig, stem, plt)
    side = save_plot_data(distribution_summary_energy(part), paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return _energy_meta("37", paths_out, side, "distribution of annual EV energy throughput", "GWh/year", stem)


def distribution_summary_energy(part: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for year, g in part.groupby("year"):
        vals = g["energy_gwh"].to_numpy(dtype=float)
        rows.append(
            {
                "year": int(year),
                "n": int(len(vals)),
                "median_gwh": float(np.median(vals)),
                "p90_gwh": float(np.percentile(vals, 90)),
                "p99_gwh": float(np.percentile(vals, 99)),
                "maximum_gwh": float(np.max(vals)),
            }
        )
    return pd.DataFrame(rows)


def peak_vs_energy(paths: Paths, plt, metrics: pd.DataFrame) -> dict:
    years = (2030, 2050)
    fig, axes = plt.subplots(1, 2, figsize=(PAGE_W, 3.7), sharex=True, sharey=True)
    plotted = []
    for ax, year in zip(axes, years):
        g = metrics[
            np.isclose(metrics["scenario"].astype(float), HIGH_ADOPTION)
            & np.isclose(metrics["smart_pct"].astype(float), X_UNMANAGED)
            & (metrics["year"] == int(year))
        ]
        e = g["energy_gwh"].to_numpy(dtype=float)
        p = g["peak_mw"].to_numpy(dtype=float)
        ok = np.isfinite(e) & np.isfinite(p) & (e > 0) & (p > 0)
        hb = ax.hexbin(e[ok], p[ok], xscale="log", yscale="log", gridsize=45, cmap="YlOrRd", mincnt=1, linewidths=0)
        ax.set_title(str(year), fontsize=10)
        _style(ax)
        plotted.append(pd.DataFrame({"year": year, "energy_gwh": e[ok][::20], "peak_mw": p[ok][::20]}))
    axes[0].set_ylabel("Annual peak EV load addition [MW], logarithmic scale")
    fig.supxlabel("Annual EV energy throughput [GWh/year], logarithmic scale", y=0.02)
    fig.suptitle("Unmanaged charging, $X = 0$", fontsize=9, y=0.98)
    fig.subplots_adjust(left=0.14, right=0.86, bottom=0.16, top=0.88, wspace=0.12)
    cax = fig.add_axes([0.88, 0.18, 0.025, 0.62])
    cbar = fig.colorbar(hb, cax=cax)
    cbar.set_label("Substations per bin")
    stem = "figure_38_peak_vs_energy"
    paths_out = _save(paths, fig, stem, plt)
    side = save_plot_data(pd.concat(plotted, ignore_index=True), paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return _energy_meta("38", paths_out, side, "annual peak MW vs annual energy", "GWh/year; MW", stem)


def load_factor_vs_x(paths: Paths, plt, metrics: pd.DataFrame) -> dict:
    """2050 median load factor by X. Years overlie; the bar panel is 2050 only."""
    part = metrics[np.isclose(metrics["scenario"].astype(float), HIGH_ADOPTION)]
    rows = []
    for year in FORECAST_YEARS:
        for x in X_TICKS:
            vals = part.loc[
                (part["year"] == int(year)) & np.isclose(part["smart_pct"].astype(float), float(x)),
                "load_factor",
            ].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            q1, med, q3 = np.percentile(vals, [25, 50, 75])
            rows.append(
                {
                    "year": int(year),
                    "smart_pct": float(x),
                    "p25": q1,
                    "median": med,
                    "p75": q3,
                    "n": int(vals.size),
                }
            )
    plotted = pd.DataFrame(rows)
    y2050 = plotted[plotted["year"] == 2050].sort_values("smart_pct")
    heights = y2050["median"].to_numpy(dtype=float)
    xs = y2050["smart_pct"].to_numpy(dtype=float)
    fig, ax = plt.subplots(figsize=(PAGE_W * 0.92, 3.7))
    bars = ax.bar(
        np.arange(len(xs)),
        heights,
        width=0.62,
        color=MANAGED_MAROON,
        edgecolor="#6B1630",
        linewidth=0.7,
        zorder=3,
    )
    for rect, height in zip(bars, heights):
        ax.text(
            rect.get_x() + rect.get_width() / 2,
            height + 0.018,
            f"{height:.3f}",
            ha="center",
            va="bottom",
            fontsize=9,
            color="#1a1a1a",
            zorder=4,
        )
    ax.set_xticks(np.arange(len(xs)))
    ax.set_xticklabels([f"{int(round(x * 100))}" for x in xs], fontsize=10)
    ax.set_xlabel("Managed charging fraction (%)")
    ax.set_ylabel("Median EV load factor (dimensionless)")
    ax.set_ylim(0, 0.85)
    ax.set_yticks([0.0, 0.2, 0.4, 0.6, 0.8])
    _style(ax, grid=False)
    ax.grid(True, axis="y", color="#e6e6e6", lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(True)
    fig.tight_layout()
    stem = "figure_39_load_factor_vs_x"
    paths_out = _save(paths, fig, stem, plt, dpi=BAR_DPI)
    side = save_plot_data(plotted, paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    meta = _energy_meta("39", paths_out, side, "median EV load factor vs managed-charging fraction", "dimensionless", stem)
    meta["year"] = "2050"
    meta["scenario"] = r"S = 1.00; X = 0, 0.25, 0.50, 0.75, 1.00"
    return meta


def energy_map(paths: Paths, geo, plt, metrics: pd.DataFrame) -> dict:
    g = metrics[
        np.isclose(metrics["scenario"].astype(float), HIGH_ADOPTION)
        & np.isclose(metrics["smart_pct"].astype(float), X_UNMANAGED)
        & (metrics["year"] == 2050)
    ][["Voronoi_ID", "energy_gwh"]].copy()
    layers = geo.voronoi()
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)
    pos = g.loc[g["energy_gwh"] > 0, "energy_gwh"].to_numpy(dtype=float)
    vmin = float(np.quantile(pos, 0.02))
    vmax = float(np.quantile(pos, 0.98))
    norm = LogNorm(vmin=max(vmin, 1e-6), vmax=max(vmax, vmin * 10))
    fig = plt.figure(figsize=(PAGE_W, 4.15))
    gs = fig.add_gridspec(1, 1, left=0.02, right=0.98, top=0.90, bottom=0.16)
    axes = add_usa_panel(fig, gs[0, 0], plt)
    draw_usa_choropleth(axes, layers, g, "energy_gwh", CMAP_PEAK, norm, show_ak=show_ak, show_hi=show_hi)
    axes[0].set_title("2050", fontsize=10, pad=2)
    cax = fig.add_axes([0.22, 0.06, 0.56, 0.025])
    sm = plt.cm.ScalarMappable(cmap=CMAP_PEAK, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
    ticks = _mw_ticks(float(norm.vmin), float(norm.vmax))
    cbar.set_ticks(ticks)
    cbar.ax.set_xticklabels([_fmt_mw(t) for t in ticks], fontsize=7)
    cbar.set_label("Annual EV energy throughput [GWh/year], logarithmic scale", fontsize=8)
    fig.text(0.5, 0.97, "Unmanaged charging, $X = 0$", ha="center", va="top", fontsize=9)
    stem = "figure_40_energy_throughput_map"
    paths_out = _save(paths, fig, stem, plt)
    side = save_plot_data(g, paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    meta = _energy_meta("40", paths_out, side, "annual EV energy throughput", "GWh/year", stem)
    meta["year"] = "2050"
    meta["color_scale"] = "logarithmic, shared single panel"
    return meta


def _energy_meta(figure: str, paths_out: dict, side: Path, variable: str, units: str, stem: str) -> dict:
    return {
        "figure": figure,
        "filename": f"images/{Path(paths_out['png']).name}",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": variable,
        "scenario": r"S = 1.00; unmanaged charging, X = 0 unless noted",
        "year": "2025–2050",
        "units": units,
        "pdf": f"pdf/{Path(paths_out['pdf']).name}",
        "svg": f"svg/{Path(paths_out['svg']).name}",
        "plotted_data": f"data/{side.name}",
    }


_PERCENTILE_BARS = (
    ("p50", "Median", 50),
    ("p90", "90th percentile", 90),
    ("p99", "99th percentile", 99),
)
_PERCENTILE_COMPARE_X = (
    (0.0, "Unmanaged"),
    (0.50, "50% managed"),
)


def _peaks_2050(peaks: pd.DataFrame, smart_pct: float) -> np.ndarray:
    """Finite 2050 peak MW at one participation level, one row per Voronoi polygon."""
    part = peaks
    if "scenario" in part.columns:
        part = part[np.isclose(part["scenario"].astype(float), float(HIGH_ADOPTION))]
    part = part[np.isclose(part["smart_pct"].astype(float), float(smart_pct))]
    part = part[part["year"].astype(int) == 2050]
    if "Voronoi_ID" in part.columns:
        part = part.groupby("Voronoi_ID", as_index=False)["peak_mw"].sum()
    vals = part["peak_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        raise ValueError(f"No 2050 peaks at X = {smart_pct:g}")
    return vals


def _mw_label(height: float) -> str:
    return f"{height:.2f}" if height >= 10 else f"{height:.3f}"


def peak_percentile_bars(paths: Paths, plt, peaks: pd.DataFrame) -> dict:
    """2050 median, 90th, and 99th percentile: unmanaged versus 50% managed.

    ``peaks`` is one row per Voronoi polygon, or cross-state slices that are
    summed on ``Voronoi_ID`` before the percentile. Values are read from the
    caller; they are not typed in from a manuscript table.
    """
    rows = []
    by_x: dict[float, list[float]] = {}
    n_substations = None
    for smart_pct, name in _PERCENTILE_COMPARE_X:
        vals = _peaks_2050(peaks, smart_pct)
        n_substations = int(vals.size)
        qs = [float(v) for v in np.percentile(vals, [p for _, _, p in _PERCENTILE_BARS])]
        by_x[float(smart_pct)] = qs
        for (stat, label, _), height in zip(_PERCENTILE_BARS, qs):
            rows.append(
                {
                    "statistic": stat,
                    "label": label,
                    "series": name,
                    "peak_mw": height,
                    "year": 2050,
                    "scenario": float(HIGH_ADOPTION),
                    "smart_pct": float(smart_pct),
                    "n_substations": n_substations,
                }
            )
    unmanaged = by_x[0.0]
    managed = by_x[0.50]
    for row, base, other in zip(rows[len(_PERCENTILE_BARS) :], unmanaged, managed):
        row["unmanaged_mw"] = base
        row["reduction_mw"] = base - other
        row["pct_change"] = 100.0 * (other - base) / base if base else np.nan
    for row, base in zip(rows[: len(_PERCENTILE_BARS)], unmanaged):
        row["unmanaged_mw"] = base
        row["reduction_mw"] = 0.0
        row["pct_change"] = 0.0
    plotted = pd.DataFrame(rows)

    fig, ax = plt.subplots(figsize=(6.4, 3.55))
    positions = np.arange(len(_PERCENTILE_BARS))
    width = 0.34
    ymax = 60.0 if max(unmanaged) <= 56.0 else float(np.ceil((max(unmanaged) * 1.12) / 15.0) * 15.0)
    series_color = {0.0: REF_GRAY, 0.50: MANAGED_MAROON}
    series_edge = {0.0: "#3A3A3A", 0.50: "#6B1630"}
    for i, (smart_pct, name) in enumerate(_PERCENTILE_COMPARE_X):
        shift = (i - 0.5) * (width + 0.04)
        heights = by_x[float(smart_pct)]
        bars = ax.bar(
            positions + shift,
            heights,
            width=width,
            color=series_color[float(smart_pct)],
            edgecolor=series_edge[float(smart_pct)],
            linewidth=0.6,
            zorder=3,
            label=name,
        )
        for rect, height in zip(bars, heights):
            ax.text(
                rect.get_x() + rect.get_width() / 2,
                height + ymax * 0.015,
                _mw_label(height),
                ha="center",
                va="bottom",
                fontsize=9,
                color="#1a1a1a",
                zorder=4,
            )
    ax.set_xticks(positions)
    ax.set_xticklabels([label for _, label, _ in _PERCENTILE_BARS], fontsize=10)
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("Annual peak EV load addition (MW)")
    ax.set_ylim(0, ymax)
    ax.set_yticks(np.arange(0, ymax + 0.1, 15))
    ax.set_xlim(-0.6, len(_PERCENTILE_BARS) - 0.4)
    ax.legend(frameon=False, loc="upper left", fontsize=11, handlelength=1.2, borderaxespad=0.2)
    _style(ax, grid=False)
    ax.grid(True, axis="y", color="#e6e6e6", lw=0.6, zorder=0)
    ax.set_axisbelow(True)
    fig.tight_layout()
    stem = "figure_41_peak_percentile_bars"
    paths_out = _save(paths, fig, stem, plt, dpi=BAR_DPI)
    side = save_plot_data(plotted, paths.out_figures_images / stem, data_dir=paths.out_figures_data)
    return {
        "figure": "41",
        "filename": f"images/{Path(paths_out['png']).name}",
        "source_data": "analysis/tables/substation_energy_metrics.parquet",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "median, 90th, and 99th percentile of annual peak EV load addition, X = 0 vs X = 0.50",
        "scenario": "S = 1.00; unmanaged (X = 0) and 50% managed (X = 0.50)",
        "year": "2050",
        "units": "MW",
        "pdf": f"pdf/{Path(paths_out['pdf']).name}",
        "svg": f"svg/{Path(paths_out['svg']).name}",
        "plotted_data": f"data/{side.name}",
        "n_substations": int(n_substations or 0),
        "unmanaged_mw": unmanaged,
        "managed_mw": managed,
    }


def export_distribution_csv(summary: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(path, index=False)
