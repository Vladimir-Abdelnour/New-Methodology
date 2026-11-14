"""Results-revision figures: annual-peak distributions and peak-period Eq. 29.

Figures 23–28 describe the unconstrained annual EV peak. Figures 29–31 use the
independently defined 12:00–8:00 p.m. window from `peak_window` in methodology.yaml.
They read pipeline outputs and county profiles; they do not recompute adoption.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from matplotlib.colors import TwoSlopeNorm

from evload.analysis.manuscript.distributions import (
    HIGH_ADOPTION,
    X_DEFERRAL,
    X_UNMANAGED,
    delay_cdf_table,
    delay_table,
    deferral_x50,
    polygon_peaks,
    reduction_cdf_table,
    x_cdf_table,
)
from evload.figures import data as D
from evload.figures.geo import (
    AK_FIPS,
    HI_FIPS,
    GeoBundle,
    add_usa_panel,
    draw_usa_choropleth,
    layer_has_region,
)
from evload.figures.publication import _meta, _save_figure, _stem
from evload.figures.style import (
    CHARGING_COLOR,
    CMAP_DEFERRAL,
    FIG_H_CHART,
    FIG_W,
    FORECAST_YEARS,
    SMART_X,
    charging_x_label,
    save_plot_data,
)
from evload.metrics.peak_window import peak_window_hours
from evload.paths import Paths


def _peaks(paths: Paths) -> pd.DataFrame:
    energy_path = paths.analysis_tables / "substation_energy_metrics.parquet"
    if energy_path.exists():
        em = pd.read_parquet(
            energy_path,
            columns=["Voronoi_ID", "scenario", "year", "smart_pct", "peak_mw"],
        )
        part = em[np.isclose(em["scenario"].astype(float), HIGH_ADOPTION)].copy()
        part["scenario"] = float(HIGH_ADOPTION)
        return part
    m = D.metrics(paths, scenario=HIGH_ADOPTION, smart_pct=list(SMART_X), year=list(FORECAST_YEARS))
    return polygon_peaks(m)


def _year_colors(plt, n: int):
    cmap = plt.get_cmap("viridis")
    if n <= 1:
        return [cmap(0.5)]
    return [cmap(0.12 + 0.78 * i / (n - 1)) for i in range(n)]


def _style_chart(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)


def fig23_peak_mw_violins(paths: Paths, plt) -> dict:
    """2×3 violins of annual peak EV MW. Log-scale figure 23 plus linear companion."""
    from evload.figures.journal_revision import peak_violin_panels

    peaks = _peaks(paths)
    meta = peak_violin_panels(paths, plt, peaks, log=True)
    peak_violin_panels(paths, plt, peaks, log=True, clean=True)
    peak_violin_panels(paths, plt, peaks, log=False)
    return meta


def fig24_peak_mw_cdf_by_year(paths: Paths, plt) -> dict:
    """Empirical CDF of unmanaged annual peak MW, one curve per year including 2045."""
    from evload.figures.journal_revision import unmanaged_year_cdf

    return unmanaged_year_cdf(paths, plt, _peaks(paths), log=True, complementary=False)


def fig25_peak_mw_cdf_by_x(paths: Paths, plt) -> dict:
    """2050 CDF of peak MW for all five managed fractions."""
    peaks = _peaks(paths)
    cdf = x_cdf_table(peaks, year=2050)
    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    for x in SMART_X:
        g = cdf[np.isclose(cdf["smart_pct"], float(x))].sort_values("peak_mw")
        ax.plot(
            g["peak_mw"],
            100.0 * g["cdf"],
            color=CHARGING_COLOR[float(x)],
            lw=2.1,
            label=charging_x_label(x),
        )
    ax.set_xscale("log")
    ax.set_xlim(max(cdf["peak_mw"].min(), 1e-3), cdf["peak_mw"].max())
    ax.set_ylim(0, 100)
    ax.set_xlabel("Annual peak EV addition (MW)")
    ax.set_ylabel("Share of substations with peak ≤ MW (%)")
    ax.legend(frameon=False, loc="lower right")
    _style_chart(ax)
    fig.tight_layout()
    stem = _stem(paths, "figure_25_peak_mw_cdf_by_x")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(cdf, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="25",
        filename=f"images/{paths_out['png'].name}",
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substations (Voronoi polygons)",
        variable=r"CDF of ΔP_{sub}^{X}",
        scenario="S = 1.00; all five $X$",
        year="2050",
        units="MW; percent of substations",
        extra={"pdf": f"pdf/{paths_out['pdf'].name}", "svg": f"svg/{paths_out['svg'].name}", "plotted_data": f"data/{data_path.name}"},
    )


def fig26_deferral_distributions(paths: Paths, plt) -> dict:
    """CDF of MW reduced at X = 0.50, and CDF of years delayed among unmanaged crossers."""
    peaks = _peaks(paths)
    deferral = deferral_x50(peaks)
    red = reduction_cdf_table(deferral, year=2050)
    delay = delay_table(peaks)
    del_cdf = delay_cdf_table(delay)
    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, FIG_H_CHART))

    ax = axes[0]
    ax.plot(red["reduction_mw"], 100.0 * red["cdf"], color=CHARGING_COLOR[0.50], lw=2.2)
    med = float(red["median_reduction_mw"].iloc[0]) if len(red) else np.nan
    if np.isfinite(med):
        ax.axvline(med, color="#111111", lw=1.2, ls="--")
        ax.text(med, 8.0, f" median {med:.2f} MW", fontsize=8, color="#333333")
    ax.set_xlabel("Peak reduced at $X = 0.50$ vs unmanaged (MW)")
    ax.set_ylabel("Share of substations (%)")
    ax.set_ylim(0, 100)
    _style_chart(ax)

    ax = axes[1]
    greys = plt.get_cmap("Greys")
    thresholds = sorted(del_cdf["threshold_mw"].unique())
    for i, thr in enumerate(thresholds):
        g = del_cdf[np.isclose(del_cdf["threshold_mw"], float(thr))].sort_values("delay_years")
        color = greys(0.35 + 0.6 * i / max(len(thresholds) - 1, 1))
        ax.step(
            g["delay_years"],
            100.0 * g["cdf"],
            where="post",
            color=color,
            lw=2.0,
            label=f"> {thr:g} MW",
        )
    ax.set_xlim(0, 30)
    ax.set_xticks([0, 5, 10, 15, 20, 25, 30])
    ax.set_xticklabels(["0", "5", "10", "15", "20", "25", "avoided"])
    ax.set_ylim(0, 100)
    ax.set_xlabel("Years delayed at $X = 0.50$ (among unmanaged crossers)")
    ax.set_ylabel("Share of unmanaged crossers (%)")
    ax.legend(frameon=False, loc="lower right", fontsize=7)
    _style_chart(ax)
    fig.tight_layout()
    stem = _stem(paths, "figure_26_deferral_x50_distributions")
    paths_out = _save_figure(paths, fig, stem, plt)
    plotted = pd.concat(
        [
            red.assign(panel="reduction_mw"),
            del_cdf.assign(panel="delay_years"),
        ],
        ignore_index=True,
        sort=False,
    )
    data_path = save_plot_data(plotted, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="26",
        filename=f"images/{paths_out['png'].name}",
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substations (Voronoi polygons)",
        variable=r"CDF of ΔP^0 − ΔP^{0.50} and years delayed",
        scenario=r"S = 1.00; $X = 0.50$ vs unmanaged",
        year="2050 (MW); 2025–2050 (delay)",
        units="MW; years",
        extra={"pdf": f"pdf/{paths_out['pdf'].name}", "svg": f"svg/{paths_out['svg'].name}", "plotted_data": f"data/{data_path.name}"},
    )


def fig27_normalized_profiles(paths: Paths, plt) -> dict:
    """Per-vehicle weekday/weekend profiles mixed across X, kW/EV."""
    lib = D.evi_library(paths)
    t_hr = np.arange(96) * 0.25

    def _ref(day_type: str, strategy: str) -> np.ndarray:
        g = lib[
            (lib["day_type"] == day_type)
            & (lib["mean_dvmt"] == 35)
            & (lib["temp_c"] == 20)
            & (lib["pev_type"] == "BEV250")
            & (lib["class_dist"] == "Sedan")
            & (lib["strategy"] == strategy)
        ].sort_values("time_index")
        return g["kw_per_ev"].to_numpy(dtype=float)

    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, FIG_H_CHART), sharey=True)
    rows = []
    for ax, day in zip(axes, ("weekday", "weekend")):
        unmanaged = _ref(day, "unmanaged")
        managed = _ref(day, "managed")
        for x in SMART_X:
            mix = (1.0 - float(x)) * unmanaged + float(x) * managed
            ax.plot(t_hr, mix, color=CHARGING_COLOR[float(x)], lw=2.0, label=charging_x_label(x))
            rows.append(
                pd.DataFrame(
                    {
                        "day_type": day,
                        "smart_pct": float(x),
                        "hour": t_hr,
                        "kw_per_ev": mix,
                    }
                )
            )
        peak_u = float(t_hr[int(np.argmax(unmanaged))])
        peak_m = float(t_hr[int(np.argmax(managed))])
        start_h, end_h = peak_window_hours(paths)
        ax.axvspan(start_h, end_h, color="#f4ead0", zorder=0)
        ax.axvline(peak_u, color=CHARGING_COLOR[0.0], ls=":", lw=0.9)
        ax.axvline(peak_m, color=CHARGING_COLOR[1.0], ls=":", lw=0.9)
        ax.set_xlim(0, 24)
        ax.set_xticks([0, 6, 12, 18, 24])
        ax.set_xlabel("Time of day")
        ax.set_ylabel("Per-vehicle charging load (kW/EV)")
        ax.set_title(day.capitalize())
        _style_chart(ax)
    axes[0].legend(frameon=False, fontsize=7, loc="upper left")
    fig.tight_layout()
    stem = _stem(paths, "figure_27_normalized_charging_profiles")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.concat(rows, ignore_index=True), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="27",
        filename=f"images/{paths_out['png'].name}",
        source="data/inputs/evi_pro_library/profiles.parquet",
        geo_unit="Non-geographic (reference EVI-Pro Lite mix)",
        variable=r"(1-X) ℓ^U + X ℓ^M",
        scenario="Reference: 35 mi/day, 20 °C, BEV250, Sedan",
        year="n/a",
        units="kW/EV",
        extra={"pdf": f"pdf/{paths_out['pdf'].name}", "svg": f"svg/{paths_out['svg'].name}", "plotted_data": f"data/{data_path.name}"},
    )


def fig28_x50_deferral_map(paths: Paths, geo: GeoBundle, plt) -> dict:
    """2050 map of MW reduced at X = 0.50 versus unmanaged."""
    peaks = _peaks(paths)
    d = deferral_x50(peaks)
    d = d[d["year"] == 2050].copy()
    layers = geo.voronoi()
    vals = d["reduction_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    vmax = float(np.nanpercentile(np.abs(vals), 90)) if vals.size else 1.0
    vmax = max(vmax, 0.1)
    cmap = plt.get_cmap(CMAP_DEFERRAL).copy()
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)
    fig = plt.figure(figsize=(FIG_W, 5.8))
    gs = fig.add_gridspec(1, 1, left=0.02, right=0.90, top=0.90, bottom=0.08)
    axes = add_usa_panel(fig, gs[0, 0], plt)
    draw_usa_choropleth(
        axes,
        layers,
        d,
        "reduction_mw",
        cmap,
        norm,
        show_ak=layer_has_region(layers, AK_FIPS),
        show_hi=layer_has_region(layers, HI_FIPS),
        value_agg="sum",
    )
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=[axes[0]], fraction=0.03, pad=0.015)
    cbar.set_label("Peak reduced at $X = 0.50$ vs unmanaged (MW)\nSubstation Voronoi polygon")
    stem = _stem(paths, "figure_28_x50_deferral_map")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(
        d[["Voronoi_ID", "unmanaged_mw", "x50_mw", "reduction_mw", "pct_change"]],
        stem,
        data_dir=paths.out_figures_data,
    )
    return _meta(
        figure="28",
        filename=f"images/{paths_out['png'].name}",
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{0} - ΔP_{sub}^{0.50}",
        scenario=r"S = 1.00; $X = 0.50$ vs unmanaged",
        year="2050",
        units="MW",
        extra={"pdf": f"pdf/{paths_out['pdf'].name}", "svg": f"svg/{paths_out['svg'].name}", "plotted_data": f"data/{data_path.name}"},
    )


def _peak_window_tables(paths: Paths) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    tables = paths.root / "analysis" / "tables"
    peaks = pd.read_parquet(tables / "peak_window_by_x_S100.parquet")
    response = pd.read_parquet(tables / "peak_window_national_response_S100.parquet")
    deferral = pd.read_parquet(tables / "peak_window_deferral_x100_S100.parquet")
    return peaks, response, deferral


# (dx, dy) in points, then horizontal and vertical alignment. A single upward
# offset crosses the stroke on the steep limbs: the annual rebound after
# X = 0.50, and the drop into the 12:00–8:00 p.m. window.
_ANNUAL_LABEL_OFFSETS = (
    (0, 11, "center", "bottom"),
    (-9, -8, "right", "top"),
    (0, -11, "center", "top"),
    (9, -8, "left", "top"),
    (-6, 11, "right", "bottom"),
)
_WINDOW_LABEL_OFFSETS = (
    (0, 11, "center", "bottom"),
    (-9, -8, "right", "top"),
    (0, -11, "center", "top"),
    (0, 11, "center", "bottom"),
    (-4, 11, "right", "bottom"),
)


def fig29_annual_vs_peak_window(paths: Paths, plt) -> dict:
    """National % change: all-day EV peak vs 12:00–8:00 p.m. peak-window peak."""
    _, response, _ = _peak_window_tables(paths)
    start_h, end_h = peak_window_hours(paths)
    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, FIG_H_CHART), sharex=True, sharey=True)
    x = response["smart_pct"].to_numpy()
    series = (
        (
            axes[0],
            response["annual_pct_vs_unmanaged"],
            "#606060",
            "Annual EV peak (all hours)",
            _ANNUAL_LABEL_OFFSETS,
        ),
        (
            axes[1],
            response["window_pct_vs_unmanaged"],
            "#8C1D40",
            f"Peak demand hours ({start_h:g}:00–{end_h:g}:00)",
            _WINDOW_LABEL_OFFSETS,
        ),
    )
    plotted = []
    for ax, y, color, title, offsets in series:
        yv = y.to_numpy(dtype=float)
        ax.axhline(0.0, color="#b0b0b0", lw=0.8, zorder=1)
        ax.plot(
            x,
            yv,
            color=color,
            lw=1.7,
            marker="o",
            ms=7.5,
            markerfacecolor=color,
            markeredgecolor="white",
            markeredgewidth=1.6,
            zorder=3,
        )
        for xv, value, (dx, dy, ha, va) in zip(x, yv, offsets):
            ax.annotate(
                f"{value:+.1f}%",
                xy=(xv, value),
                xytext=(dx, dy),
                textcoords="offset points",
                ha=ha,
                va=va,
                fontsize=8,
                color="#222222",
                zorder=4,
            )
        ax.set_xlabel("Managed charging fraction $X$")
        ax.set_ylabel("Change vs unmanaged (%)")
        ax.set_title(title)
        ax.set_xticks(list(SMART_X))
        ax.set_xticklabels([charging_x_label(v) for v in SMART_X], rotation=18, ha="right")
        ax.set_axisbelow(True)
        _style_chart(ax)
        plotted.append(yv)
    vals = np.concatenate(plotted)
    lo = float(np.nanmin(vals))
    hi = float(np.nanmax(vals))
    span = hi - lo
    axes[0].set_ylim(lo - 0.18 * span, hi + 0.24 * span)
    axes[0].set_xlim(-0.06, 1.08)
    fig.tight_layout()
    stem = _stem(paths, "figure_29_annual_vs_peak_window")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(response, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="29",
        filename=f"images/{paths_out['png'].name}",
        source="analysis/tables/peak_window_national_response_S100.parquet",
        geo_unit="National sum of substations (non-map)",
        variable=r"percent change in ΔP vs ΔP^{peak}",
        scenario=r"S = 1.00; all five $X$",
        year="2050",
        units="percent vs unmanaged",
        extra={"pdf": f"pdf/{paths_out['pdf'].name}", "svg": f"svg/{paths_out['svg'].name}", "plotted_data": f"data/{data_path.name}"},
    )


def fig30_peak_window_cdf(paths: Paths, plt) -> dict:
    """2050 CDF of peak-window MW for all five X."""
    cdf = pd.read_parquet(paths.root / "analysis" / "tables" / "peak_window_cdf_by_x_2050_S100.parquet")
    start_h, end_h = peak_window_hours(paths)
    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    for x in SMART_X:
        g = cdf[np.isclose(cdf["smart_pct"], float(x))].sort_values("peak_window_mw")
        ax.plot(
            g["peak_window_mw"],
            100.0 * g["cdf"],
            color=CHARGING_COLOR[float(x)],
            lw=2.1,
            label=charging_x_label(x),
        )
    ax.set_xscale("log")
    ax.set_xlim(max(float(cdf["peak_window_mw"].min()), 1e-3), float(cdf["peak_window_mw"].max()))
    ax.set_ylim(0, 100)
    ax.set_xlabel(f"Peak EV addition during {start_h:g}:00–{end_h:g}:00 (MW)")
    ax.set_ylabel("Share of substations with peak-window load ≤ MW (%)")
    ax.legend(frameon=False, loc="lower right")
    _style_chart(ax)
    fig.tight_layout()
    stem = _stem(paths, "figure_30_peak_window_cdf_by_x")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(cdf, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="30",
        filename=f"images/{paths_out['png'].name}",
        source="analysis/tables/peak_window_cdf_by_x_2050_S100.parquet",
        geo_unit="Substations (Voronoi polygons)",
        variable=r"CDF of ΔP_{sub}^{peak,X}",
        scenario="S = 1.00; all five $X$",
        year="2050",
        units="MW; percent of substations",
        extra={"pdf": f"pdf/{paths_out['pdf'].name}", "svg": f"svg/{paths_out['svg'].name}", "plotted_data": f"data/{data_path.name}"},
    )


def fig31_peak_window_deferral_map(paths: Paths, geo: GeoBundle, plt) -> dict:
    """2050 map of peak-window MW reduced at X = 1.00 versus unmanaged."""
    _, _, d = _peak_window_tables(paths)
    d = d[d["year"] == 2050].copy()
    start_h, end_h = peak_window_hours(paths)
    layers = geo.voronoi()
    vals = d["reduction_window_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    vmax = float(np.nanpercentile(np.abs(vals), 90)) if vals.size else 1.0
    vmax = max(vmax, 0.1)
    cmap = plt.get_cmap(CMAP_DEFERRAL).copy()
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)
    fig = plt.figure(figsize=(FIG_W, 5.8))
    gs = fig.add_gridspec(1, 1, left=0.02, right=0.90, top=0.90, bottom=0.08)
    axes = add_usa_panel(fig, gs[0, 0], plt)
    draw_usa_choropleth(
        axes,
        layers,
        d,
        "reduction_window_mw",
        cmap,
        norm,
        show_ak=layer_has_region(layers, AK_FIPS),
        show_hi=layer_has_region(layers, HI_FIPS),
        value_agg="sum",
    )
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=[axes[0]], fraction=0.03, pad=0.015)
    cbar.set_label(
        f"Peak-period load reduced at $X = 1.00$ vs unmanaged (MW)\n"
        f"{start_h:g}:00–{end_h:g}:00 local; substation Voronoi polygon"
    )
    stem = _stem(paths, "figure_31_peak_window_deferral_map")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(
        d[
            [
                "Voronoi_ID",
                "unmanaged_window_mw",
                "delayed_window_mw",
                "reduction_window_mw",
                "pct_change_window",
                "pct_change_annual",
            ]
        ],
        stem,
        data_dir=paths.out_figures_data,
    )
    return _meta(
        figure="31",
        filename=f"images/{paths_out['png'].name}",
        source="analysis/tables/peak_window_deferral_x100_S100.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{peak,0} - ΔP_{sub}^{peak,1}",
        scenario=r"S = 1.00; $X = 1.00$ vs unmanaged; 12:00–8:00 p.m.",
        year="2050",
        units="MW",
        extra={"pdf": f"pdf/{paths_out['pdf'].name}", "svg": f"svg/{paths_out['svg'].name}", "plotted_data": f"data/{data_path.name}"},
    )


REVISION_FIGURES = ("23", "24", "25", "26", "27", "28", "29", "30", "31")
