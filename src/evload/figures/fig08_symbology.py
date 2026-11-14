"""ArcGIS-style symbology experiments for Figure 8 (Regular vs Smart 50%).

Preview only — does not replace the publication ``fig08_regular_vs_smart50``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.figures.geo import (
    AK_FIPS,
    HI_FIPS,
    GeoBundle,
    add_usa_panel,
    draw_usa_choropleth,
    layer_has_region,
)
from evload.figures.publication import (
    _export_meta,
    _meta,
    _mw_tick,
    _peak_table,
    _save_figure,
    _stem,
)
from evload.figures.style import COMPARE_YEARS, FIG_H_TEN_MAP, FIG_W, HIGH_ADOPTION, save_plot_data
from evload.paths import Paths


def piecewise_log_norm(anchors, positions, *, clip=True):
    """Log-space multipart stretch with user-defined color-ramp allocation."""
    from matplotlib.colors import Normalize

    class _PiecewiseLogNorm(Normalize):
        def __init__(self, anchors, positions, clip=True):
            self.anchors = np.asarray(anchors, dtype=float)
            self.positions = np.asarray(positions, dtype=float)
            if len(self.anchors) != len(self.positions):
                raise ValueError("anchors and positions must have the same length")
            if np.any(self.anchors <= 0) or np.any(np.diff(self.anchors) <= 0):
                raise ValueError("anchors must be positive and strictly increasing")
            if np.any(np.diff(self.positions) <= 0):
                raise ValueError("positions must be strictly increasing")
            if self.positions[0] < 0 or self.positions[-1] > 1:
                raise ValueError("positions must lie in [0, 1]")
            super().__init__(
                vmin=float(self.anchors[0]),
                vmax=float(self.anchors[-1]),
                clip=clip,
            )

        def __call__(self, value, clip=None):
            if clip is None:
                clip = self.clip
            result, is_scalar = self.process_value(value)
            v = np.ma.filled(result, np.nan).astype(float)
            out = np.full(v.shape, np.nan, dtype=float)
            good = np.isfinite(v) & (v > 0)
            x = np.log10(np.clip(v[good], self.anchors[0], self.anchors[-1]))
            xa = np.log10(self.anchors)
            out[good] = np.interp(x, xa, self.positions)
            if clip:
                out = np.clip(out, 0.0, 1.0)
            out = np.ma.masked_invalid(out)
            if is_scalar:
                return float(np.asarray(out).reshape(()))
            return out

        def inverse(self, value):
            u = np.asarray(value, dtype=float)
            u = np.clip(u, self.positions[0], self.positions[-1])
            log_anchor = np.log10(self.anchors)
            log_v = np.interp(u, self.positions, log_anchor)
            return 10.0 ** log_v

    return _PiecewiseLogNorm(anchors, positions, clip=clip)


def _fig08_arcgis_cmap(plt):
    from matplotlib.colors import LinearSegmentedColormap

    return LinearSegmentedColormap.from_list(
        "fig08_arcgis_multipart",
        [
            (0.00, "#fffdf2"),
            (0.12, "#f3ead2"),
            (0.28, "#ffd8a8"),
            (0.48, "#f6a04d"),
            (0.66, "#ef5b2a"),
            (0.82, "#c91f2c"),
            (1.00, "#65000b"),
        ],
    )


def _fig08_outline_threshold(axes, layers, values: pd.DataFrame, threshold_mw: float, *, linewidth: float, color: str):
    keys = list(layers.join_cols)
    val = values[keys + ["peak_mw"]].groupby(keys, as_index=False)["peak_mw"].sum()

    def _draw(ax, gdf):
        if gdf is None or len(gdf) == 0:
            return
        joined = gdf.merge(val, on=keys, how="left")
        hot = joined[joined["peak_mw"].notna() & (joined["peak_mw"] >= float(threshold_mw))]
        if len(hot):
            hot.boundary.plot(
                ax=ax,
                color=color,
                linewidth=linewidth,
                zorder=5,
                rasterized=True,
            )

    ax, ax_ak, ax_hi = axes
    _draw(ax, layers.conus)
    if ax_ak.get_visible():
        _draw(ax_ak, layers.ak)
    if ax_hi.get_visible():
        _draw(ax_hi, layers.hi)


FIG08_ARCGIS_MODES = ("percentile_log", "multipart", "critical", "multipart_outline")


def fig08_regular_vs_smart50_arcgis(
    paths: Paths,
    geo: GeoBundle,
    plt,
    *,
    mode: str = "multipart_outline",
    preview_dir: Path | None = None,
) -> dict:
    """ArcGIS-inspired 5×2 Regular-vs-Smart50 symbology tests."""
    from matplotlib.colors import LogNorm

    if mode not in FIG08_ARCGIS_MODES:
        raise ValueError(f"mode must be one of {sorted(FIG08_ARCGIS_MODES)}")

    years = COMPARE_YEARS
    xs = (0.0, 0.5)
    headers = ["Regular", "Smart 50%"]

    table = _peak_table(paths, HIGH_ADOPTION, years, xs)
    stats_table = table.groupby(["Voronoi_ID", "year", "smart_pct"], as_index=False)["peak_mw"].sum()

    pooled = stats_table["peak_mw"].to_numpy(dtype=float)
    pooled = pooled[np.isfinite(pooled) & (pooled > 0)]

    p02, p98 = np.quantile(pooled, [0.02, 0.98])
    p999 = float(np.quantile(pooled, 0.999))
    vmax = max(70.0, p999)

    cmap = _fig08_arcgis_cmap(plt)

    if mode == "percentile_log":
        norm = LogNorm(vmin=max(float(p02), 1e-6), vmax=float(p98), clip=True)
        title = "Global percentile-clipped log stretch (P2–P98)"
        note = "One pooled P2–P98 log stretch across all panels."
    elif mode in {"multipart", "multipart_outline"}:
        anchors = [0.001, 0.02, 0.10, 0.50, 1.0, 2.5, 5.0, 10.0, 25.0, vmax]
        positions = [0.00, 0.06, 0.15, 0.30, 0.43, 0.58, 0.70, 0.82, 0.94, 1.00]
        norm = piecewise_log_norm(anchors, positions)
        title = "Multipart nonlinear global stretch"
        note = "More visual contrast in the 0.5–25 MW range; one frozen scale for all panels."
    else:
        anchors = [0.001, 0.05, 0.10, 0.50, 0.999, 1.001, 2.5, 5.0, 10.0, 25.0, vmax]
        positions = [0.00, 0.08, 0.15, 0.30, 0.43, 0.56, 0.66, 0.75, 0.84, 0.94, 1.00]
        norm = piecewise_log_norm(anchors, positions)
        title = "Critical-break hybrid at 1 MW"
        note = "Emphasized transition at 1 MW (descriptive EV-load threshold, not utilization)."

    layers = geo.voronoi()
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)

    fig = plt.figure(figsize=(FIG_W, FIG_H_TEN_MAP))
    gs = fig.add_gridspec(
        len(years),
        2,
        left=0.06,
        right=0.88,
        top=0.925,
        bottom=0.05,
        wspace=0.04,
        hspace=0.055,
    )

    conus_axes = []
    fig.suptitle(f"Regular vs Smart 50% — {title}", fontsize=13, fontweight="bold", y=0.975)
    fig.text(0.5, 0.947, note, ha="center", va="top", fontsize=8)

    for r, year in enumerate(years):
        row_stats: dict[float, dict[str, float]] = {}
        for c, x in enumerate(xs):
            axes = add_usa_panel(fig, gs[r, c], plt)
            sub = table[(table["year"] == int(year)) & np.isclose(table["smart_pct"].astype(float), float(x))]
            draw_usa_choropleth(
                axes,
                layers,
                sub,
                "peak_mw",
                cmap,
                norm,
                show_ak=show_ak,
                show_hi=show_hi,
            )
            if mode == "multipart_outline":
                _fig08_outline_threshold(axes, layers, sub, 10.0, linewidth=0.20, color="#5b2366")
                _fig08_outline_threshold(axes, layers, sub, 25.0, linewidth=0.42, color="#22102b")

            if r == 0:
                axes[0].set_title(headers[c], fontsize=11, fontweight="bold", pad=8)
            if c == 0:
                axes[0].text(
                    -0.04,
                    0.50,
                    str(year),
                    transform=axes[0].transAxes,
                    ha="right",
                    va="center",
                    rotation=90,
                    fontsize=10,
                    fontweight="bold",
                )

            vals = stats_table[
                (stats_table["year"] == int(year)) & np.isclose(stats_table["smart_pct"].astype(float), float(x))
            ]["peak_mw"].to_numpy()
            row_stats[float(x)] = {
                "gt10": 100.0 * float(np.mean(vals > 10.0)),
            }
            conus_axes.append(axes[0])

        reg = row_stats[0.0]
        smt = row_stats[0.5]
        left_box = conus_axes[-2].get_position()
        right_box = conus_axes[-1].get_position()
        xc = 0.5 * (left_box.x1 + right_box.x0)
        yc = 0.5 * (left_box.y0 + left_box.y1)
        fig.text(
            xc,
            yc,
            f">10 MW\n{reg['gt10']:.1f}% → {smt['gt10']:.1f}%",
            ha="center",
            va="center",
            fontsize=7,
        )

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=conus_axes, fraction=0.028, pad=0.015)
    tick_candidates = [0.01, 0.1, 0.5, 1, 2.5, 5, 10, 25, 50]
    ticks = [t for t in tick_candidates if float(norm.vmin) <= t <= float(norm.vmax)]
    cbar.set_ticks(ticks)
    cbar.ax.set_yticklabels([_mw_tick(t) for t in ticks])
    cbar.ax.tick_params(labelsize=7)
    cbar.set_label("Annual peak EV power increase per substation (MW)\nOne frozen scale across all panels")

    if mode == "multipart_outline":
        fig.text(
            0.5,
            0.02,
            "Thin outline: ≥10 MW; heavier outline: ≥25 MW (descriptive EV thresholds, not capacity limits).",
            ha="center",
            fontsize=7.5,
        )

    stem_name = f"figure_08_regular_vs_smart50_{mode}"
    if preview_dir is not None:
        preview_dir.mkdir(parents=True, exist_ok=True)
        stem = preview_dir / stem_name
        paths_out = _save_figure(paths, fig, stem, plt)
        data_path = save_plot_data(table, stem, data_dir=preview_dir)
    else:
        stem = _stem(paths, stem_name)
        paths_out = _save_figure(paths, fig, stem, plt)
        data_path = save_plot_data(table, stem, data_dir=paths.out_figures_data)

    exp = _export_meta(paths, paths_out, data_path)
    return _meta(
        figure="8-preview",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_sub^0 and ΔP_sub^0.5",
        scenario=f"S = 1.00. ArcGIS symbology mode: {mode}.",
        year=", ".join(str(y) for y in years),
        units="MW",
        extra=exp,
    )
