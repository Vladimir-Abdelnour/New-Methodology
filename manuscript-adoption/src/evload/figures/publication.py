"""Publication figures from rebuilt methodology outputs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.colors import PowerNorm

from evload.figures import data as D
from evload.figures.geo import (
    AK_FIPS,
    HI_FIPS,
    GeoBundle,
    add_usa_panel,
    draw_usa_choropleth,
    layer_has_region,
)
from evload.figures.style import (
    CMAP_ADOPTION_COUNT,
    CMAP_ADOPTION_RATE,
    CMAP_EDUCATION,
    CMAP_INCENTIVE,
    CMAP_INCOME,
    CMAP_PEAK,
    CMAP_PEAK_CLASSED,
    PEAK_CLASSES,
    COMPARE_YEARS,
    FIG_H_BARS,
    FIG_H_CHART,
    FIG_H_FIVE_MAP,
    FIG_H_FOUR_MAP,
    FIG_H_PROFILES,
    FIG_H_SCURVE,
    FIG_H_SIX_MAP,
    FIG_H_TWELVE_MAP,
    FIG_H_THREE_MAP,
    FIG_W,
    FORECAST_YEARS,
    HIGH_ADOPTION,
    MAIN_ADOPTION_SCENARIOS,
    MAP_YEARS,
    SCENARIO_COLOR,
    SCENARIOS,
    SMART_X,
    TRACT_CURVE_COLORS,
    CHARGING_COLOR,
    apply_style,
    charging_name,
    inspect_count_scale,
    inspect_peak_scale,
    maybe_mpl,
    ratio_sensitive_peak_norm,
    finish_axes,
    finish_colorbar,
    legend_under,
    save_figure,
    save_plot_data,
    scenario_corner_label,
    scenario_series_name,
)
from evload.paths import Paths
from evload.progress import log

CENSUS_REGION = {
    "Northeast": {"09", "23", "25", "33", "34", "36", "42", "44", "50"},
    "Midwest": {"17", "18", "19", "20", "26", "27", "29", "31", "38", "39", "46", "55"},
    "South": {
        "01",
        "05",
        "10",
        "11",
        "12",
        "13",
        "21",
        "22",
        "24",
        "28",
        "37",
        "40",
        "45",
        "47",
        "48",
        "51",
        "54",
    },
    "West": {"02", "04", "06", "08", "15", "16", "30", "32", "35", "41", "49", "53", "56"},
}


def _region_of(state_id: str) -> str:
    sid = str(state_id).zfill(2)
    for name, fips in CENSUS_REGION.items():
        if sid in fips:
            return name
    return "Other"


def _norm(kind: str, vmin: float, vmax: float):
    from matplotlib.colors import LogNorm, Normalize

    if kind == "log":
        return LogNorm(vmin=max(vmin, 1e-9), vmax=max(vmax, vmin * 10.0))
    return Normalize(vmin=vmin, vmax=vmax)


def _colorbar(fig, axes, cmap, norm, label, plt):
    from matplotlib.colors import BoundaryNorm

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=axes, fraction=0.03, pad=0.015)
    if isinstance(norm, BoundaryNorm):
        bounds = np.asarray(norm.boundaries, dtype=float)
        cbar.set_ticks(bounds)
        cbar.ax.set_yticklabels([f"{b:.1f}" for b in bounds])
        cbar.ax.tick_params(labelsize=7)
    cbar.set_label(label)
    return cbar


def _stem(paths: Paths, name: str) -> Path:
    return paths.out_figures_images / name


def _save_figure(paths: Paths, fig, stem: Path, plt) -> dict[str, Path]:
    dpi = getattr(paths, "figure_dpi", None)
    pad = 0.04 if dpi else None
    return save_figure(
        fig,
        stem,
        plt,
        pdf_dir=paths.out_figures_pdf,
        svg_dir=paths.out_figures_svg,
        dpi=dpi,
        pad_inches=pad,
    )


def _export_meta(paths: Paths, paths_out: dict[str, Path], data_path: Path) -> dict:
    return {
        "pdf": f"pdf/{paths_out['pdf'].name}",
        "svg": f"svg/{paths_out['svg'].name}",
        "plotted_data": f"data/{data_path.name}",
    }


def _meta(
    *,
    figure: str,
    filename: str,
    source: str,
    geo_unit: str,
    variable: str,
    scenario: str,
    year: str,
    units: str,
    extra: dict | None = None,
) -> dict:
    out = {
        "figure": figure,
        "filename": filename,
        "source_data": source,
        "geographic_resolution": geo_unit,
        "variable": variable,
        "scenario": scenario,
        "year": year,
        "units": units,
    }
    if extra:
        out.update(extra)
    return out


def _five_scenario_choropleth(
    paths: Paths,
    plt,
    layers,
    table: pd.DataFrame,
    value_col: str,
    *,
    cmap: str,
    norm,
    cbar_label: str,
    stem_name: str,
    geo_unit: str,
    variable: str,
    units: str,
    source: str,
    figure_id: str,
) -> dict:
    fig = plt.figure(figsize=(13.6, 8.15))
    outer = fig.add_gridspec(
        3,
        1,
        height_ratios=[1.0, 1.0, 0.05],
        left=0.012,
        right=0.988,
        top=0.975,
        bottom=0.045,
        hspace=0.14,
    )
    top = outer[0].subgridspec(1, 3, wspace=0.05)
    bottom = outer[1].subgridspec(1, 6, wspace=0.05)
    slots = (top[0, 0], top[0, 1], top[0, 2], bottom[0, 1:3], bottom[0, 3:5])
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)
    for spec, s in zip(slots, SCENARIOS):
        axes = add_usa_panel(
            fig,
            spec,
            plt,
            alaska=show_ak,
            hawaii=show_hi,
            ak_box=[0.0, 0.0, 0.34, 0.32],
            hi_box=[0.36, 0.02, 0.24, 0.18],
        )
        sub = table[np.isclose(table["scenario"].astype(float), float(s))]
        draw_usa_choropleth(
            axes,
            layers,
            sub,
            value_col,
            cmap,
            norm,
            show_ak=show_ak,
            show_hi=show_hi,
            outline_width=0.55,
        )
        axes[0].set_title(scenario_series_name(float(s)), fontsize=12, fontweight="bold", pad=2, color="#111111")
    cax = fig.add_subplot(outer[2])
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    finish_colorbar(fig.colorbar(sm, cax=cax, orientation="horizontal"), label=cbar_label)
    stem = _stem(paths, stem_name)
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(table, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure=figure_id,
        filename=paths_out["png"].name,
        source=source,
        geo_unit=geo_unit,
        variable=variable,
        scenario="S = 0.20, 0.40, 0.60, 0.80, 1.00",
        year="2050",
        units=units,
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def _year_choropleth(
    paths: Paths,
    plt,
    layers,
    table: pd.DataFrame,
    value_col: str,
    years: tuple[int, ...],
    *,
    cmap: str,
    norm,
    cbar_label: str,
    stem_name: str,
    geo_unit: str,
    variable: str,
    units: str,
    source: str,
    figure_id: str,
    scenario_note: str,
    nrows: int = 2,
    ncols: int = 2,
    figsize=None,
    col_headers: list[str] | None = None,
    row_labels: list[str] | None = None,
    panel_key: str = "year",
    panel_values=None,
) -> dict:
    figsize = figsize or (FIG_W, FIG_H_FOUR_MAP)
    fig = plt.figure(figsize=figsize)
    top = 0.96 if col_headers is None else 0.94
    left = 0.06 if row_labels else 0.02
    gs = fig.add_gridspec(nrows, ncols, left=left, right=0.90, top=top, bottom=0.04, wspace=0.04, hspace=0.06)
    conus_axes = []
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)
    if panel_values is None:
        panel_values = [(y,) for y in years]
        panel_key = "year"
    for i, keys in enumerate(panel_values):
        r, c = divmod(i, ncols)
        axes = add_usa_panel(fig, gs[r, c], plt)
        sub = table.copy()
        if panel_key == "year":
            sub = sub[sub["year"] == int(keys[0])]
            corner = str(int(keys[0]))
        elif panel_key == "year_x":
            sub = sub[(sub["year"] == int(keys[0])) & np.isclose(sub["smart_pct"].astype(float), float(keys[1]))]
            corner = str(int(keys[0]))
        else:
            corner = ""
        draw_usa_choropleth(axes, layers, sub, value_col, cmap, norm, show_ak=show_ak, show_hi=show_hi)
        if not row_labels:
            axes[0].text(
                0.98,
                0.97,
                corner,
                transform=axes[0].transAxes,
                ha="right",
                va="top",
                fontsize=10,
                fontweight="bold",
            )
        if row_labels and c == 0:
            axes[0].text(
                -0.04,
                0.5,
                row_labels[r],
                transform=axes[0].transAxes,
                ha="right",
                va="center",
                fontsize=10,
                fontweight="bold",
                rotation=90,
            )
        if col_headers and r == 0:
            axes[0].set_title(col_headers[c], fontsize=11, fontweight="bold", pad=8)
        conus_axes.append(axes[0])
    _colorbar(fig, conus_axes, cmap, norm, cbar_label, plt)
    stem = _stem(paths, stem_name)
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(table, stem, data_dir=paths.out_figures_data)
    year_str = ", ".join(str(y) for y in years)
    return _meta(
        figure=figure_id,
        filename=paths_out["png"].name,
        source=source,
        geo_unit=geo_unit,
        variable=variable,
        scenario=scenario_note,
        year=year_str,
        units=units,
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figure 1–2
# ---------------------------------------------------------------------------


def fig01_adoption_rate(paths: Paths, geo: GeoBundle, plt) -> dict:
    fc = D.forecast(
        paths,
        year=2050,
        columns=["tract_id", "scenario", "scenario_label", "penetration", "EV_count"],
    )
    fc["adoption_rate_pct"] = 100.0 * fc["penetration"]
    layers = geo.tracts()
    norm = _norm("linear", 0.0, 100.0)
    return _five_scenario_choropleth(
        paths,
        plt,
        layers,
        fc,
        "adoption_rate_pct",
        cmap=CMAP_ADOPTION_RATE,
        norm=norm,
        cbar_label="Penetration (%)",
        stem_name="figure_01_ev_adoption_rate_2050",
        geo_unit="Census tract",
        variable=r"100 f_{i,2050}",
        units="percent",
        source="data/outputs/adoption/tract_adoption_forecast.parquet",
        figure_id="1",
    )


def fig02_adoption_counts(paths: Paths, geo: GeoBundle, plt) -> dict:
    fc = D.forecast(
        paths,
        year=2050,
        columns=["tract_id", "scenario", "scenario_label", "EV_count"],
    )
    kind, vmin, vmax = inspect_count_scale(fc["EV_count"].to_numpy())
    layers = geo.tracts()
    norm = _norm(kind, vmin, vmax) if kind == "log" else PowerNorm(gamma=0.5, vmin=0.0, vmax=vmax)
    return _five_scenario_choropleth(
        paths,
        plt,
        layers,
        fc,
        "EV_count",
        cmap=CMAP_ADOPTION_COUNT,
        norm=norm,
        cbar_label="EV count",
        stem_name="figure_02_ev_adoption_counts_2050",
        geo_unit="Census tract",
        variable=r"EV_{i,2050}",
        units="EV counts",
        source="data/outputs/adoption/tract_adoption_forecast.parquet",
        figure_id="2",
    )


# ---------------------------------------------------------------------------
# Figure 3 — logistic S-curves
# ---------------------------------------------------------------------------


def select_representative_tracts(
    features: pd.DataFrame,
    forecast_s: pd.DataFrame,
    historic: pd.DataFrame,
    coords: pd.DataFrame,
    population: pd.DataFrame,
    n: int = 9,
    tract_ids: list[str] | None = None,
) -> pd.DataFrame:
    """Deterministic diverse tract sample. One row per selected tract.

    ``tract_ids`` keeps that order instead of choosing a new sample. The
    logistic-search figures pass the tracts already drawn in the production figure.
    """
    attr_cols = ["tract_id", "state_id", "state_name", "R_i", "K_i_S", "gamma_i_S", "gamma_0"]
    if "y_half" in forecast_s.columns:
        attr_cols.append("y_half")
    attrs = forecast_s.drop_duplicates("tract_id")[attr_cols].copy()
    h24 = historic[historic["year"] == 2024][["tract_id", "penetration", "EV_i_y"]].rename(
        columns={"penetration": "hist_pen_2024", "EV_i_y": "hist_ev_2024"}
    )
    loc = coords.drop_duplicates("tract_id")[["tract_id", "lat", "lon", "aland_m2", "State", "County", "NAME"]]
    pop = population.drop_duplicates("tract_id")
    g = attrs.merge(h24, on="tract_id", how="left").merge(loc, on="tract_id", how="left").merge(pop, on="tract_id", how="left")
    n_hist = historic.groupby("tract_id").size().rename("n_hist")
    g = g.merge(n_hist, on="tract_id", how="left")
    g["region"] = g["state_id"].map(_region_of)
    sqmi = g["aland_m2"] / 2.58998811e6
    g["density"] = np.where(sqmi > 0, g["population"] / sqmi, np.nan)
    g["urban_rural"] = np.where(g["density"] >= 1000, "urban", np.where(g["density"] < 100, "rural", "suburban"))
    if tract_ids is not None:
        wanted = [str(t).zfill(11) for t in tract_ids]
        g = g.copy()
        g["tract_id"] = g["tract_id"].astype(str).str.zfill(11)
        order = {tid: i for i, tid in enumerate(wanted)}
        chosen = g[g["tract_id"].isin(order)].drop_duplicates("tract_id").copy()
        missing = [tid for tid in wanted if tid not in set(chosen["tract_id"])]
        if missing:
            raise KeyError(f"Figure 3 tracts missing from the forecast attributes: {missing}")
        chosen["_ord"] = chosen["tract_id"].map(order)
        return chosen.sort_values("_ord").drop(columns="_ord")
    g = g.dropna(subset=["R_i", "gamma_i_S", "K_i_S", "lat", "lon"])
    valid = g[g["hist_pen_2024"].fillna(0.0).between(0.0, 1.0)]
    enough = valid[valid["n_hist"].fillna(0) >= 5]
    g = enough if len(enough) >= n else valid
    g = g.sort_values("tract_id")

    def _pick(mask, order_col, ascending=False) -> str | None:
        sub = g.loc[mask]
        if sub.empty:
            return None
        sub = sub.sort_values(["tract_id"])
        row = sub.sort_values(order_col, ascending=ascending).iloc[0]
        return str(row["tract_id"])

    picks: list[str] = []

    def add(tid):
        if tid and tid not in picks:
            picks.append(tid)

    add(_pick((g["region"] == "West") & (g["urban_rural"] == "urban") & (g["state_id"] == "06"), "R_i", False))
    add(_pick((g["region"] == "South") & (g["urban_rural"] == "rural"), "R_i", True))
    add(_pick((g["region"] == "Northeast") & (g["urban_rural"] == "urban"), "R_i", False))
    add(_pick((g["region"] == "Midwest") & (g["urban_rural"] == "rural"), "gamma_i_S", False))
    add(_pick((g["region"] == "South") & (g["urban_rural"] == "urban") & (g["state_id"].isin(["12", "13", "48"])), "K_i_S", False))
    add(_pick(g["state_id"].isin(["08", "49", "04"]), "R_i", False))
    add(_pick(g["state_id"].isin(["50", "25", "33"]), "gamma_i_S", True))
    add(_pick(g["state_id"] == "02", "R_i", False) or _pick(g["state_id"] == "15", "R_i", False))
    add(_pick(g["urban_rural"] == "suburban", "hist_pen_2024", True))
    # Fill remaining from quantile bins of R_i × gamma
    if len(picks) < n:
        rest = g[~g["tract_id"].isin(picks)].copy()
        rest["Rbin"] = pd.qcut(rest["R_i"], 3, labels=False, duplicates="drop")
        rest["Gbin"] = pd.qcut(rest["gamma_i_S"], 3, labels=False, duplicates="drop")
        for _, grp in rest.groupby(["Rbin", "Gbin", "region"]):
            add(str(grp.sort_values("tract_id").iloc[len(grp) // 2]["tract_id"]))
            if len(picks) >= n:
                break
    chosen = g[g["tract_id"].isin(picks[:n])].copy()
    chosen = chosen.drop_duplicates("tract_id")
    return chosen


def fig03_s_curves(
    paths: Paths,
    plt,
    *,
    search_label: str | None = None,
    tract_ids: list[str] | None = None,
) -> dict:
    from evload.adoption.logistic import logistic_f
    from evload.paths import load_methodology

    y_half = float(load_methodology(paths)["logistic"]["y_half"])
    features = D.tract_features(paths)
    columns = ["tract_id", "state_id", "state_name", "scenario", "year", "R_i", "K_i_S", "gamma_i_S", "gamma_0", "penetration", "EV_count"]
    if "y_half" in D.forecast_column_names(paths):
        columns.append("y_half")
    fc = D.forecast(paths, columns=columns)
    fc60 = fc[np.isclose(fc["scenario"].astype(float), 0.60)]
    hist = D.historical(paths, columns=["tract_id", "year", "penetration", "EV_i_y", "V_i"])
    coords = D.tract_coords(paths)
    pop = D.tract_population(paths)
    selected = select_representative_tracts(features, fc60, hist, coords, pop, n=9, tract_ids=tract_ids)
    fig, axes = plt.subplots(3, 3, figsize=(FIG_W, FIG_H_SCURVE), sharex=True, sharey=True)
    ymax = 0.0
    plotted_rows = []
    years_hist = np.arange(2010, 2025)
    years_fc = np.linspace(2025.0, 2050.0, 251)
    for ax, (_, row) in zip(axes.ravel(), selected.iterrows()):
        tid = row["tract_id"]
        color = TRACT_CURVE_COLORS[len(plotted_rows) % len(TRACT_CURVE_COLORS)]
        h = hist[hist["tract_id"] == tid].sort_values("year")
        ax.plot(
            h["year"],
            100.0 * h["penetration"],
            color=color,
            lw=2.0,
            marker="o",
            ms=3.5,
            label="Historical",
            zorder=3,
        )
        K = float(row["K_i_S"])
        gamma = float(row["gamma_i_S"])
        half = y_half
        if "y_half" in row.index and np.isfinite(row["y_half"]):
            half = float(row["y_half"])
        elif search_label:
            raise ValueError(f"Tract {tid} has no midpoint for {search_label}")
        f = np.asarray(logistic_f(years_fc, K, gamma, half), dtype=float)
        ax.plot(years_fc, 100.0 * f, color="#8a8a8a", lw=2.0, ls="-", label=search_label or "Forecast", zorder=2)
        ax.axvline(2024.5, color="#bbbbbb", lw=0.8, ls="--")
        ymax = max(ymax, float(h["penetration"].max() if len(h) else 0), float(f.max()), K)
        place = f"{row.get('County', '')}, {row.get('State', row['state_name'])}"
        ax.set_title(f"{place}\n{row['urban_rural']}, {row['region']}", fontsize=8, loc="left")
        rate_note = rf"$R_i$={row['R_i']:.2f}  $\gamma_i$={gamma:.2f}  $K_i$={K:.2f}"
        if "y_half" in row.index and np.isfinite(row["y_half"]):
            rate_note = rf"$R_i$={row['R_i']:.2f}  $\gamma_i$={gamma:.2f}  $y_{{1/2}}$={half:.1f}  $K_i$={K:.2f}"
        ax.text(
            0.98,
            0.04,
            rate_note,
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=6.5,
            color="#333333",
        )
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_linewidth(1.4)
        ax.spines["bottom"].set_linewidth(1.4)
        ax.grid(True, color="#e0e0e0", lw=0.5)
        if ax is axes[0, 0]:
            ax.legend(frameon=False, loc="upper left", fontsize=8)
        plotted_rows.append(
            {
                "tract_id": tid,
                "state_name": row["state_name"],
                "region": row["region"],
                "urban_rural": row["urban_rural"],
                "R_i": row["R_i"],
                "gamma_i_S": gamma,
                "y_half": half,
                "K_i_S": K,
                "hist_pen_2024": row.get("hist_pen_2024"),
                "density": row.get("density"),
                "scenario": 0.60,
            }
        )
    ytop = min(100.0, max(10.0, 105.0 * ymax))
    for ax in axes.ravel():
        ax.set_xlim(2010, 2050)
        ax.set_ylim(0, ytop)
    for ax in axes[-1, :]:
        ax.set_xlabel("Year")
    for ax in axes[:, 0]:
        ax.set_ylabel("EV adoption rate (%)")
    if search_label:
        fig.suptitle(search_label, fontsize=13)
        fig.tight_layout(rect=(0, 0, 1, 0.96))
    else:
        fig.tight_layout()
    stem = _stem(paths, "figure_03_logistic_s_curves")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.DataFrame(plotted_rows), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="3",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/historical_tract_adoption.parquet; tract_adoption_forecast.parquet",
        geo_unit="Selected Census tracts (non-map)",
        variable=r"f_{i,y,S} with historical penetration",
        scenario="S = 0.60",
        year="2010–2050",
        units="EV adoption rate (%)",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figure 4 — socioeconomic
# ---------------------------------------------------------------------------


def fig04_socioeconomic(paths: Paths, geo: GeoBundle, plt) -> dict:
    from matplotlib.colors import Normalize

    from evload.ids import STATE_NAME_TO_FIPS

    features = D.tract_features(paths)
    inc = D.incentive_scores(paths)
    inc["state_id"] = inc["state_name"].map(STATE_NAME_TO_FIPS)

    income = features[["tract_id", "income_index"]].rename(columns={"income_index": "value"})
    edu = features.groupby("county_id", as_index=False)["education_index"].first().rename(
        columns={"education_index": "value"}
    )
    st = inc.dropna(subset=["state_id"])[["state_id", "Score"]].rename(columns={"Score": "value"})

    fig = plt.figure(figsize=(FIG_W + 0.4, 8.8))
    outer = fig.add_gridspec(
        2,
        1,
        height_ratios=[1.0, 1.08],
        left=0.03,
        right=0.90,
        top=0.91,
        bottom=0.08,
        hspace=0.18,
    )
    top = outer[0].subgridspec(1, 4, width_ratios=[1.0, 0.055, 1.0, 0.055], wspace=0.18)
    bot = outer[1].subgridspec(1, 2, width_ratios=[1.0, 0.04], wspace=0.08)

    specs = [
        (
            top[0, 0],
            top[0, 1],
            geo.tracts(),
            income,
            CMAP_INCOME,
            Normalize(0, 1),
            "A. Household income",
            "Income index (tract, 0–1)",
        ),
        (
            top[0, 2],
            top[0, 3],
            geo.counties(),
            edu,
            CMAP_EDUCATION,
            Normalize(0, 1),
            "B. Educational attainment",
            "Education index (county, 0–1)",
        ),
        (
            bot[0, 0],
            bot[0, 1],
            geo.states_layer(),
            st,
            CMAP_INCENTIVE,
            Normalize(0, 100),
            "C. State financial incentives",
            "Incentive score (state, 0–100)",
        ),
    ]
    for map_spec, cb_spec, layers, table, cmap, norm, title, clabel in specs:
        axes = add_usa_panel(fig, map_spec, plt)
        draw_usa_choropleth(
            axes,
            layers,
            table,
            "value",
            cmap,
            norm,
            show_ak=layer_has_region(layers, AK_FIPS),
            show_hi=layer_has_region(layers, HI_FIPS),
        )
        axes[0].set_title(title, fontsize=11, fontweight="bold", pad=6)
        cax = fig.add_subplot(cb_spec)
        sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
        sm.set_array([])
        cbar = fig.colorbar(sm, cax=cax, orientation="vertical")
        cbar.set_label(clabel, fontsize=8)
        cbar.ax.tick_params(labelsize=7)

    stem = _stem(paths, "figure_04_socioeconomic_data")
    paths_out = _save_figure(paths, fig, stem, plt)
    plotted = pd.concat(
        [
            income.assign(panel="A_income", geographic_unit="Census tract", geoid=income["tract_id"]),
            edu.assign(panel="B_education", geographic_unit="County", geoid=edu["county_id"]),
            st.assign(panel="C_incentives", geographic_unit="State", geoid=st["state_id"]),
        ],
        ignore_index=True,
        sort=False,
    )[["panel", "geographic_unit", "geoid", "value"]]
    data_path = save_plot_data(plotted, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="4",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_features.parquet; data/inputs/adoption/ev_incentive_scores.xlsx",
        geo_unit="A: Census tract; B: County; C: State",
        variable=r"r_i^{inc}, r_i^{edu}, state incentive Score",
        scenario="n/a (inputs)",
        year="ACS / incentive table vintage",
        units="A,B: index 0–1; C: score 0–100",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figure 5 — EVI-Pro basis profiles
# ---------------------------------------------------------------------------


def fig05_evi_profiles(paths: Paths, plt) -> dict:
    lib = D.evi_library(paths)
    wd = lib[lib["day_type"] == "weekday"].copy()
    t_hr = np.arange(96) * 0.25

    def _one(df, **filters) -> pd.DataFrame:
        sub = df
        for k, v in filters.items():
            sub = sub[sub[k] == v]
        return sub.sort_values("time_index")

    fig, axes = plt.subplots(2, 3, figsize=(FIG_W, FIG_H_PROFILES), sharex=True, sharey=True)
    axes = axes.ravel()
    plotted = []

    def _style_ax(ax, title):
        ax.set_title(title)
        ax.set_xlim(0, 24)
        ax.set_xticks([0, 6, 12, 18, 24])
        ax.set_xlabel("Time of day")
        ax.set_ylabel("Per-vehicle charging load (kW/EV)")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, color="#e6e6e6", lw=0.5)
        ax.legend(frameon=False, fontsize=7)

    # Daily travel
    ax = axes[0]
    for dvmt, color in zip((25, 35, 45), ("#000000", "#56B4E9", "#CC79A7")):
        g = _one(wd, mean_dvmt=dvmt, temp_c=20, pev_type="BEV250", class_dist="Sedan", strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=1.8, label=f"{dvmt} mi/day")
        plotted.append(g.assign(panel="daily_travel"))
    _style_ax(ax, "Daily travel category")

    # Temperature
    ax = axes[1]
    temps = (-20, -10, 0, 10, 20, 30, 40)
    cmap = plt.cm.YlOrRd
    for i, temp in enumerate(temps):
        g = _one(wd, mean_dvmt=35, temp_c=temp, pev_type="BEV250", class_dist="Sedan", strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=cmap(0.25 + 0.7 * i / (len(temps) - 1)), lw=1.5, label=f"{temp} °C")
        plotted.append(g.assign(panel="temperature"))
    _style_ax(ax, "Temperature category")
    ax.legend(frameon=False, fontsize=6, ncol=2)

    # Range
    ax = axes[2]
    # Blue / green / vermillion are reserved for Regular / Smart 50% / Smart 100%
    # and must not label range archetypes, vehicle class, or day type.
    for z, color in zip(("PHEV20", "PHEV50", "BEV100", "BEV250"), ("#E69F00", "#56B4E9", "#CC79A7", "#000000")):
        g = _one(wd, mean_dvmt=35, temp_c=20, pev_type=z, class_dist="Sedan", strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=1.8, label=z)
        plotted.append(g.assign(panel="range"))
    _style_ax(ax, "Electric-range archetype")
    ax.text(
        0.02,
        0.98,
        "PHEV20 = PHEV50 and BEV100 = BEV250\nin the stored library (see QA)",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=6,
        color="#444444",
    )

    # Class
    ax = axes[3]
    for cls, color, ls in (("Sedan", "#000000", "-"), ("SUV", "#CC79A7", "--")):
        g = _one(wd, mean_dvmt=35, temp_c=20, pev_type="BEV250", class_dist=cls, strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=1.8, ls=ls, label=cls)
        plotted.append(g.assign(panel="class"))
    _style_ax(ax, "Vehicle class")

    # Regular vs Smart 100% (paper names; library strategies unmanaged/managed)
    ax = axes[4]
    for strat, label, color in (
        ("unmanaged", "Regular", CHARGING_COLOR[0.0]),
        ("managed", "Smart 100%", CHARGING_COLOR[1.0]),
    ):
        g = _one(wd, mean_dvmt=35, temp_c=20, pev_type="BEV250", class_dist="Sedan", strategy=strat)
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=2.0, label=label)
        plotted.append(g.assign(panel="strategy"))
    _style_ax(ax, "Regular versus Smart 100%")

    # Weekday vs weekend
    ax = axes[5]
    we = lib.copy()
    for day, color, ls in (("weekday", "#000000", "-"), ("weekend", "#E69F00", "--")):
        g = _one(we, mean_dvmt=35, temp_c=20, pev_type="BEV250", class_dist="Sedan", strategy="unmanaged", day_type=day)
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=1.8, ls=ls, label=day.capitalize())
        plotted.append(g.assign(panel="day_type"))
    _style_ax(ax, "Weekday versus weekend")

    fig.tight_layout()
    stem = _stem(paths, "figure_05_evi_pro_basis_profiles")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.concat(plotted, ignore_index=True), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="5",
        filename=paths_out["png"].name,
        source="data/inputs/evi_pro_library/profiles.parquet",
        geo_unit="Non-geographic",
        variable=r"l_{θ,d,t}",
        scenario="n/a (basis library)",
        year="n/a",
        units="kW/EV",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figures 6–8 loading maps
# ---------------------------------------------------------------------------


def _peak_table(paths: Paths, scenario: float, years: tuple[int, ...], xs: tuple[float, ...]) -> pd.DataFrame:
    m = D.metrics(paths, year=list(years), scenario=float(scenario), smart_pct=list(xs))
    m = m.copy()
    m["peak_mw"] = m["peak_kw"] / 1e3
    return m


def _shared_peak_norm(table: pd.DataFrame, *, typical_ratio: float = 1.166):
    """Ratio-sensitive scale so a ~17% Smart-vs-Regular shift is visible on maps."""
    vals = table["peak_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals) & (vals > 0)]
    norm = ratio_sensitive_peak_norm(vals, typical_ratio=typical_ratio)
    return norm, "midlog", float(norm.vmin), float(norm.vmax)


def fig06_smart100_maps(paths: Paths, geo: GeoBundle, plt, peak_norm=None, peak_table=None) -> dict:
    years = MAP_YEARS
    table = peak_table if peak_table is not None else _peak_table(paths, HIGH_ADOPTION, years, (1.0,))
    table = table[np.isclose(table["smart_pct"].astype(float), 1.0)]
    layers = geo.voronoi()
    if peak_norm is None:
        peak_norm, *_ = _shared_peak_norm(table)
    return _year_choropleth(
        paths,
        plt,
        layers,
        table,
        "peak_mw",
        years,
        cmap=CMAP_PEAK,
        norm=peak_norm,
        cbar_label="Annual peak EV power increase (MW)\nSubstation Voronoi polygon (ratio-sensitive scale)",
        stem_name="figure_06_smart100_peak_maps",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{1}",
        units="MW",
        source="data/outputs/metrics/substation_metrics.parquet",
        figure_id="6",
        scenario_note="S = 1.00, Smart 100% (X = 1.00).",
        figsize=(FIG_W, FIG_H_SIX_MAP),
        nrows=2,
        ncols=3,
        panel_key="year",
        panel_values=[(y,) for y in years],
    )


def fig07_regular_maps(paths: Paths, geo: GeoBundle, plt, peak_norm=None, peak_table=None) -> dict:
    # Compact layout is in journal_revision. Imported here so this module stays
    # the figure registry without a circular import at load time.
    from evload.figures.journal_revision import unmanaged_peak_maps, unmanaged_peak_maps_three_year

    years = MAP_YEARS
    table = peak_table if peak_table is not None else _peak_table(paths, HIGH_ADOPTION, years, (0.0,))
    table = table[np.isclose(table["smart_pct"].astype(float), 0.0)]
    meta = unmanaged_peak_maps(paths, geo, plt, table, norm=peak_norm)
    unmanaged_peak_maps_three_year(paths, geo, plt, table)
    return meta


def fig08_regular_vs_smart50(paths: Paths, geo: GeoBundle, plt) -> dict:
    """Regular vs Smart 50% peak MW, 6 years × 2 columns."""
    years = COMPARE_YEARS
    xs = (0.0, 0.5)
    smart_to_regular = 0.72  # median Smart 50% / Regular across years
    table = _peak_table(paths, HIGH_ADOPTION, years, xs)
    layers = geo.voronoi()
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)

    row_norms: dict[int, object] = {}
    for year in years:
        vals = table.loc[table["year"] == int(year), "peak_mw"].to_numpy(dtype=float)
        row_norms[int(year)] = ratio_sensitive_peak_norm(
            vals, typical_ratio=1.0 / smart_to_regular
        )

    fig = plt.figure(figsize=(FIG_W, FIG_H_TWELVE_MAP))
    gs = fig.add_gridspec(
        len(years), 2, left=0.06, right=0.88, top=0.94, bottom=0.04, wspace=0.04, hspace=0.06
    )
    headers = ["Regular", "Smart 50%"]
    ref_axes = []
    for r, year in enumerate(years):
        norm = row_norms[int(year)]
        for c, x in enumerate(xs):
            axes = add_usa_panel(fig, gs[r, c], plt)
            sub = table[
                (table["year"] == int(year)) & np.isclose(table["smart_pct"].astype(float), float(x))
            ]
            draw_usa_choropleth(axes, layers, sub, "peak_mw", CMAP_PEAK, norm, show_ak=show_ak, show_hi=show_hi)
            if r == 0:
                axes[0].set_title(headers[c], fontsize=11, fontweight="bold", pad=8)
            if c == 0:
                axes[0].text(
                    -0.04, 0.5, str(year), transform=axes[0].transAxes,
                    ha="right", va="center", fontsize=10, fontweight="bold", rotation=90,
                )
            if r == len(years) // 2 and c == 1:
                ref_axes = axes

    _colorbar(
        fig,
        ref_axes,
        CMAP_PEAK,
        row_norms[int(years[len(years) // 2])],
        "Annual peak EV power increase (MW)\n"
        "(ratio-sensitive scale; resets each year — compare columns within a row)",
        plt,
    )

    stem = _stem(paths, "figure_08_regular_vs_smart50")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(table, stem, data_dir=paths.out_figures_data)
    exp = _export_meta(paths, paths_out, data_path)
    return _meta(
        figure="8",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{0} and ΔP_{sub}^{0.5}",
        scenario="S = 1.00. Columns: Regular, Smart 50%. Per-year ratio-sensitive scale.",
        year=", ".join(str(y) for y in years),
        units="MW",
        extra=exp,
    )


def fig08_comparison_5x2(paths: Paths, geo: GeoBundle, plt) -> dict:
    return fig08_regular_vs_smart50(paths, geo, plt)


def _voronoi_charging_delta(m: pd.DataFrame, smart_x: float) -> pd.DataFrame:
    """Per Voronoi polygon: regular vs smart MW, reduction, increase, and pct change."""
    keys = ["Voronoi_ID", "STATE", "year"]
    reg = m[np.isclose(m["smart_pct"], 0.0)][keys + ["peak_mw"]].rename(columns={"peak_mw": "regular_mw"})
    smt = m[np.isclose(m["smart_pct"], float(smart_x))][keys + ["peak_mw"]].rename(columns={"peak_mw": "smart_mw"})
    d = reg.merge(smt, on=keys, how="inner")
    d = d.groupby(["Voronoi_ID", "year"], as_index=False)[["regular_mw", "smart_mw"]].sum()
    d = d[(d["regular_mw"] > 0) & np.isfinite(d["smart_mw"])].copy()
    d["reduction_mw"] = d["regular_mw"] - d["smart_mw"]
    d["increase_mw"] = d["smart_mw"] - d["regular_mw"]
    d["pct_change"] = 100.0 * (d["smart_mw"] - d["regular_mw"]) / d["regular_mw"]
    return d


def _voronoi_pct_change(m: pd.DataFrame, smart_x: float) -> pd.DataFrame:
    """Percent change vs Regular, aggregated to one row per Voronoi_ID."""
    return _voronoi_charging_delta(m, smart_x)[["Voronoi_ID", "year", "pct_change"]]


def _mw_tick(v: float) -> str:
    """Quantile breaks are irregular and span 0.00 to ~500 MW; scale the precision."""
    v = float(v)
    if v >= 100:
        return f"{v:.0f}"
    if v >= 10:
        return f"{v:.1f}"
    return f"{v:.2f}"


def _quantile_class_norm(values: np.ndarray, cmap_name: str, plt, n_classes: int = 8):
    """Equal-count (quantile) class breaks.

    The Smart-vs-Regular ratio is a narrow band far from zero, so any linear
    symmetric scale collapses to one saturated colour. Quantile classes put an
    equal share of substations in each colour and make the spatial pattern legible.
    """
    from matplotlib.colors import BoundaryNorm

    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    qs = np.linspace(0.0, 100.0, n_classes + 1)
    bounds = np.unique(np.percentile(v, qs)) if v.size else np.linspace(0.0, 1.0, n_classes + 1)
    if bounds.size < 3:
        bounds = np.linspace(float(np.min(v)), float(np.max(v)) + 1e-9, n_classes + 1)
    cmap = plt.get_cmap(cmap_name, len(bounds) - 1)
    return cmap, BoundaryNorm(bounds, ncolors=cmap.N, clip=True), bounds


def fig08_smart100_peak_pct_change(paths: Paths, geo: GeoBundle, plt) -> dict:
    """Additional peak MW from Smart 100% vs Regular, by year.

    Percent change vs Regular is nearly time-invariant (EV count cancels in the
    ratio), so these panels map the incremental MW ``Smart 100% − Regular`` —
    the quantity that grows with adoption and varies spatially each year.
    """
    years = COMPARE_YEARS
    m = _peak_table(paths, HIGH_ADOPTION, years, (0.0, 1.0))
    d = _voronoi_charging_delta(m, 1.0)
    pool = d.loc[d["increase_mw"] > 0, "increase_mw"].to_numpy()
    cmap, norm, bounds = _quantile_class_norm(pool, CMAP_PEAK_CLASSED, plt, n_classes=PEAK_CLASSES)
    layers = geo.voronoi()
    panel_values = [(y,) for y in years]
    meta = _year_choropleth(
        paths,
        plt,
        layers,
        d,
        "increase_mw",
        years,
        cmap=cmap,
        norm=norm,
        cbar_label=(
            r"Additional annual peak EV power, Smart 100% vs Regular (MW)"
            "\n(equal-count classes; grows with adoption)"
        ),
        stem_name="figure_08_smart100_peak_increase_mw",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{1} - ΔP_{sub}^{0}",
        units="MW",
        source="data/outputs/metrics/substation_metrics.parquet",
        figure_id="8S",
        scenario_note="S = 1.00. Incremental peak MW (Smart 100% minus Regular).",
        nrows=2,
        ncols=3,
        figsize=(FIG_W, FIG_H_SIX_MAP),
        panel_key="year",
        panel_values=panel_values,
    )
    return meta


# ---------------------------------------------------------------------------
# Figure 9 — violins
# ---------------------------------------------------------------------------


def fig09_violins(paths: Paths, plt) -> dict:
    """Distribution of Smart 100% vs Regular peak change (%), same unit as Figure 8S.

    One substation is one Voronoi polygon, so the ratio is taken per polygon
    from summed MW. Pairing on Voronoi_ID+STATE instead would count the 1,109
    polygons that straddle a state line more than once and compute each slice's
    ratio against a partial peak.
    """
    m = _peak_table(paths, HIGH_ADOPTION, (2050,), (0.0, 1.0))
    pct = _voronoi_pct_change(m, 1.0)["pct_change"].to_numpy()
    pct = pct[np.isfinite(pct)]

    fig, ax = plt.subplots(figsize=(FIG_W * 0.72, FIG_H_CHART))
    ax.hist(
        pct,
        bins=40,
        weights=np.ones_like(pct) / max(len(pct), 1),
        color=CHARGING_COLOR[1.0],
        alpha=0.88,
        edgecolor="white",
        linewidth=0.4,
    )
    med = float(np.median(pct))
    q1, q3 = float(np.percentile(pct, 25)), float(np.percentile(pct, 75))
    ax.axvline(med, color="#111111", lw=2.0, label=f"Median {med:.1f}%")
    ax.axvline(q1, color="#555555", lw=1.0, ls="--", label=f"IQR {q1:.1f}–{q3:.1f}%")
    ax.axvline(q3, color="#555555", lw=1.0, ls="--")
    ax.set_xlabel("Peak change, Smart 100% vs Regular (%)")
    ax.set_ylabel("Share of substations")
    ax.legend(frameon=False, loc="upper left")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, axis="y", color="#e0e0e0", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_09_substation_peak_violins")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.DataFrame({"year": 2050, "scenario": 1.0, "pct_change": pct}), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="9",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Individual substations (non-map)",
        variable=r"percent change X=1 vs X=0",
        scenario="S = 1.00; Smart 100% vs Regular",
        year="2050",
        units="percent",
        extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figure 10
# ---------------------------------------------------------------------------


def fig10a_participation(paths: Paths, plt) -> dict:
    rows = []
    for s in SCENARIOS:
        m = D.metrics(paths, year=2050, scenario=float(s), smart_pct=list(SMART_X))
        m["peak_mw"] = m["peak_kw"] / 1e3
        # One row per substation and X (Voronoi_ID+STATE is unique).
        base = (
            m[np.isclose(m["smart_pct"], 0.0)]
            .drop_duplicates(["Voronoi_ID", "STATE"])
            .set_index(["Voronoi_ID", "STATE"])["peak_mw"]
        )
        for x in SMART_X:
            cur = (
                m[np.isclose(m["smart_pct"], float(x))]
                .drop_duplicates(["Voronoi_ID", "STATE"])
                .set_index(["Voronoi_ID", "STATE"])["peak_mw"]
            )
            aligned = pd.concat([base.rename("p0"), cur.rename("px")], axis=1).fillna(0.0)
            # Signed as a change relative to Regular so that every figure in the
            # set reads the same way: negative = the managed case lowers the peak.
            change_gw = float((aligned["px"] - aligned["p0"]).sum()) / 1e3
            med_pct = float(np.nanmedian(np.where(aligned["p0"] > 0, 100.0 * (aligned["px"] - aligned["p0"]) / aligned["p0"], np.nan)))
            rows.append(
                {
                    "scenario": s,
                    "smart_pct": float(x),
                    "peak_change_gw": change_gw,
                    "peak_reduction_gw": -change_gw,
                    "median_pct_change": med_pct,
                    "n_substations": int(len(aligned)),
                }
            )
    out = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(FIG_W * 0.72, FIG_H_CHART))
    for s in SCENARIOS:
        g = out[np.isclose(out["scenario"], s)].sort_values("smart_pct")
        ax.plot(
            g["smart_pct"],
            g["peak_change_gw"],
            color=SCENARIO_COLOR[s],
            lw=2.2,
            marker="o",
            ms=5,
            label=scenario_corner_label(s),
        )
    ax.set_xticks(list(SMART_X))
    ax.set_xticklabels([charging_name(x) for x in SMART_X], rotation=15, ha="right")
    ax.set_xlabel("Managed charging participation $X$")
    ax.set_ylabel("Change in aggregate non-coincident substation\npeak EV load vs Regular (GW)")
    ax.axhline(0.0, color="#888888", lw=0.8)
    ax.legend(frameon=False, title="Adoption scenario")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_10a_managed_charging_participation")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(out, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="10A",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="National sum of substations (non-map)",
        variable=r"∑(ΔP_sub^X − ΔP_sub^0) non-coincident",
        scenario="S = 0.20–1.00",
        year="2050",
        units="GW",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig10b_deferral_map(paths: Paths, geo: GeoBundle, plt) -> dict:
    from matplotlib.colors import TwoSlopeNorm

    d = D.deferral(paths, year=2050, scenario=HIGH_ADOPTION)
    d["deferral_mw"] = d["peak_deferral_kw"] / 1e3
    d = d.groupby("Voronoi_ID", as_index=False).agg(
        deferral_mw=("deferral_mw", "sum"),
        peak_regular=("peak_regular", "sum"),
        peak_smart100=("peak_smart100", "sum"),
    )
    d["peak_deferral_pct"] = np.where(
        d["peak_regular"] > 0,
        100.0 * (d["peak_smart100"] - d["peak_regular"]) / d["peak_regular"],
        np.nan,
    )
    d["peak_increase_mw"] = np.maximum(-d["deferral_mw"], 0.0)
    layers = geo.voronoi()
    vals = d["deferral_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    vmax = float(np.nanpercentile(np.abs(vals), 90)) if vals.size else 1.0
    vmax = max(vmax, 0.1)
    cmap = plt.get_cmap("RdBu_r").copy()
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)
    fig = plt.figure(figsize=(FIG_W, 5.8))
    gs = fig.add_gridspec(1, 1, left=0.02, right=0.90, top=0.90, bottom=0.08)
    axes = add_usa_panel(fig, gs[0, 0], plt)
    draw_usa_choropleth(
        axes,
        layers,
        d,
        "deferral_mw",
        cmap,
        norm,
        show_ak=layer_has_region(layers, AK_FIPS),
        show_hi=layer_has_region(layers, HI_FIPS),
        value_agg="sum",
    )
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=[axes[0]], fraction=0.03, pad=0.015)
    cbar.set_label("Peak deferral potential (MW)\nSubstation Voronoi polygon")
    stem = _stem(paths, "figure_10b_peak_deferral_map")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(
        d[["Voronoi_ID", "deferral_mw", "peak_increase_mw", "peak_deferral_pct"]],
        stem,
        data_dir=paths.out_figures_data,
    )
    return _meta(
        figure="10B",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_deferral.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{deferral,sub}",
        scenario="S = 1.00, Regular vs Smart 100%",
        year="2050",
        units="MW",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figures 11–15
# ---------------------------------------------------------------------------


def fig11_national_trajectories(paths: Paths, plt) -> dict:
    fc = D.forecast(paths, columns=["scenario", "scenario_label", "year", "EV_count", "V_i_y"])
    nat = D.national_adoption_rate(fc)
    hist = D.historical(paths, columns=["year", "EV_i_y", "V_i"])
    hnat = D.national_historic_rate(hist)
    fig, ax = plt.subplots(figsize=(FIG_W * 0.82, 4.5))
    ax.plot(hnat["year"], hnat["adoption_pct"], color="#111111", lw=2.2, label="History")
    ax.axvline(2024.5, color="#bbbbbb", ls="--", lw=0.8)
    for s in SCENARIOS:
        g = nat[np.isclose(nat["scenario"], s)].sort_values("year")
        ax.plot(
            g["year"],
            g["adoption_pct"],
            color=SCENARIO_COLOR[s],
            lw=2.2,
            marker="o",
            ms=4,
            label=scenario_series_name(s),
        )
    ax.set_xlabel("Year")
    ax.set_ylabel("Adoption (%)")
    ax.set_xlim(2010, 2052)
    ax.set_ylim(0, 100)
    finish_axes(ax, grid="both")
    legend_under(ax, ncol=6)
    fig.subplots_adjust(left=0.08, right=0.98, top=0.96, bottom=0.22)
    stem = _stem(paths, "figure_11_national_adoption_trajectories")
    paths_out = _save_figure(paths, fig, stem, plt)
    plotted = pd.concat(
        [
            hnat.assign(series="historical", scenario=np.nan),
            nat[["year", "scenario", "adoption_pct", "EV_count", "V"]].assign(series="forecast"),
        ],
        ignore_index=True,
        sort=False,
    )
    data_path = save_plot_data(plotted, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="11",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_adoption_forecast.parquet; historical_tract_adoption.parquet",
        geo_unit="National (sum of Census tracts)",
        variable="National EV adoption rate",
        scenario="S20, S40, S60, S80, S100",
        year="2010–2050",
        units="EV adoption (%)",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig12_eapi_scatter(paths: Paths, plt) -> dict:
    fc = D.forecast(
        paths,
        year=2050,
        columns=["tract_id", "scenario", "R_i", "penetration"],
    )
    fc["f_2050_pct"] = 100.0 * fc["penetration"]
    fig = plt.figure(figsize=(12.4, 3.7))
    gs = fig.add_gridspec(1, 6, width_ratios=[1, 1, 1, 1, 1, 0.05], wspace=0.22, left=0.06, right=0.96, top=0.88, bottom=0.16)
    axes = [fig.add_subplot(gs[0, 0])]
    axes.extend(fig.add_subplot(gs[0, i], sharex=axes[0], sharey=axes[0]) for i in range(1, 5))
    plotted = []
    hb = None
    for ax, s in zip(axes, SCENARIOS):
        g = fc[np.isclose(fc["scenario"], s)]
        hb = ax.hexbin(g["R_i"], g["f_2050_pct"], gridsize=45, cmap="YlGnBu", mincnt=1, linewidths=0, rasterized=True)
        ax.set_title(scenario_series_name(s), fontsize=11)
        ax.set_xlabel("EAP index")
        finish_axes(ax)
        plotted.append(g[["tract_id", "scenario", "R_i", "f_2050_pct"]])
    for ax in axes[1:]:
        ax.tick_params(labelleft=False)
    axes[0].set_ylabel("2050 adoption (%)")
    finish_axes(axes[0])
    cax = fig.add_subplot(gs[0, 5])
    finish_colorbar(fig.colorbar(hb, cax=cax), label="Tracts")
    stem = _stem(paths, "figure_12_eapi_vs_2050_adoption")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.concat(plotted, ignore_index=True), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="12",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_adoption_forecast.parquet",
        geo_unit="Individual Census tracts (non-map)",
        variable=r"R_i vs f_{i,2050}",
        scenario="S = 0.20–1.00",
        year="2050",
        units="EAPI 0–1; adoption %",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig13_peak_vs_energy(paths: Paths, plt) -> dict:
    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=[0.0, 1.0])
    m = m[m["peak_kw"] > 0].copy()
    m["peak_mw"] = m["peak_kw"] / 1e3
    m["energy_gwh"] = m["annual_kwh"] / 1e6
    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, 4.6), sharex=True, sharey=True)
    plotted = []
    for ax, x, title in ((axes[0], 0.0, "Regular"), (axes[1], 1.0, "Smart 100%")):
        g = m[np.isclose(m["smart_pct"], x)]
        hb = ax.hexbin(
            g["energy_gwh"],
            g["peak_mw"],
            gridsize=50,
            cmap="YlOrRd",
            mincnt=1,
            linewidths=0,
            xscale="log",
            yscale="log",
            rasterized=True,
        )
        ax.set_title(title, fontweight="bold")
        ax.set_xlabel(r"Annual energy throughput increase $\Delta E_{sub}^{X}$ (GWh)")
        ax.set_ylabel(r"Annual peak power increase $\Delta P_{sub}^{X}$ (MW)")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        plotted.append(g[["Voronoi_ID", "STATE", "SERVICE", "smart_pct", "peak_mw", "energy_gwh"]])
    fig.colorbar(hb, ax=axes.tolist(), fraction=0.03, pad=0.02, label="Substation count")
    fig.subplots_adjust(left=0.08, right=0.92, top=0.93, bottom=0.14, wspace=0.12)
    stem = _stem(paths, "figure_13_peak_vs_energy")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.concat(plotted, ignore_index=True), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="13",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Individual substations (non-map)",
        variable=r"ΔE_{sub}^{X} vs ΔP_{sub}^{X}",
        scenario="S = 1.00; Regular and Smart 100%",
        year="2050",
        units="GWh, MW",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig14_priority(paths: Paths, plt) -> dict:
    from evload.figures.labels import (
        substation_label,
        substation_names,
        utility_label,
        utility_names,
        voronoi_pt_key,
    )

    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=[0.0, 1.0])
    m["peak_mw"] = m["peak_kw"] / 1e3
    reg = m[np.isclose(m["smart_pct"], 0.0)][["Voronoi_ID", "STATE", "SERVICE", "peak_mw", "EV_count"]].rename(columns={"peak_mw": "regular_mw"})
    smt = m[np.isclose(m["smart_pct"], 1.0)][["Voronoi_ID", "STATE", "SERVICE", "peak_mw"]].rename(columns={"peak_mw": "smart100_mw"})
    sub = reg.merge(smt, on=["Voronoi_ID", "STATE", "SERVICE"], how="inner")
    names = substation_names(paths)
    sub["hifld_id"] = sub["Voronoi_ID"].map(voronoi_pt_key)
    if not names.empty:
        sub = sub.merge(names, on="hifld_id", how="left")
    top_sub = sub.nlargest(20, "regular_mw").sort_values("regular_mw")
    top_sub["label"] = top_sub.apply(substation_label, axis=1)

    util_s = (
        sub.groupby("SERVICE", as_index=False)
        .agg(regular_mw=("regular_mw", "sum"), smart100_mw=("smart100_mw", "sum"), n=("Voronoi_ID", "nunique"), states=("STATE", lambda s: ",".join(sorted(set(s)))))
    )
    unames = utility_names(paths)
    if not unames.empty:
        util_s = util_s.merge(unames, on="SERVICE", how="left")
    top_u = util_s.nlargest(20, "regular_mw").sort_values("regular_mw")
    top_u["label"] = top_u.apply(utility_label, axis=1)

    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, FIG_H_BARS), sharex=False)
    y = np.arange(len(top_sub))
    h = 0.38
    axes[0].barh(y - h / 2, top_sub["regular_mw"], height=h, color=CHARGING_COLOR[0.0], label="Regular")
    axes[0].barh(y + h / 2, top_sub["smart100_mw"], height=h, color=CHARGING_COLOR[1.0], label="Smart 100%")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(top_sub["label"], fontsize=6.5)
    axes[0].set_xlabel("Annual peak EV power increase (MW)")
    axes[0].set_title("A. Top 20 substations")
    axes[0].legend(frameon=False, loc="lower right")

    y = np.arange(len(top_u))
    axes[1].barh(y - h / 2, top_u["regular_mw"], height=h, color=CHARGING_COLOR[0.0], label="Regular")
    axes[1].barh(y + h / 2, top_u["smart100_mw"], height=h, color=CHARGING_COLOR[1.0], label="Smart 100%")
    axes[1].set_yticks(y)
    axes[1].set_yticklabels(top_u["label"], fontsize=6.5)
    axes[1].set_xlabel("Annual peak EV power increase (MW)")
    axes[1].set_title("B. Top 20 utilities")
    axes[1].legend(frameon=False, loc="lower right")
    for ax in axes:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, axis="x", color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_14_priority_substations_utilities")
    paths_out = _save_figure(paths, fig, stem, plt)
    plotted = pd.concat(
        [
            top_sub.assign(level="substation"),
            top_u.assign(level="utility", Voronoi_ID=pd.NA),
        ],
        ignore_index=True,
        sort=False,
    )
    data_path = save_plot_data(plotted, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="14",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substation / utility",
        variable=r"ΔP_{sub}^{X} ranked",
        scenario="S = 1.00; Regular and Smart 100%",
        year="2050",
        units="MW",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig15_exceedance(paths: Paths, plt) -> dict:
    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=list(SMART_X))
    m["peak_mw"] = m["peak_kw"] / 1e3
    m = m.groupby(["Voronoi_ID", "smart_pct"], as_index=False)["peak_mw"].sum()
    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    rows = []
    from evload.figures.style import CHARGING_COLOR

    for x in SMART_X:
        vals = np.sort(m.loc[np.isclose(m["smart_pct"], float(x)), "peak_mw"].to_numpy())[::-1]
        vals = vals[np.isfinite(vals)]
        pct = 100.0 * np.arange(1, len(vals) + 1) / len(vals)
        ax.plot(pct, vals, color=CHARGING_COLOR[float(x)], lw=2.0, label=charging_name(x))
        rows.append(pd.DataFrame({"smart_pct": x, "exceedance_pct": pct, "peak_mw": vals}))
    ax.set_yscale("log")
    ax.set_xlim(0, 100)
    ax.set_xlabel("Percentage of modeled substations exceeding the corresponding value")
    ax.set_ylabel("Annual peak EV power increase (MW)")
    ax.legend(frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_15_peak_exceedance")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.concat(rows, ignore_index=True), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="15",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Individual substations (non-map)",
        variable=r"ΔP_{sub}^{X} exceedance",
        scenario="S = 1.00; Regular, Smart 25–100%",
        year="2050",
        units="MW",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig10c_participation_pct(paths: Paths, plt) -> dict:
    rows = []
    for s in SCENARIOS:
        m = D.metrics(paths, year=2050, scenario=float(s), smart_pct=list(SMART_X))
        m["peak_mw"] = m["peak_kw"] / 1e3
        base = (
            m[np.isclose(m["smart_pct"], 0.0)]
            .drop_duplicates(["Voronoi_ID", "STATE"])
            .set_index(["Voronoi_ID", "STATE"])["peak_mw"]
        )
        for x in SMART_X:
            cur = (
                m[np.isclose(m["smart_pct"], float(x))]
                .drop_duplicates(["Voronoi_ID", "STATE"])
                .set_index(["Voronoi_ID", "STATE"])["peak_mw"]
            )
            aligned = pd.concat([base.rename("p0"), cur.rename("px")], axis=1).fillna(0.0)
            denom = float(aligned["p0"].sum())
            pct = 100.0 * float((aligned["px"] - aligned["p0"]).sum()) / denom if denom > 0 else np.nan
            rows.append({"scenario": s, "smart_pct": float(x), "pct_change_vs_regular": pct, "n_substations": int(len(aligned))})
    out = pd.DataFrame(rows)
    band = (
        out.groupby("smart_pct", as_index=False)
        .agg(
            median=("pct_change_vs_regular", "median"),
            mean=("pct_change_vs_regular", "mean"),
            ymin=("pct_change_vs_regular", "min"),
            ymax=("pct_change_vs_regular", "max"),
        )
        .sort_values("smart_pct")
    )
    # The five adoption scenarios agree to within a few hundredths of a
    # percentage point, so the ribbon is thinner than the line that covers it.
    # Report its width in the legend rather than leaving an empty swatch.
    max_width = float((band["ymax"] - band["ymin"]).max())
    fig, ax = plt.subplots(figsize=(FIG_W * 0.72, FIG_H_CHART))
    ax.fill_between(
        band["smart_pct"],
        band["ymin"],
        band["ymax"],
        color="#9e9e9e",
        alpha=0.28,
        linewidth=0,
        label=f"Min–max across S = 0.20–1.00 (width $\\leq$ {max_width:.2f} pp)",
        zorder=1,
    )
    ax.plot(
        band["smart_pct"],
        band["median"],
        color="#111111",
        lw=2.4,
        marker="o",
        ms=6,
        label="Median across S",
        zorder=3,
    )
    # Label above every marker: the curve is a V, so "above" is always the open
    # side and never lands on a line segment.
    for _, r in band.iterrows():
        ax.annotate(
            f"{r['median']:+.1f}%",
            xy=(r["smart_pct"], r["median"]),
            xytext=(0, 11),
            textcoords="offset points",
            ha="center",
            fontsize=8.5,
            color="#222222",
        )
    ax.margins(y=0.14)
    ax.set_xticks(list(SMART_X))
    ax.set_xticklabels([charging_name(x) for x in SMART_X], rotation=15, ha="right")
    ax.set_xlabel("Managed charging participation $X$")
    ax.set_ylabel("Change in aggregate non-coincident\nsubstation peak vs Regular (%)")
    ax.axhline(0.0, color="#888888", lw=0.9, zorder=2)
    ax.legend(frameon=False, loc="lower left")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_10c_managed_charging_percent")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(out, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="10C",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="National sum of substations (non-map)",
        variable=r"100(ΔP^X−ΔP^0)/ΔP^0",
        scenario="S = 0.20–1.00",
        year="2050",
        units="percent",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def _best_x_table(paths: Paths, year: int = 2050, scenario: float = HIGH_ADOPTION) -> pd.DataFrame:
    """X* = argmin_X of the polygon's annual peak, one row per Voronoi_ID.

    A Voronoi cell appears once per census state it overlaps, so the polygon's
    load is the sum over those slices. Aggregating before the argmin keeps the
    map, the bar chart, and the deferral map on one definition, and it avoids
    handing the choropleth (which sums numeric columns) several rows per polygon.
    """
    m = D.metrics(paths, year=year, scenario=float(scenario), smart_pct=list(SMART_X))
    m = m.copy()
    m["peak_mw"] = m["peak_kw"] / 1e3
    g = m.groupby(["Voronoi_ID", "smart_pct"], as_index=False).agg(
        peak_mw=("peak_mw", "sum"), EV_count=("EV_count", "sum")
    )
    # Zero peak at every X is unmodeled load (Alaska: EVs allocated, no county
    # profile). idxmin on an all-zero tie would otherwise report Regular.
    modeled = g.groupby("Voronoi_ID")["peak_mw"].transform("max") > 0
    g = g[modeled]
    idx = g.groupby("Voronoi_ID")["peak_mw"].idxmin()
    best = g.loc[idx].copy()
    best["X_star"] = best["smart_pct"]
    return best


def fig16_optimal_participation_map(paths: Paths, geo: GeoBundle, plt) -> dict:
    from matplotlib.colors import BoundaryNorm, ListedColormap

    best = _best_x_table(paths)
    layers = geo.voronoi()
    xs = list(SMART_X)
    colors = [CHARGING_COLOR[x] for x in xs]
    cmap = ListedColormap(colors)
    bounds = [-0.125, 0.125, 0.375, 0.625, 0.875, 1.125]
    norm = BoundaryNorm(bounds, cmap.N)
    fig = plt.figure(figsize=(FIG_W, 5.8))
    gs = fig.add_gridspec(1, 1, left=0.02, right=0.88, top=0.90, bottom=0.10)
    axes = add_usa_panel(fig, gs[0, 0], plt)
    draw_usa_choropleth(
        axes,
        layers,
        best,
        "X_star",
        cmap,
        norm,
        show_ak=layer_has_region(layers, AK_FIPS),
        show_hi=layer_has_region(layers, HI_FIPS),
    )
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=[axes[0]], fraction=0.03, pad=0.015, ticks=xs)
    cbar.ax.set_yticklabels([charging_name(x) for x in xs])
    cbar.set_label(r"Optimal modeled $X_{sub}^{*}$")
    shares = best["X_star"].value_counts(normalize=True).reindex(xs).fillna(0.0)
    share_txt = "; ".join(f"{charging_name(x)} {100*shares.loc[x]:.1f}%" for x in xs)
    stem = _stem(paths, "figure_16_supplementary_optimal_map")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(best[["Voronoi_ID", "X_star", "peak_mw"]], stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="16S",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"X_{sub}^{*}",
        scenario="S = 1.00",
        year="2050",
        units="participation level",
        extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name, "shares": share_txt},
    )


def fig16_xstar_shares(paths: Paths, plt) -> dict:
    best = _best_x_table(paths)
    xs = list(SMART_X)
    counts = best["X_star"].value_counts().reindex(xs).fillna(0)
    n = float(counts.sum())
    share = 100.0 * counts / n if n else counts.astype(float)
    out = pd.DataFrame(
        {
            "smart_pct": xs,
            "charging": [charging_name(x) for x in xs],
            "n_substations": counts.to_numpy(dtype=int),
            "share_pct": share.to_numpy(dtype=float),
        }
    )
    fig, ax = plt.subplots(figsize=(FIG_W * 0.7, FIG_H_CHART * 0.8))
    ax.bar(out["charging"], out["share_pct"], color=[CHARGING_COLOR[x] for x in xs], width=0.72)
    # The result is unanimous, so print n as well: a bare "0.0%" over a flat bar
    # would read as a rounded-down small share rather than an empty category.
    for i, row in out.iterrows():
        ax.text(
            i,
            row["share_pct"] + 1.5,
            f"{row['share_pct']:.1f}%\n$n$ = {int(row['n_substations']):,}",
            ha="center",
            va="bottom",
            fontsize=8.5,
        )
    ax.set_ylabel("Share of substations (%)")
    ax.set_xlabel("Participation $X$ that minimizes annual peak")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, axis="y", color="#e6e6e6", lw=0.5)
    ax.set_ylim(0, 122)
    fig.tight_layout()
    stem = _stem(paths, "figure_16_xstar_shares")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(out, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="16",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substations (non-map)",
        variable=r"share with X_sub^*",
        scenario="S = 1.00",
        year="2050",
        units="percent of substations",
        extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig17_realized_vs_scenario(paths: Paths, plt) -> dict:
    fc = D.forecast(paths, year=2050, columns=["scenario", "scenario_label", "year", "EV_count", "V_i_y", "K_i_S"])
    nat = D.national_adoption_rate(fc)
    rows = []
    for s in SCENARIOS:
        g = nat[np.isclose(nat["scenario"], s)].iloc[0]
        realized = float(g["adoption_pct"])
        rows.append(
            {
                "scenario": s,
                "scenario_label": scenario_series_name(s),
                "intended_national_fraction": 100.0 * s,
                "realized_2050_penetration_pct": realized,
                "gap_pp": 100.0 * s - realized,
            }
        )
    out = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(7.6, 4.2))
    x = np.arange(len(out))
    # Neutral greys: this is target-vs-achieved, not a charging comparison, so it
    # must not borrow the Regular/Smart colours.
    ax.bar(x - 0.18, out["intended_national_fraction"], width=0.36, color="#bdbdbd", label="Scenario target")
    ax.bar(x + 0.18, out["realized_2050_penetration_pct"], width=0.36, color="#4a4a4a", label="Reached in 2050")
    ax.set_xticks(x)
    ax.set_xticklabels(out["scenario_label"])
    ax.set_xlabel("Scenario")
    ax.set_ylabel("Penetration (%)")
    ax.set_ylim(0, 112)
    finish_axes(ax, grid="y")
    legend_under(ax, ncol=2)
    fig.subplots_adjust(left=0.10, right=0.98, top=0.96, bottom=0.22)
    stem = _stem(paths, "figure_17_realized_vs_scenario_2050")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(out, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="17",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_adoption_forecast.parquet",
        geo_unit="National (sum of Census tracts)",
        variable="Intended S vs realized 2050 penetration",
        scenario="S20–S100",
        year="2050",
        units="percent",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig18_saturation_share(paths: Paths, plt) -> dict:
    fc = D.forecast(paths, year=2050, columns=["tract_id", "scenario", "K_i_S"])
    rows = []
    n = fc.drop_duplicates("tract_id").shape[0] if not fc.empty else 0
    for s in SCENARIOS:
        g = fc[np.isclose(fc["scenario"], s)]
        n_sat = int(np.isclose(g["K_i_S"].astype(float), 1.0).sum())
        rows.append(
            {
                "scenario": s,
                "n_tracts": int(len(g)),
                "n_K_eq_1": n_sat,
                "share_K_eq_1": n_sat / len(g) if len(g) else np.nan,
            }
        )
    out = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(FIG_W * 0.65, FIG_H_CHART * 0.8))
    ax.bar(
        [scenario_series_name(s) for s in out["scenario"]],
        100.0 * out["share_K_eq_1"],
        color=[SCENARIO_COLOR[float(s)] for s in out["scenario"]],
    )
    ax.set_xlabel("Adoption scenario")
    ax.set_ylabel("Share of census tracts with $K_i=1$ (%)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, axis="y", color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_18_tract_saturation_K")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(out, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="18",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_adoption_forecast.parquet",
        geo_unit="Census tracts",
        variable=r"share with K_i=1",
        scenario="S20–S100",
        year="2050",
        units="percent of tracts",
        extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name, "n_tracts": n},
    )


def fig19_threshold_crossing(paths: Paths, plt) -> dict:
    years = FORECAST_YEARS
    thresholds = (1.0, 5.0, 10.0, 25.0, 50.0)
    m = D.metrics(paths, year=list(years), scenario=HIGH_ADOPTION, smart_pct=[0.0, 0.5, 1.0])
    m["peak_mw"] = m["peak_kw"] / 1e3
    # One substation = one Voronoi polygon, summed over the census-state slices
    # it straddles; counting raw rows would double-count those substations.
    m = m.groupby(["Voronoi_ID", "year", "smart_pct"], as_index=False)["peak_mw"].sum()
    n_modeled = int(m["Voronoi_ID"].nunique())
    rows = []
    # Thresholds are ordinal, so they get a darkness ramp plus distinct markers
    # rather than the default hue cycle, which would clash with the reserved
    # Regular / Smart 50% / Smart 100% colours naming the panels.
    greys = plt.get_cmap("Greys")
    thr_style = {
        thr: (greys(0.35 + 0.6 * i / (len(thresholds) - 1)), mk)
        for i, (thr, mk) in enumerate(zip(thresholds, ("o", "s", "^", "D", "v")))
    }
    fig, axes = plt.subplots(1, 3, figsize=(FIG_W, FIG_H_CHART), sharey=True)
    plotted_max = 1.0
    for ax, x, title in zip(axes, (0.0, 0.5, 1.0), ("Regular", "Smart 50%", "Smart 100%")):
        part = m[np.isclose(m["smart_pct"], x)]
        for thr in thresholds:
            color, marker = thr_style[thr]
            ys, ns = [], []
            for y in years:
                sub = part[part["year"] == y]
                n = int((sub["peak_mw"] > thr).sum())
                ys.append(y)
                ns.append(n)
                rows.append({"smart_pct": x, "year": y, "threshold_mw": thr, "n_substations": n, "pct": 100.0 * n / n_modeled if n_modeled else np.nan})
            # A zero count has no place on a log axis; leaving it in draws a
            # spurious vertical drop to the axis floor.
            ns_arr = np.asarray(ns, dtype=float)
            ns_plot = np.where(ns_arr > 0, ns_arr, np.nan)
            if np.isfinite(ns_plot).any():
                plotted_max = max(plotted_max, float(np.nanmax(ns_plot)))
            ax.plot(ys, ns_plot, marker=marker, ms=4.5, lw=1.8, color=color, label=f"> {thr:g} MW")
        ax.set_title(title, fontweight="bold")
        ax.set_xlabel("Year")
        # Counts span 0 to ~4x10^4 across thresholds; on a linear axis the 25 MW
        # and 50 MW series sit flat on zero and say nothing.
        ax.set_yscale("log")
        ax.spines["top"].set_visible(False)
        ax.grid(True, which="both", color="#e6e6e6", lw=0.5)
        ax.tick_params(axis="y", labelleft=True)
        ax.set_ylabel("Number of substations")
    # One floor and one ceiling for every panel, including the share axis that
    # is a linear map of the count. sharey alone still lets a panel with a
    # count of 1 sit on the axis spine while its neighbour keeps a gap.
    ymin, ymax = 0.7, plotted_max * 1.35
    for ax in axes:
        ax.set_ylim(ymin, ymax)
        if n_modeled:
            sec = ax.secondary_yaxis(
                "right", functions=(lambda n: 100.0 * n / n_modeled, lambda p: p * n_modeled / 100.0)
            )
            sec.set_ylabel(f"Share of the {n_modeled:,} modeled substations (%)")
    axes[2].legend(frameon=False, fontsize=7, loc="lower right")
    fig.tight_layout()
    stem = _stem(paths, "figure_19_threshold_crossing")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.DataFrame(rows), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="19",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substations",
        variable=r"count of ΔP_sub^X above MW thresholds",
        scenario="S = 1.00; Regular, Smart 50%, Smart 100%",
        year="2025–2050",
        units="count",
        extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name, "n_modeled": n_modeled},
    )


def fig20_pareto(paths: Paths, plt) -> dict:
    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=[0.0, 0.5])
    m["peak_mw"] = m["peak_kw"] / 1e3
    fig, ax = plt.subplots(figsize=(FIG_W * 0.72, FIG_H_CHART))
    rows = []
    styles = {
        0.0: {"color": CHARGING_COLOR[0.0], "ls": "-", "lw": 2.4, "label": "Regular"},
        0.5: {"color": CHARGING_COLOR[0.5], "ls": "--", "lw": 2.0, "label": "Smart 50%"},
    }
    for x, sty in styles.items():
        g = m[np.isclose(m["smart_pct"], x)].sort_values("peak_mw", ascending=False)
        tot = float(g["peak_mw"].sum())
        share = 100.0 * np.arange(1, len(g) + 1) / len(g)
        cum = 100.0 * g["peak_mw"].cumsum().to_numpy() / tot if tot else np.zeros(len(g))
        ax.plot(share, cum, **sty)
        for p in (1, 5, 10, 20):
            n = max(1, int(round(p / 100.0 * len(g))))
            load_share = 100.0 * float(g["peak_mw"].iloc[:n].sum()) / tot if tot else np.nan
            rows.append({"smart_pct": x, "top_pct_substations": p, "share_of_peak_load": load_share})
            if abs(x) < 1e-12:
                ax.plot([p], [load_share], marker="o", color=sty["color"], ms=5, zorder=4)
                ax.annotate(
                    f"top {p}%: {load_share:.0f}%",
                    xy=(p, load_share),
                    xytext=(6, 4 if p < 20 else -12),
                    textcoords="offset points",
                    fontsize=8,
                    color="#333333",
                )
    ax.set_xlabel("Share of substations (ranked by peak EV load, %)")
    ax.set_ylabel("Share of aggregate non-coincident peak EV load (%)")
    ax.legend(frameon=False)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_20_peak_load_pareto")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(pd.DataFrame(rows), stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="20",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substations",
        variable="cumulative share of non-coincident peak EV load",
        scenario="S = 1.00; Regular and Smart 50%",
        year="2050",
        units="percent",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


def fig21_best_x_comparison(paths: Paths, plt) -> dict:
    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=list(SMART_X))
    m["peak_mw"] = m["peak_kw"] / 1e3
    nat = m.groupby("smart_pct", as_index=False)["peak_mw"].sum()
    best_x = float(nat.loc[nat["peak_mw"].idxmin(), "smart_pct"])
    xs = [0.0, best_x, 1.0]
    xs = list(dict.fromkeys(xs))
    fig, ax = plt.subplots(figsize=(FIG_W * 0.65, FIG_H_CHART * 0.8))
    plotted = nat.copy()
    ax.plot(nat["smart_pct"], nat["peak_mw"] / 1e3, color="#333333", lw=2.0, zorder=2)
    for x in xs:
        row = nat[np.isclose(nat["smart_pct"], x)].iloc[0]
        ax.scatter(
            [x],
            [row["peak_mw"] / 1e3],
            s=70,
            zorder=3,
            color=CHARGING_COLOR[float(x)],
            edgecolor="white",
            linewidth=0.8,
            label=f"{charging_name(x)} ({row['peak_mw']/1e3:.1f} GW)",
        )
    ax.set_xticks(list(SMART_X))
    ax.set_xticklabels([charging_name(x) for x in SMART_X], rotation=15, ha="right")
    ax.set_xlabel("Managed charging participation $X$")
    ax.set_ylabel("Aggregate non-coincident substation peak EV load (GW)")
    ax.legend(frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_21_best_participation_comparison")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(plotted, stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="21",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="National sum of substations",
        variable=r"∑ ΔP_sub^X",
        scenario="S = 1.00",
        year="2050",
        units="GW",
        extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name, "best_x": best_x},
    )


def fig22_best_x_deferral_map(paths: Paths, geo: GeoBundle, plt) -> dict:
    from matplotlib.colors import TwoSlopeNorm

    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=[0.0])
    m["peak_mw"] = m["peak_kw"] / 1e3
    z = m.groupby("Voronoi_ID", as_index=False)["peak_mw"].sum().rename(columns={"peak_mw": "regular_mw"})
    best = _best_x_table(paths)[["Voronoi_ID", "X_star", "peak_mw"]].rename(columns={"peak_mw": "best_mw"})
    d = z.merge(best, on="Voronoi_ID", how="inner")
    d["deferral_best_mw"] = d["regular_mw"] - d["best_mw"]
    layers = geo.voronoi()
    vals = d["deferral_best_mw"].to_numpy(dtype=float)
    vals = vals[np.isfinite(vals)]
    vmax = float(np.nanpercentile(np.abs(vals), 95)) if vals.size else 1.0
    vmax = max(vmax, 0.1)
    cmap = plt.get_cmap("RdBu_r").copy()
    norm = TwoSlopeNorm(vmin=-vmax, vcenter=0.0, vmax=vmax)
    fig = plt.figure(figsize=(FIG_W, 5.8))
    gs = fig.add_gridspec(1, 1, left=0.02, right=0.90, top=0.90, bottom=0.08)
    axes = add_usa_panel(fig, gs[0, 0], plt)
    draw_usa_choropleth(axes, layers, d, "deferral_best_mw", cmap, norm, show_ak=layer_has_region(layers, AK_FIPS), show_hi=layer_has_region(layers, HI_FIPS))
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=[axes[0]], fraction=0.03, pad=0.015)
    cbar.set_label("Exploratory best-participation deferral (MW)")
    stem = _stem(paths, "figure_22_best_participation_deferral_map")
    paths_out = _save_figure(paths, fig, stem, plt)
    data_path = save_plot_data(d[["Voronoi_ID", "X_star", "regular_mw", "best_mw", "deferral_best_mw"]], stem, data_dir=paths.out_figures_data)
    return _meta(
        figure="22",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_sub^0 − ΔP_sub^{X*}",
        scenario="S = 1.00; exploratory best X",
        year="2050",
        units="MW",
    extra={"pdf": paths_out["pdf"].name, "svg": paths_out["svg"].name, "plotted_data": data_path.name},
    )


FIGURE_CATALOG = [
    {
        "figure": "1",
        "filename": "images/figure_01_ev_adoption_rate_2050.png",
        "geographic_resolution": "Census tract",
        "variable": r"100 f_{i,2050}",
        "scenario": "S = 0.20, 0.40, 0.60, 0.80, 1.00",
        "year": "2050",
        "units": "percent",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "2",
        "filename": "images/figure_02_ev_adoption_counts_2050.png",
        "geographic_resolution": "Census tract",
        "variable": r"EV_{i,2050}",
        "scenario": "S = 0.20, 0.40, 0.60, 0.80, 1.00",
        "year": "2050",
        "units": "EV counts",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "3",
        "filename": "images/figure_03_logistic_s_curves.png",
        "geographic_resolution": "Selected Census tracts (non-map)",
        "variable": r"f_{i,y,S} with historical penetration",
        "scenario": "S = 0.60",
        "year": "2010–2050",
        "units": "EV adoption rate (%)",
        "source_data": "data/outputs/adoption/historical_tract_adoption.parquet; tract_adoption_forecast.parquet",
    },
    {
        "figure": "4",
        "filename": "images/figure_04_socioeconomic_data.png",
        "geographic_resolution": "A: Census tract; B: County; C: State",
        "variable": r"r_i^{inc}, r_i^{edu}, state incentive Score",
        "scenario": "n/a (inputs)",
        "year": "ACS / incentive table vintage",
        "units": "A,B: index 0–1; C: score 0–100",
        "source_data": "data/outputs/adoption/tract_features.parquet; data/inputs/adoption/ev_incentive_scores.xlsx",
    },
    {
        "figure": "5",
        "filename": "images/figure_05_evi_pro_basis_profiles.png",
        "geographic_resolution": "Non-geographic",
        "variable": r"l_{θ,d,t}",
        "scenario": "n/a (basis library)",
        "year": "n/a",
        "units": "kW/EV",
        "source_data": "data/inputs/evi_pro_library/profiles.parquet",
    },
    {
        "figure": "6",
        "filename": "images/figure_06_smart100_peak_maps.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{1}",
        "scenario": "S = 1.00, Smart 100% (X = 1.00)",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "7",
        "filename": "images/figure_07_regular_peak_maps.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{0}",
        "scenario": "S = 1.00; unmanaged charging, X = 0; shared logarithmic MW scale",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "7b",
        "filename": "images/figure_07_regular_peak_maps_2025_2035_2050.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{0}",
        "scenario": "S = 1.00; unmanaged charging, X = 0; same logarithmic MW scale as figure 7; 600 dpi",
        "year": "2025, 2035, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "8",
        "filename": "images/figure_08_regular_vs_smart50.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{0} and ΔP_{sub}^{0.5}",
        "scenario": "S = 1.00; Regular vs Smart 50%; per-year ratio-sensitive scale",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "8S",
        "filename": "images/figure_08_smart100_peak_increase_mw.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{1} - ΔP_{sub}^{0}",
        "scenario": "S = 1.00; incremental peak MW (Smart 100% minus Regular)",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "9",
        "filename": "images/figure_09_substation_peak_violins.png",
        "geographic_resolution": "Individual substations (non-map)",
        "variable": r"histogram of 100(ΔP^1−ΔP^0)/ΔP^0 with median and IQR",
        "scenario": "S = 1.00; Smart 100% vs Regular",
        "year": "2050",
        "units": "percent",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "10A",
        "filename": "images/figure_10a_managed_charging_participation.png",
        "geographic_resolution": "National sum of substations (non-map)",
        "variable": r"∑(ΔP_sub^X − ΔP_sub^0) non-coincident",
        "scenario": "S = 0.20–1.00",
        "year": "2050",
        "units": "GW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "10B",
        "filename": "images/figure_10b_peak_deferral_map.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{deferral,sub}",
        "scenario": "S = 1.00, Regular vs Smart 100%",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_deferral.parquet",
    },
    {
        "figure": "11",
        "filename": "images/figure_11_national_adoption_trajectories.png",
        "geographic_resolution": "National (sum of Census tracts)",
        "variable": "National EV adoption rate",
        "scenario": "S20, S40, S60, S80, S100",
        "year": "2010–2050",
        "units": "EV adoption (%)",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet; historical_tract_adoption.parquet",
    },
    {
        "figure": "12",
        "filename": "images/figure_12_eapi_vs_2050_adoption.png",
        "geographic_resolution": "Individual Census tracts (non-map)",
        "variable": r"R_i vs f_{i,2050}",
        "scenario": "S = 0.20–1.00",
        "year": "2050",
        "units": "EAPI 0–1; adoption %",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "13",
        "filename": "images/figure_13_peak_vs_energy.png",
        "geographic_resolution": "Individual substations (non-map)",
        "variable": r"ΔE_{sub}^{X} vs ΔP_{sub}^{X}",
        "scenario": "S = 1.00; Regular and Smart 100%",
        "year": "2050",
        "units": "GWh, MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "14",
        "filename": "images/figure_14_priority_substations_utilities.png",
        "geographic_resolution": "Substation / utility",
        "variable": r"ΔP_{sub}^{X} ranked",
        "scenario": "S = 1.00; Regular and Smart 100%",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "15",
        "filename": "images/figure_15_peak_exceedance.png",
        "geographic_resolution": "Individual substations (non-map)",
        "variable": r"ΔP_{sub}^{X} exceedance",
        "scenario": "S = 1.00; Regular, Smart 25–100%",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "10C",
        "filename": "images/figure_10c_managed_charging_percent.png",
        "geographic_resolution": "National sum of substations (non-map)",
        "variable": r"100(ΔP^X−ΔP^0)/ΔP^0",
        "scenario": "S = 0.20–1.00",
        "year": "2050",
        "units": "percent",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "16",
        "filename": "images/figure_16_xstar_shares.png",
        "geographic_resolution": "Substations (non-map)",
        "variable": r"share with X_sub^*",
        "scenario": "S = 1.00",
        "year": "2050",
        "units": "percent of substations",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "16S",
        "filename": "images/figure_16_supplementary_optimal_map.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"X_{sub}^{*}",
        "scenario": "S = 1.00 (supplementary)",
        "year": "2050",
        "units": "participation level",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "17",
        "filename": "images/figure_17_realized_vs_scenario_2050.png",
        "geographic_resolution": "National (sum of Census tracts)",
        "variable": "Intended S vs realized 2050 penetration",
        "scenario": "S20–S100",
        "year": "2050",
        "units": "percent",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "18",
        "filename": "images/figure_18_tract_saturation_K.png",
        "geographic_resolution": "Census tracts",
        "variable": r"share with K_i=1",
        "scenario": "S20–S100",
        "year": "2050",
        "units": "percent of tracts",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "19",
        "filename": "images/figure_19_threshold_crossing.png",
        "geographic_resolution": "Substations",
        "variable": r"count of ΔP_sub^X above MW thresholds",
        "scenario": "S = 1.00; Regular, Smart 50%, Smart 100%",
        "year": "2025–2050",
        "units": "count",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "20",
        "filename": "images/figure_20_peak_load_pareto.png",
        "geographic_resolution": "Substations",
        "variable": "cumulative share of non-coincident peak EV load",
        "scenario": "S = 1.00; Regular and Smart 50%",
        "year": "2050",
        "units": "percent",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "21",
        "filename": "images/figure_21_best_participation_comparison.png",
        "geographic_resolution": "National sum of substations",
        "variable": r"∑ ΔP_sub^X",
        "scenario": "S = 1.00",
        "year": "2050",
        "units": "GW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "22",
        "filename": "images/figure_22_best_participation_deferral_map.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_sub^0 − ΔP_sub^{X*}",
        "scenario": "S = 1.00; exploratory best X",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "23",
        "filename": "images/figure_23_peak_mw_violins.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": r"distribution of ΔP_{sub}^{X}",
        "scenario": "S = 1.00; all five $X$",
        "year": "2025, 2030, 2035, 2040, 2045, 2050; one panel per year",
        "units": "MW, logarithmic scale",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "24",
        "filename": "images/figure_24_peak_mw_cdf_by_year.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": r"CDF of ΔP_{sub}^{0}",
        "scenario": r"S = 1.00; X = 0 (unmanaged)",
        "year": "2025–2050",
        "units": "MW; percent of substations",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "25",
        "filename": "images/figure_25_peak_mw_cdf_by_x.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": r"CDF of ΔP_{sub}^{X}",
        "scenario": "S = 1.00; all five X",
        "year": "2050",
        "units": "MW; percent of substations",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "26",
        "filename": "images/figure_26_deferral_x50_distributions.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": r"CDF of ΔP^0 − ΔP^{0.50} and years delayed",
        "scenario": r"S = 1.00; X = 0.50 vs unmanaged",
        "year": "2050 (MW); 2025–2050 (delay)",
        "units": "MW; years",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "27",
        "filename": "images/figure_27_normalized_charging_profiles.png",
        "geographic_resolution": "Non-geographic (reference EVI-Pro Lite mix)",
        "variable": r"(1-X) ℓ^U + X ℓ^M",
        "scenario": "Reference: 35 mi/day, 20 °C, BEV250, Sedan",
        "year": "n/a",
        "units": "kW/EV",
        "source_data": "data/inputs/evi_pro_library/profiles.parquet",
    },
    {
        "figure": "28",
        "filename": "images/figure_28_x50_deferral_map.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{0} - ΔP_{sub}^{0.50}",
        "scenario": r"S = 1.00; X = 0.50 vs unmanaged",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "29",
        "filename": "images/figure_29_annual_vs_peak_window.png",
        "geographic_resolution": "National sum of substations (non-map)",
        "variable": r"percent change in ΔP vs ΔP^{peak}",
        "scenario": r"S = 1.00; all five X",
        "year": "2050",
        "units": "percent vs unmanaged",
        "source_data": "analysis/tables/peak_window_national_response_S100.parquet",
    },
    {
        "figure": "30",
        "filename": "images/figure_30_peak_window_cdf_by_x.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": r"CDF of ΔP_{sub}^{peak,X}",
        "scenario": "S = 1.00; all five X",
        "year": "2050",
        "units": "MW; percent of substations",
        "source_data": "analysis/tables/peak_window_cdf_by_x_2050_S100.parquet",
    },
    {
        "figure": "31",
        "filename": "images/figure_31_peak_window_deferral_map.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{peak,0} - ΔP_{sub}^{peak,1}",
        "scenario": r"S = 1.00; X = 1.00 vs unmanaged; 12:00–8:00 p.m.",
        "year": "2050",
        "units": "MW",
        "source_data": "analysis/tables/peak_window_deferral_x100_S100.parquet",
    },
    {
        "figure": "32",
        "filename": "images/figure_32_peak_mw_cdf_panels.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "empirical CDF of annual peak EV load addition, all five X",
        "scenario": "S = 1.00",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW, logarithmic scale; share of substations",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "33",
        "filename": "images/figure_33_peak_mw_ccdf_by_year.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "share of substations exceeding a peak addition, X = 0",
        "scenario": "S = 1.00; unmanaged charging, X = 0",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW, logarithmic scale; share of substations",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "34",
        "filename": "images/figure_34_deferral_delay_all_x.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "share delayed at least 5 years relative to X = 0",
        "scenario": "S = 1.00; X = 0.25, 0.50, 0.75, 1.00",
        "year": "2025–2050 first crossing",
        "units": "percent of substations",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "35",
        "filename": "images/figure_35_deferral_delay_heatmap.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "share delayed at least 5 years",
        "scenario": "S = 1.00; X = 0.25, 0.50, 0.75, 1.00 vs X = 0",
        "year": "2025–2050 first crossing",
        "units": "percent of substations",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "36",
        "filename": "images/figure_36_ferc714_summer_peak_hour_heatmap.png",
        "geographic_resolution": "FERC Form 714 planning-area respondent-years (non-map)",
        "variable": "share of June–September annual maxima by local hour",
        "scenario": "Continental U.S. time zones; 12:00–20:00 window",
        "year": "2006–2025",
        "units": "share of observations",
        "source_data": "analysis/peak_hours/out_ferc714__hourly_planning_area_demand.parquet",
    },
    {
        "figure": "37",
        "filename": "images/figure_37_energy_distribution.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "annual EV energy throughput",
        "scenario": "S = 1.00; unmanaged charging, X = 0",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "GWh/year, logarithmic scale",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "38",
        "filename": "images/figure_38_peak_vs_energy.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "annual peak MW vs annual energy",
        "scenario": "S = 1.00; unmanaged charging, X = 0",
        "year": "2030 and 2050",
        "units": "GWh/year; MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "39",
        "filename": "images/figure_39_load_factor_vs_x.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "median EV load factor vs managed-charging fraction",
        "scenario": "S = 1.00; all five X",
        "year": "2050",
        "units": "dimensionless",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "40",
        "filename": "images/figure_40_energy_throughput_map.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": "annual EV energy throughput",
        "scenario": "S = 1.00; unmanaged charging, X = 0",
        "year": "2050",
        "units": "GWh/year, logarithmic scale",
        "source_data": "data/outputs/metrics/substation_energy_metrics",
    },
    {
        "figure": "41",
        "filename": "images/figure_41_peak_percentile_bars.png",
        "geographic_resolution": "Substations (Voronoi polygons)",
        "variable": "median, 90th, and 99th percentile of annual peak EV load addition, X = 0 vs X = 0.50",
        "scenario": "S = 1.00; unmanaged (X = 0) and 50% managed (X = 0.50)",
        "year": "2050",
        "units": "MW",
        "source_data": "analysis/tables/substation_energy_metrics.parquet",
    },
]


def write_figures_readme(paths: Paths, catalog: list[dict] | None = None) -> Path:
    rows = catalog if catalog else FIGURE_CATALOG
    by_id = {r["figure"]: r for r in FIGURE_CATALOG}
    if catalog:
        for r in catalog:
            by_id[r["figure"]] = {**by_id.get(r["figure"], {}), **r}
        rows = list(by_id.values())
    lines = [
        "# Publication figures",
        "",
        "Generated from rebuilt methodology outputs in `data/outputs/`. Numerical values are not copied from the previous paper.",
        "",
        "PNG live in `data/outputs/figures/images/`; PDF and SVG in `pdf/` and `svg/`. Plotted-value parquets live in `data/outputs/figures/data/` (not polygon geometries).",
        "",
        "Geographic resolution is the native resolution of each input or result, not the smallest available polygon.",
        "",
        "| Figure | Filename | Geographic unit | Variable | Scenario | Year | Units | Source data |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        cell = {k: row[k] for k in (
            "figure",
            "filename",
            "geographic_resolution",
            "variable",
            "scenario",
            "year",
            "units",
            "source_data",
        )}
        lines.append(
            "| {figure} | `{filename}` | {geographic_resolution} | {variable} | {scenario} | {year} | {units} | `{source_data}` |".format(**cell)
        )
    lines += [
        "",
        "## How to generate",
        "",
        "```bash",
        ".venv/bin/python scripts/make_figures.py",
        ".venv/bin/python scripts/make_figures.py --only 01 11 15",
        "```",
        "",
        "Census cartographic boundary files (2021, 1:500,000) are downloaded once to `data/inputs/geography/boundaries/` and simplified caches are stored under `data/outputs/figures/_cache/`. "
        "2021 is required so Connecticut tract/county GEOIDs match the ACS adoption tables (2022+ files use planning-region GEOIDs).",
        "",
        "Each figure is written as PNG (300 dpi) under `images/`, PDF under `pdf/`, and SVG under `svg/`. The matching parquet under `data/` is the table actually plotted.",
        "",
    ]
    out = paths.out_figures / "README.md"
    out.write_text("\n".join(lines))
    return out


def write_publication_figures(
    paths: Paths | None = None,
    only: list[str] | None = None,
    force_geo: bool = False,
) -> list[dict]:
    paths = paths or Paths()
    paths.ensure_output_dirs()
    apply_style()
    plt = maybe_mpl()
    full_set = only is None
    if only is None:
        only = ["1", "2", "3", "4", "11", "12", "17", "18"]
    if full_set:
        for sub in (
            paths.out_figures,
            paths.out_figures_images,
            paths.out_figures_pdf,
            paths.out_figures_svg,
            paths.out_figures_data,
        ):
            sub.mkdir(parents=True, exist_ok=True)
            for old in sub.glob("figure_*"):
                old.unlink()

    geo = GeoBundle(paths, force=force_geo)
    only_set = {str(x).lower().lstrip("0") for x in only} if only else None

    def wanted(*ids: str) -> bool:
        if only_set is None:
            return True
        return any(i.lower().lstrip("0") in only_set or i.lower() in only_set for i in ids)

    catalog: list[dict] = []

    if wanted("1", "01"):
        log("Figures: 1  2050 EV adoption rate (census tract)")
        catalog.append(fig01_adoption_rate(paths, geo, plt))
    if wanted("2", "02"):
        log("Figures: 2  2050 EV adoption counts (census tract)")
        catalog.append(fig02_adoption_counts(paths, geo, plt))
    if wanted("3", "03"):
        log("Figures: 3  logistic S-curves")
        catalog.append(fig03_s_curves(paths, plt))
    if wanted("4", "04"):
        log("Figures: 4  socioeconomic maps")
        catalog.append(fig04_socioeconomic(paths, geo, plt))
    if wanted("5", "05"):
        log("Figures: 5  EVI-Pro Lite basis profiles")
        catalog.append(fig05_evi_profiles(paths, plt))

    peak_norm = None
    peak_table = None
    if wanted("6", "06", "7", "07"):
        log("Figures: loading shared peak scale (S = 1.00)")
        peak_table = _peak_table(paths, HIGH_ADOPTION, COMPARE_YEARS, (0.0, 1.0))
        peak_norm, kind, vmin, vmax = _shared_peak_norm(peak_table)
        log(f"  shared peak color scale: {kind}  {vmin:.3g}–{vmax:.3g} MW")

    if wanted("6", "06"):
        log("Figures: 6  Smart 100% Voronoi peak maps")
        catalog.append(fig06_smart100_maps(paths, geo, plt, peak_norm=peak_norm, peak_table=peak_table))
    if wanted("7", "07"):
        log("Figures: 7  Regular Voronoi peak maps")
        catalog.append(fig07_regular_maps(paths, geo, plt, peak_norm=peak_norm, peak_table=peak_table))
    if wanted("8", "08"):
        log("Figures: 8  Regular vs Smart 50% (per-year ratio-sensitive scale)")
        catalog.append(fig08_regular_vs_smart50(paths, geo, plt))
    if wanted("8s", "8S", "08s", "08S", "smart100"):
        log("Figures: 8S  Smart 100% incremental peak MW maps")
        catalog.append(fig08_smart100_peak_pct_change(paths, geo, plt))
    if wanted("9", "09"):
        log("Figures: 9  Smart 100% vs Regular percent-change histogram")
        catalog.append(fig09_violins(paths, plt))
    if wanted("10", "10a", "10A"):
        log("Figures: 10A  managed-charging participation")
        catalog.append(fig10a_participation(paths, plt))
    if wanted("10", "10b", "10B"):
        log("Figures: 10B  peak-deferral Voronoi map")
        catalog.append(fig10b_deferral_map(paths, geo, plt))
    if wanted("11"):
        log("Figures: 11  national EV adoption trajectories")
        catalog.append(fig11_national_trajectories(paths, plt))
    if wanted("12"):
        log("Figures: 12  EAPI vs 2050 adoption")
        catalog.append(fig12_eapi_scatter(paths, plt))
    if wanted("13"):
        log("Figures: 13  peak vs energy")
        catalog.append(fig13_peak_vs_energy(paths, plt))
    if wanted("14", "14a", "14b"):
        log("Figures: 14  priority substations and utilities")
        catalog.append(fig14_priority(paths, plt))
    if wanted("15"):
        log("Figures: 15  national peak exceedance")
        catalog.append(fig15_exceedance(paths, plt))
    if wanted("10c", "10C"):
        log("Figures: 10C  percentage managed-charging participation")
        catalog.append(fig10c_participation_pct(paths, plt))
    if wanted("16"):
        log("Figures: 16  X* share bar chart")
        catalog.append(fig16_xstar_shares(paths, plt))
        log("Figures: 16 supplementary  X* map")
        catalog.append(fig16_optimal_participation_map(paths, geo, plt))
    if wanted("17"):
        log("Figures: 17  realized 2050 vs scenario S")
        catalog.append(fig17_realized_vs_scenario(paths, plt))
    if wanted("18"):
        log("Figures: 18  tract saturation K_i=1")
        catalog.append(fig18_saturation_share(paths, plt))
    if wanted("19"):
        log("Figures: 19  threshold-crossing counts")
        catalog.append(fig19_threshold_crossing(paths, plt))
    if wanted("20"):
        log("Figures: 20  peak-load Pareto")
        catalog.append(fig20_pareto(paths, plt))
    if wanted("21"):
        log("Figures: 21  empirically best participation")
        catalog.append(fig21_best_x_comparison(paths, plt))
    if wanted("22"):
        log("Figures: 22  best-participation deferral map")
        catalog.append(fig22_best_x_deferral_map(paths, geo, plt))
    # results_revision imports _meta/_stem from this module, so load it here.
    if wanted("23", "24", "25", "26", "27", "28", "29", "30", "31"):
        from evload.figures.results_revision import (
            fig23_peak_mw_violins,
            fig24_peak_mw_cdf_by_year,
            fig25_peak_mw_cdf_by_x,
            fig26_deferral_distributions,
            fig27_normalized_profiles,
            fig28_x50_deferral_map,
            fig29_annual_vs_peak_window,
            fig30_peak_window_cdf,
            fig31_peak_window_deferral_map,
        )
        if wanted("23"):
            log("Figures: 23  peak-MW violins by year")
            catalog.append(fig23_peak_mw_violins(paths, plt))
        if wanted("24"):
            log("Figures: 24  peak-MW CDF by year")
            catalog.append(fig24_peak_mw_cdf_by_year(paths, plt))
        if wanted("25"):
            log("Figures: 25  peak-MW CDF by X")
            catalog.append(fig25_peak_mw_cdf_by_x(paths, plt))
        if wanted("26"):
            log("Figures: 26  X=0.50 deferral distributions")
            catalog.append(fig26_deferral_distributions(paths, plt))
        if wanted("27"):
            log("Figures: 27  normalized charging profiles")
            catalog.append(fig27_normalized_profiles(paths, plt))
        if wanted("28"):
            log("Figures: 28  X=0.50 deferral map")
            catalog.append(fig28_x50_deferral_map(paths, geo, plt))
        if wanted("29"):
            log("Figures: 29  annual peak vs 12:00–8:00 p.m. window")
            catalog.append(fig29_annual_vs_peak_window(paths, plt))
        if wanted("30"):
            log("Figures: 30  peak-window CDF by X")
            catalog.append(fig30_peak_window_cdf(paths, plt))
        if wanted("31"):
            log("Figures: 31  peak-window deferral map (X=1 vs unmanaged)")
            catalog.append(fig31_peak_window_deferral_map(paths, geo, plt))
    if wanted("36"):
        from evload.figures.ferc714_peak_window import fig36_ferc714_peak_hour_heatmap

        log("Figures: 36  FERC-714 summer peak-hour heatmap by time zone")
        catalog.append(fig36_ferc714_peak_hour_heatmap(paths, plt))

    readme = write_figures_readme(paths, catalog)
    log(f"Figures: catalog {readme}")
    return catalog
