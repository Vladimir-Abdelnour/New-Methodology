"""Publication figures from rebuilt methodology outputs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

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
    CMAP_DEFERRAL,
    CMAP_EDUCATION,
    CMAP_INCENTIVE,
    CMAP_INCOME,
    CMAP_PEAK,
    COMPARE_YEARS,
    FIG_H_BARS,
    FIG_H_CHART,
    FIG_H_FIVE_MAP,
    FIG_H_FOUR_MAP,
    FIG_H_PROFILES,
    FIG_H_SCURVE,
    FIG_H_TEN_MAP,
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
    apply_style,
    charging_name,
    inspect_count_scale,
    inspect_peak_scale,
    maybe_mpl,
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
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = fig.colorbar(sm, ax=axes, fraction=0.03, pad=0.015)
    cbar.set_label(label)
    return cbar


def _stem(paths: Paths, name: str) -> Path:
    return paths.out_figures / name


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
    title: str,
    stem_name: str,
    geo_unit: str,
    variable: str,
    units: str,
    source: str,
    figure_id: str,
) -> dict:
    fig = plt.figure(figsize=(FIG_W, FIG_H_FIVE_MAP))
    gs = fig.add_gridspec(2, 3, left=0.02, right=0.90, top=0.90, bottom=0.05, wspace=0.03, hspace=0.08)
    slots = [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1)]
    conus_axes = []
    show_ak = layer_has_region(layers, AK_FIPS)
    show_hi = layer_has_region(layers, HI_FIPS)
    for (r, c), s in zip(slots, SCENARIOS):
        axes = add_usa_panel(fig, gs[r, c], plt)
        sub = table[np.isclose(table["scenario"].astype(float), float(s))]
        draw_usa_choropleth(axes, layers, sub, value_col, cmap, norm, show_ak=show_ak, show_hi=show_hi)
        axes[0].text(
            0.98,
            0.97,
            scenario_corner_label(s),
            transform=axes[0].transAxes,
            ha="right",
            va="top",
            fontsize=10,
            fontweight="bold",
            color="#111111",
        )
        conus_axes.append(axes[0])
    fig.add_subplot(gs[1, 2]).set_axis_off()
    _colorbar(fig, conus_axes, cmap, norm, cbar_label, plt)
    fig.suptitle(title, fontsize=12, fontweight="bold", y=0.98)
    fig.text(
        0.02,
        0.01,
        f"Geographic unit: {geo_unit}. Albers equal-area CONUS with Alaska/Hawaii insets where modeled. "
        "State boundaries shown; polygon borders suppressed.",
        fontsize=7,
        color="#444444",
    )
    stem = _stem(paths, stem_name)
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(table, stem)
    return _meta(
        figure=figure_id,
        filename=paths_out["png"].name,
        source=source,
        geo_unit=geo_unit,
        variable=variable,
        scenario="S = 0.20, 0.40, 0.60, 0.80, 1.00",
        year="2050",
        units=units,
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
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
    title: str,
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
    top = 0.90 if col_headers is None else 0.92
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
    fig.suptitle(title, fontsize=12, fontweight="bold", y=0.98)
    fig.text(
        0.02,
        0.005,
        f"Geographic unit: {geo_unit}. {scenario_note} Albers equal-area CONUS with Alaska/Hawaii insets where modeled. "
        "Polygons without a joined value are omitted (not shown in grey).",
        fontsize=7,
        color="#444444",
    )
    stem = _stem(paths, stem_name)
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(table, stem)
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
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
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
        cbar_label="EV adoption rate in 2050 (%)\nCensus tract",
        title="Percentage EV Adoption Rate in 2050 for All U.S. Census Tracts and Each Adoption Scenario.",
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
    norm = _norm(kind, vmin, vmax)
    extra = " (log scale)" if kind == "log" else ""
    return _five_scenario_choropleth(
        paths,
        plt,
        layers,
        fc,
        "EV_count",
        cmap=CMAP_ADOPTION_COUNT,
        norm=norm,
        cbar_label=f"EV adoption counts in 2050 (EVs){extra}\nCensus tract",
        title="EV Adoption Counts in 2050 for All U.S. Census Tracts and Each Adoption Scenario.",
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
) -> pd.DataFrame:
    """Deterministic diverse tract sample. One row per selected tract."""
    attrs = forecast_s.drop_duplicates("tract_id")[
        ["tract_id", "state_id", "state_name", "R_i", "K_i_S", "gamma_i_S", "gamma_0"]
    ].copy()
    h24 = historic[historic["year"] == 2024][["tract_id", "penetration", "EV_i_y"]].rename(
        columns={"penetration": "hist_pen_2024", "EV_i_y": "hist_ev_2024"}
    )
    loc = coords.drop_duplicates("tract_id")[["tract_id", "lat", "lon", "aland_m2", "State", "County", "NAME"]]
    pop = population.drop_duplicates("tract_id")
    g = attrs.merge(h24, on="tract_id", how="left").merge(loc, on="tract_id", how="left").merge(pop, on="tract_id", how="left")
    g["region"] = g["state_id"].map(_region_of)
    sqmi = g["aland_m2"] / 2.58998811e6
    g["density"] = np.where(sqmi > 0, g["population"] / sqmi, np.nan)
    g["urban_rural"] = np.where(g["density"] >= 1000, "urban", np.where(g["density"] < 100, "rural", "suburban"))
    g = g.dropna(subset=["R_i", "gamma_i_S", "K_i_S", "lat", "lon"])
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
    add(_pick((g["region"] == "Northeast") & (g["urban_rural"] == "urban"), "hist_pen_2024", False))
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


def fig03_s_curves(paths: Paths, plt) -> dict:
    from evload.adoption.logistic import logistic_f
    from evload.paths import load_methodology

    y_half = float(load_methodology(paths)["logistic"]["y_half"])
    features = D.tract_features(paths)
    fc = D.forecast(
        paths,
        columns=["tract_id", "state_id", "state_name", "scenario", "year", "R_i", "K_i_S", "gamma_i_S", "gamma_0", "penetration", "EV_count"],
    )
    fc60 = fc[np.isclose(fc["scenario"].astype(float), 0.60)]
    hist = D.historical(paths, columns=["tract_id", "year", "penetration", "EV_i_y", "V_i"])
    coords = D.tract_coords(paths)
    pop = D.tract_population(paths)
    selected = select_representative_tracts(features, fc60, hist, coords, pop, n=9)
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
        f = np.asarray(logistic_f(years_fc, K, gamma, y_half), dtype=float)
        ax.plot(years_fc, 100.0 * f, color="#8a8a8a", lw=2.0, ls="-", label="Forecast", zorder=2)
        ax.axvline(2024.5, color="#bbbbbb", lw=0.8, ls="--")
        ymax = max(ymax, float(h["penetration"].max() if len(h) else 0), float(f.max()), K)
        place = f"{row.get('County', '')}, {row.get('State', row['state_name'])}"
        ax.set_title(f"{place}\n{row['urban_rural']}, {row['region']}", fontsize=8, loc="left")
        ax.text(
            0.98,
            0.04,
            rf"$R_i$={row['R_i']:.2f}  $\gamma_i$={gamma:.2f}  $K_i$={K:.2f}",
            transform=ax.transAxes,
            ha="right",
            va="bottom",
            fontsize=7,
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
    fig.suptitle("Historical and forecast logistic EV-adoption trajectories for representative U.S. Census tracts (S = 0.60).", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.text(
        0.01,
        0.005,
        "Historical: downscaled observations. Forecast: logistic with K_{i,S} held fixed and fitted γ_{i,S}. Gray = forecast period.",
        fontsize=7,
        color="#444444",
    )
    stem = _stem(paths, "figure_03_logistic_s_curves")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(pd.DataFrame(plotted_rows), stem)
    return _meta(
        figure="3",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/historical_tract_adoption.parquet; tract_adoption_forecast.parquet",
        geo_unit="Selected Census tracts (non-map)",
        variable=r"f_{i,y,S} with historical penetration",
        scenario="S = 0.60",
        year="2010–2050",
        units="EV adoption rate (%)",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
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

    fig = plt.figure(figsize=(FIG_W, FIG_H_THREE_MAP + 1.1))
    gs = fig.add_gridspec(
        2, 3, height_ratios=[1.0, 0.06], left=0.02, right=0.98, top=0.86, bottom=0.10, wspace=0.06, hspace=0.08
    )

    income = features[["tract_id", "income_index"]].rename(columns={"income_index": "value"})
    edu = features.groupby("county_id", as_index=False)["education_index"].first().rename(
        columns={"education_index": "value"}
    )
    st = inc.dropna(subset=["state_id"])[["state_id", "Score"]].rename(columns={"Score": "value"})

    specs = [
        (
            0,
            geo.tracts(),
            income,
            CMAP_INCOME,
            Normalize(0, 1),
            "A. Household income",
            "Normalized household-income index\nCensus tract  (0-1)",
        ),
        (
            1,
            geo.counties(),
            edu,
            CMAP_EDUCATION,
            Normalize(0, 1),
            "B. Educational attainment",
            "Normalized educational-attainment index\nCounty  (0-1)",
        ),
        (
            2,
            geo.states_layer(),
            st,
            CMAP_INCENTIVE,
            Normalize(0, 100),
            "C. State financial incentives",
            "State financial-incentive score (0–100)\nState",
        ),
    ]
    for col, layers, table, cmap, norm, title, clabel in specs:
        axes = add_usa_panel(fig, gs[0, col], plt)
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
        axes[0].set_title(title, fontsize=10, fontweight="bold")
        cax = fig.add_subplot(gs[1, col])
        sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
        sm.set_array([])
        cbar = fig.colorbar(sm, cax=cax, orientation="horizontal")
        cbar.set_label(clabel, fontsize=7)

    fig.suptitle("Socioeconomic Data Used in the Study.", fontsize=13, fontweight="bold", y=0.98)
    fig.text(
        0.02,
        0.01,
        "Panel A is census-tract household income. Panel B is county educational attainment (every tract inherits county c(i)). "
        "Panel C is the raw 0–100 state incentive score; every tract in a state receives that state value.",
        fontsize=7,
        color="#444444",
    )
    stem = _stem(paths, "figure_04_socioeconomic_data")
    paths_out = save_figure(fig, stem, plt)
    plotted = pd.concat(
        [
            income.assign(panel="A_income", geographic_unit="Census tract", geoid=income["tract_id"]),
            edu.assign(panel="B_education", geographic_unit="County", geoid=edu["county_id"]),
            st.assign(panel="C_incentives", geographic_unit="State", geoid=st["state_id"]),
        ],
        ignore_index=True,
        sort=False,
    )[["panel", "geographic_unit", "geoid", "value"]]
    data_path = save_plot_data(plotted, stem)
    return _meta(
        figure="4",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_features.parquet; data/inputs/adoption/ev_incentive_scores.xlsx",
        geo_unit="A: Census tract; B: County; C: State",
        variable=r"r_i^{inc}, r_i^{edu}, state incentive Score",
        scenario="n/a (inputs)",
        year="ACS / incentive table vintage",
        units="A,B: index 0–1; C: score 0–100",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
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

    # Daily travel
    ax = axes[0]
    for dvmt, color in zip((25, 35, 45), ("#0072B2", "#009E73", "#D55E00")):
        g = _one(wd, mean_dvmt=dvmt, temp_c=20, pev_type="BEV250", class_dist="Sedan", strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=1.8, label=f"{dvmt} mi/day")
        plotted.append(g.assign(panel="daily_travel"))
    ax.set_title("Daily travel category")
    ax.legend(frameon=False, fontsize=7)

    # Temperature
    ax = axes[1]
    temps = (-20, -10, 0, 10, 20, 30, 40)
    cmap = plt.cm.YlOrRd
    for i, temp in enumerate(temps):
        g = _one(wd, mean_dvmt=35, temp_c=temp, pev_type="BEV250", class_dist="Sedan", strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=cmap(0.25 + 0.7 * i / (len(temps) - 1)), lw=1.5, label=f"{temp} °C")
        plotted.append(g.assign(panel="temperature"))
    ax.set_title("Temperature category")
    ax.legend(frameon=False, fontsize=6, ncol=2)

    # Range
    ax = axes[2]
    for z, color in zip(("PHEV20", "PHEV50", "BEV100", "BEV250"), ("#E69F00", "#56B4E9", "#009E73", "#D55E00")):
        g = _one(wd, mean_dvmt=35, temp_c=20, pev_type=z, class_dist="Sedan", strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=1.8, label=z)
        plotted.append(g.assign(panel="range"))
    ax.set_title("Electric-range archetype")
    ax.legend(frameon=False, fontsize=7)

    # Class
    ax = axes[3]
    for cls, color, ls in (("Sedan", "#0072B2", "-"), ("SUV", "#D55E00", "--")):
        g = _one(wd, mean_dvmt=35, temp_c=20, pev_type="BEV250", class_dist=cls, strategy="unmanaged")
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=1.8, ls=ls, label=cls)
        plotted.append(g.assign(panel="class"))
    ax.set_title("Vehicle class")
    ax.legend(frameon=False, fontsize=7)

    # Strategy
    ax = axes[4]
    for strat, label, color in (("unmanaged", "Unmanaged (min_delay)", "#0072B2"), ("managed", "Managed (max_delay)", "#D55E00")):
        g = _one(wd, mean_dvmt=35, temp_c=20, pev_type="BEV250", class_dist="Sedan", strategy=strat)
        ax.plot(t_hr, g["kw_per_ev"], color=color, lw=2.0, label=label)
        plotted.append(g.assign(panel="strategy"))
    ax.set_title("Unmanaged versus managed charging")
    ax.legend(frameon=False, fontsize=7)

    # Hold-constants note
    ax = axes[5]
    ax.axis("off")
    ax.text(
        0.0,
        0.7,
        "Each panel changes one basis-library\n"
        "input while holding the others at:\n\n"
        "• weekday\n"
        "• 35 mi/day (except travel panel)\n"
        "• 20 °C (except temperature panel)\n"
        "• BEV250 (except range panel)\n"
        "• Sedan (except class panel)\n"
        "• Unmanaged (except strategy panel)\n\n"
        r"Profiles are $\ell_{\theta,d,t}$ in kW/EV."
        "\nThe copied EVI-Pro Lite library is used;\nno API call is made.",
        fontsize=8,
        va="top",
        color="#222222",
    )

    for ax in axes[:5]:
        ax.set_xlim(0, 24)
        ax.set_xticks([0, 6, 12, 18, 24])
        ax.set_xlabel("Time of day")
        ax.set_ylabel("Per-vehicle charging load (kW/EV)")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.suptitle("EVI-Pro Lite basis-library load profile examples.", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0.02, 1, 0.96))
    stem = _stem(paths, "figure_05_evi_pro_basis_profiles")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(pd.concat(plotted, ignore_index=True), stem)
    return _meta(
        figure="5",
        filename=paths_out["png"].name,
        source="data/inputs/evi_pro_library/profiles.parquet",
        geo_unit="Non-geographic",
        variable=r"l_{θ,d,t}",
        scenario="n/a (basis library)",
        year="n/a",
        units="kW/EV",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figures 6–8 loading maps
# ---------------------------------------------------------------------------


def _peak_table(paths: Paths, scenario: float, years: tuple[int, ...], xs: tuple[float, ...]) -> pd.DataFrame:
    m = D.metrics(paths, year=list(years), scenario=float(scenario), smart_pct=list(xs))
    m = m.copy()
    m["peak_mw"] = m["peak_kw"] / 1e3
    return m


def _shared_peak_norm(table: pd.DataFrame):
    kind, vmin, vmax = inspect_peak_scale(table["peak_mw"].to_numpy())
    return _norm(kind, vmin, vmax), kind, vmin, vmax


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
        cbar_label="Annual peak EV power increase (MW)\nSubstation Voronoi polygon",
        title=r"Smart 100% substation peak EV load ($\Delta P_{sub}^{1}$) — S = 1.00.",
        stem_name="figure_06_smart100_peak_maps",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{1}",
        units="MW",
        source="data/outputs/metrics/substation_metrics.parquet",
        figure_id="6",
        scenario_note="S = 1.00, Smart 100% (X = 1.00).",
    )


def fig07_regular_maps(paths: Paths, geo: GeoBundle, plt, peak_norm=None, peak_table=None) -> dict:
    years = MAP_YEARS
    table = peak_table if peak_table is not None else _peak_table(paths, HIGH_ADOPTION, years, (0.0,))
    table = table[np.isclose(table["smart_pct"].astype(float), 0.0)]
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
        cbar_label="Annual peak EV power increase (MW)\nSubstation Voronoi polygon",
        title=r"Regular-charging substation peak EV load ($\Delta P_{sub}^{0}$) — S = 1.00.",
        stem_name="figure_07_regular_peak_maps",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{0}",
        units="MW",
        source="data/outputs/metrics/substation_metrics.parquet",
        figure_id="7",
        scenario_note="S = 1.00, Regular (X = 0).",
    )


def fig08_comparison_5x2(paths: Paths, geo: GeoBundle, plt, peak_norm=None, peak_table=None) -> dict:
    years = COMPARE_YEARS
    xs = (0.0, 1.0)
    table = peak_table if peak_table is not None else _peak_table(paths, HIGH_ADOPTION, years, xs)
    table = table[np.isclose(table["smart_pct"].astype(float), 0.0) | np.isclose(table["smart_pct"].astype(float), 1.0)]
    layers = geo.voronoi()
    if peak_norm is None:
        peak_norm, *_ = _shared_peak_norm(table)
    panel_values = [(y, x) for y in years for x in xs]
    return _year_choropleth(
        paths,
        plt,
        layers,
        table,
        "peak_mw",
        years,
        cmap=CMAP_PEAK,
        norm=peak_norm,
        cbar_label="Annual peak EV power increase (MW)\nSubstation Voronoi polygon",
        title=r"Regular versus Smart 100% substation peak EV load — S = 1.00.",
        stem_name="figure_08_regular_vs_smart100_5x2",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{sub}^{0} and ΔP_{sub}^{1}",
        units="MW",
        source="data/outputs/metrics/substation_metrics.parquet",
        figure_id="8",
        scenario_note="S = 1.00. Columns: Regular (X = 0) and Smart 100% (X = 1.00).",
        nrows=5,
        ncols=2,
        figsize=(FIG_W, FIG_H_TEN_MAP),
        col_headers=["Regular", "Smart 100%"],
        row_labels=[str(y) for y in years],
        panel_key="year_x",
        panel_values=panel_values,
    )


# ---------------------------------------------------------------------------
# Figure 9 — violins
# ---------------------------------------------------------------------------


def fig09_violins(paths: Paths, plt) -> dict:
    years = list(FORECAST_YEARS)
    frames = []
    for s in MAIN_ADOPTION_SCENARIOS:
        m = D.metrics(paths, year=years, scenario=float(s), smart_pct=[0.0, 1.0])
        frames.append(m)
    m = pd.concat(frames, ignore_index=True)
    m["peak_mw"] = m["peak_kw"] / 1e3
    m = m[m["peak_mw"] > 0]
    fig, axes = plt.subplots(len(MAIN_ADOPTION_SCENARIOS), 1, figsize=(FIG_W, 8.4), sharex=True, sharey=True)
    if len(MAIN_ADOPTION_SCENARIOS) == 1:
        axes = [axes]
    plotted = []
    for ax, s in zip(axes, MAIN_ADOPTION_SCENARIOS):
        pos_reg = []
        pos_smt = []
        data_reg = []
        data_smt = []
        for i, y in enumerate(years):
            r = m[(np.isclose(m["scenario"], s)) & (m["year"] == y) & np.isclose(m["smart_pct"], 0.0)]["peak_mw"].to_numpy()
            sm = m[(np.isclose(m["scenario"], s)) & (m["year"] == y) & np.isclose(m["smart_pct"], 1.0)]["peak_mw"].to_numpy()
            data_reg.append(r)
            data_smt.append(sm)
            pos_reg.append(i * 2.2)
            pos_smt.append(i * 2.2 + 0.8)
            plotted.append(pd.DataFrame({"year": y, "scenario": s, "charging": "Regular", "peak_mw": r}))
            plotted.append(pd.DataFrame({"year": y, "scenario": s, "charging": "Smart 100%", "peak_mw": sm}))
        parts_r = ax.violinplot(data_reg, positions=pos_reg, widths=0.7, showmeans=False, showextrema=False, showmedians=False)
        parts_s = ax.violinplot(data_smt, positions=pos_smt, widths=0.7, showmeans=False, showextrema=False, showmedians=False)
        for pc in parts_r["bodies"]:
            pc.set_facecolor("#0072B2")
            pc.set_alpha(0.7)
            pc.set_edgecolor("#004c7f")
        for pc in parts_s["bodies"]:
            pc.set_facecolor("#D55E00")
            pc.set_alpha(0.7)
            pc.set_edgecolor("#8a3b00")
        ax.boxplot(
            data_reg,
            positions=pos_reg,
            widths=0.18,
            showfliers=False,
            medianprops={"color": "white", "lw": 1.4},
            boxprops={"color": "#004c7f", "lw": 0.8},
            whiskerprops={"color": "#004c7f", "lw": 0.6},
            capprops={"color": "#004c7f", "lw": 0.6},
        )
        ax.boxplot(
            data_smt,
            positions=pos_smt,
            widths=0.18,
            showfliers=False,
            medianprops={"color": "white", "lw": 1.4},
            boxprops={"color": "#8a3b00", "lw": 0.8},
            whiskerprops={"color": "#8a3b00", "lw": 0.6},
            capprops={"color": "#8a3b00", "lw": 0.6},
        )
        ax.set_yscale("log")
        ax.set_ylim(1e-3, 1e3)
        ax.set_ylabel("Annual peak EV power increase (MW)")
        ax.set_title(scenario_corner_label(s), loc="left", fontweight="bold")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, axis="y", color="#e0e0e0", lw=0.5)
    axes[-1].set_xticks([i * 2.2 + 0.4 for i in range(len(years))])
    axes[-1].set_xticklabels([str(y) for y in years])
    axes[-1].set_xlabel("Year")
    axes[0].plot([], [], color="#0072B2", lw=8, label="Regular")
    axes[0].plot([], [], color="#D55E00", lw=8, label="Smart 100%")
    axes[0].legend(frameon=False, loc="upper left")
    fig.suptitle("Distribution of substation peak EV load across modeled substations.", fontsize=12, fontweight="bold")
    fig.text(
        0.01,
        0.01,
        "Each violin is the national distribution of substations (no geographic aggregation). Box shows median and IQR. Log y-axis.",
        fontsize=7,
        color="#444444",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    stem = _stem(paths, "figure_09_substation_peak_violins")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(pd.concat(plotted, ignore_index=True), stem)
    return _meta(
        figure="9",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Individual substations (non-map)",
        variable=r"ΔP_{sub}^{X}",
        scenario="S = 0.60 and S = 1.00; Regular and Smart 100%",
        year=", ".join(str(y) for y in years),
        units="MW",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figure 10
# ---------------------------------------------------------------------------


def fig10a_participation(paths: Paths, plt) -> dict:
    rows = []
    for s in SCENARIOS:
        m = D.metrics(paths, year=2050, scenario=float(s), smart_pct=list(SMART_X))
        m["peak_mw"] = m["peak_kw"] / 1e3
        base = m[np.isclose(m["smart_pct"], 0.0)].groupby(["Voronoi_ID", "STATE"])["peak_mw"].sum()
        for x in SMART_X:
            cur = m[np.isclose(m["smart_pct"], float(x))].groupby(["Voronoi_ID", "STATE"])["peak_mw"].sum()
            aligned = pd.concat([base.rename("p0"), cur.rename("px")], axis=1).fillna(0.0)
            reduction = float((aligned["p0"] - aligned["px"]).sum())
            rows.append({"scenario": s, "smart_pct": float(x), "peak_reduction_mw": reduction, "n_substations": int(len(aligned))})
    out = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(FIG_W * 0.72, FIG_H_CHART))
    for s in SCENARIOS:
        g = out[np.isclose(out["scenario"], s)].sort_values("smart_pct")
        ax.plot(
            g["smart_pct"],
            g["peak_reduction_mw"],
            color=SCENARIO_COLOR[s],
            lw=2.2,
            marker="o",
            ms=5,
            label=scenario_corner_label(s),
        )
    ax.set_xticks(list(SMART_X))
    ax.set_xticklabels([charging_name(x) for x in SMART_X], rotation=15, ha="right")
    ax.set_xlabel("Managed-charging participation X")
    ax.set_ylabel("Peak-demand reduction (MW)")
    ax.set_title("Managed-charging participation curve, 2050.")
    ax.axhline(0.0, color="#888888", lw=0.8)
    ax.legend(frameon=False, title="Adoption scenario")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.text(
        0.01,
        -0.02,
        r"Reduction is $\sum_{sub}(\Delta P_{sub}^{0}-\Delta P_{sub}^{X})$ of non-coincident substation peaks. Negative values are peak increases.",
        fontsize=7,
        color="#444444",
    )
    fig.tight_layout()
    stem = _stem(paths, "figure_10a_managed_charging_participation")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(out, stem)
    return _meta(
        figure="10A",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="National sum of substations (non-map)",
        variable=r"∑(ΔP_sub^0 − ΔP_sub^X)",
        scenario="S = 0.20–1.00",
        year="2050",
        units="MW",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


def fig10b_deferral_map(paths: Paths, geo: GeoBundle, plt) -> dict:
    d = D.deferral(paths, year=2050, scenario=HIGH_ADOPTION)
    d["deferral_mw"] = d["peak_deferral_kw"] / 1e3
    layers = geo.voronoi()
    vals = d["deferral_mw"].to_numpy()
    finite = vals[np.isfinite(vals)]
    vmin, vmax = float(np.nanmin(finite)), float(np.nanmax(finite))
    if vmax - vmin < 1e-9:
        vmax = vmin + 1.0
    # Sequential scale over the observed range (may be entirely negative).
    from matplotlib.colors import Normalize

    norm = Normalize(vmin=vmin, vmax=vmax)
    fig = plt.figure(figsize=(FIG_W, 5.8))
    gs = fig.add_gridspec(1, 1, left=0.02, right=0.90, top=0.90, bottom=0.06)
    axes = add_usa_panel(fig, gs[0, 0], plt)
    draw_usa_choropleth(
        axes,
        layers,
        d,
        "deferral_mw",
        CMAP_DEFERRAL,
        norm,
        show_ak=layer_has_region(layers, AK_FIPS),
        show_hi=layer_has_region(layers, HI_FIPS),
    )
    _colorbar(fig, [axes[0]], CMAP_DEFERRAL, norm, "Peak Deferral Potential (MW)\nSubstation Voronoi polygon", plt)
    fig.suptitle(r"Geographic peak-deferral map ($\Delta P_{deferral,sub}=\Delta P_{sub}^{0}-\Delta P_{sub}^{1}$), S = 1.00, 2050.", fontsize=12, fontweight="bold")
    fig.text(
        0.02,
        0.01,
        "Positive values: fully managed charging reduces the substation annual EV peak. Negative values: the annual EV peak increases.",
        fontsize=7,
        color="#444444",
    )
    stem = _stem(paths, "figure_10b_peak_deferral_map")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(d[["Voronoi_ID", "STATE", "SERVICE", "deferral_mw", "peak_deferral_pct"]], stem)
    return _meta(
        figure="10B",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_deferral.parquet",
        geo_unit="Substation Voronoi polygon",
        variable=r"ΔP_{deferral,sub}",
        scenario="S = 1.00, Regular vs Smart 100%",
        year="2050",
        units="MW",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


# ---------------------------------------------------------------------------
# Figures 11–15
# ---------------------------------------------------------------------------


def fig11_national_trajectories(paths: Paths, plt) -> dict:
    fc = D.forecast(paths, columns=["scenario", "scenario_label", "year", "EV_count", "V_i_y"])
    nat = D.national_adoption_rate(fc)
    hist = D.historical(paths, columns=["year", "EV_i_y", "V_i"])
    hnat = D.national_historic_rate(hist)
    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    ax.plot(hnat["year"], hnat["adoption_pct"], color="#111111", lw=2.2, label="Historical (downscaled)")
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
    ax.set_ylabel("EV adoption (%)")
    ax.set_title("National EV adoption trajectories.")
    ax.set_xlim(2010, 2052)
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, ncol=2, loc="upper left")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.text(
        0.01,
        -0.02,
        "National rate is Σ EV / Σ V. S is the 2050 national EV share target used to calibrate K_{i,S}; 2050 realized f_{i,2050} may lie below K_{i,S}.",
        fontsize=7,
        color="#444444",
    )
    fig.tight_layout()
    stem = _stem(paths, "figure_11_national_adoption_trajectories")
    paths_out = save_figure(fig, stem, plt)
    plotted = pd.concat(
        [
            hnat.assign(series="historical", scenario=np.nan),
            nat[["year", "scenario", "adoption_pct", "EV_count", "V"]].assign(series="forecast"),
        ],
        ignore_index=True,
        sort=False,
    )
    data_path = save_plot_data(plotted, stem)
    return _meta(
        figure="11",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_adoption_forecast.parquet; historical_tract_adoption.parquet",
        geo_unit="National (sum of Census tracts)",
        variable="National EV adoption rate",
        scenario="S20, S40, S60, S80, S100",
        year="2010–2050",
        units="EV adoption (%)",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


def fig12_eapi_scatter(paths: Paths, plt) -> dict:
    fc = D.forecast(
        paths,
        year=2050,
        columns=["tract_id", "scenario", "R_i", "penetration"],
    )
    fc["f_2050_pct"] = 100.0 * fc["penetration"]
    fig, axes = plt.subplots(1, 5, figsize=(FIG_W, 3.6), sharex=True, sharey=True)
    plotted = []
    for ax, s in zip(axes, SCENARIOS):
        g = fc[np.isclose(fc["scenario"], s)]
        hb = ax.hexbin(g["R_i"], g["f_2050_pct"], gridsize=40, cmap="YlGnBu", mincnt=1, linewidths=0, rasterized=True)
        ax.set_title(scenario_corner_label(s), fontweight="bold")
        ax.set_xlabel(r"$R_i$")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        plotted.append(g[["tract_id", "scenario", "R_i", "f_2050_pct"]])
    axes[0].set_ylabel(r"$f_{i,2050}$ (EV adoption rate, %)")
    fig.colorbar(hb, ax=axes.tolist(), fraction=0.015, pad=0.02, label="Census tract count")
    fig.suptitle("EV Adoption Potential Index versus 2050 tract EV adoption.", fontsize=12, fontweight="bold")
    fig.subplots_adjust(left=0.06, right=0.92, top=0.82, bottom=0.18, wspace=0.12)
    stem = _stem(paths, "figure_12_eapi_vs_2050_adoption")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(pd.concat(plotted, ignore_index=True), stem)
    return _meta(
        figure="12",
        filename=paths_out["png"].name,
        source="data/outputs/adoption/tract_adoption_forecast.parquet",
        geo_unit="Individual Census tracts (non-map)",
        variable=r"R_i vs f_{i,2050}",
        scenario="S = 0.20–1.00",
        year="2050",
        units="EAPI 0–1; adoption %",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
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
    fig.suptitle("Peak power versus annual energy throughput, S = 1.00, 2050.", fontsize=12, fontweight="bold")
    fig.subplots_adjust(left=0.08, right=0.92, top=0.86, bottom=0.14, wspace=0.12)
    stem = _stem(paths, "figure_13_peak_vs_energy")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(pd.concat(plotted, ignore_index=True), stem)
    return _meta(
        figure="13",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Individual substations (non-map)",
        variable=r"ΔE_{sub}^{X} vs ΔP_{sub}^{X}",
        scenario="S = 1.00; Regular and Smart 100%",
        year="2050",
        units="GWh, MW",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


def fig14_priority(paths: Paths, plt) -> dict:
    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=[0.0, 1.0])
    m["peak_mw"] = m["peak_kw"] / 1e3
    reg = m[np.isclose(m["smart_pct"], 0.0)][["Voronoi_ID", "STATE", "SERVICE", "peak_mw", "EV_count"]].rename(columns={"peak_mw": "regular_mw"})
    smt = m[np.isclose(m["smart_pct"], 1.0)][["Voronoi_ID", "STATE", "SERVICE", "peak_mw"]].rename(columns={"peak_mw": "smart100_mw"})
    sub = reg.merge(smt, on=["Voronoi_ID", "STATE", "SERVICE"], how="inner")
    top_sub = sub.nlargest(20, "regular_mw").sort_values("regular_mw")
    top_sub["label"] = top_sub["STATE"].astype(str) + "  " + top_sub["Voronoi_ID"].astype(str)

    util_s = (
        sub.groupby("SERVICE", as_index=False)
        .agg(regular_mw=("regular_mw", "sum"), smart100_mw=("smart100_mw", "sum"), n=("Voronoi_ID", "nunique"), states=("STATE", lambda s: ",".join(sorted(set(s)))))
    )
    top_u = util_s.nlargest(20, "regular_mw").sort_values("regular_mw")
    top_u["label"] = top_u["SERVICE"].astype(str) + "  (" + top_u["states"].astype(str) + ")"

    fig, axes = plt.subplots(1, 2, figsize=(FIG_W, FIG_H_BARS), sharex=False)
    y = np.arange(len(top_sub))
    h = 0.38
    axes[0].barh(y - h / 2, top_sub["regular_mw"], height=h, color="#0072B2", label="Regular")
    axes[0].barh(y + h / 2, top_sub["smart100_mw"], height=h, color="#D55E00", label="Smart 100%")
    axes[0].set_yticks(y)
    axes[0].set_yticklabels(top_sub["label"], fontsize=7)
    axes[0].set_xlabel("Annual peak EV power increase (MW)")
    axes[0].set_title("A. Top 20 substations")
    axes[0].legend(frameon=False, loc="lower right")

    y = np.arange(len(top_u))
    axes[1].barh(y - h / 2, top_u["regular_mw"], height=h, color="#0072B2", label="Regular")
    axes[1].barh(y + h / 2, top_u["smart100_mw"], height=h, color="#D55E00", label="Smart 100%")
    axes[1].set_yticks(y)
    axes[1].set_yticklabels(top_u["label"], fontsize=7)
    axes[1].set_xlabel("Annual peak EV power increase (MW)")
    axes[1].set_title("B. Top 20 utilities")
    axes[1].legend(frameon=False, loc="lower right")
    for ax in axes:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, axis="x", color="#e6e6e6", lw=0.5)
    fig.suptitle("Highest-priority substations and utilities by peak EV load, S = 1.00, 2050.", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.text(
        0.01,
        0.005,
        "Ranked by Regular ΔP. Substation labels are STATE + Voronoi_ID. Utilities are SERVICE identifiers aggregated across states.",
        fontsize=7,
        color="#444444",
    )
    stem = _stem(paths, "figure_14_priority_substations_utilities")
    paths_out = save_figure(fig, stem, plt)
    plotted = pd.concat(
        [
            top_sub.assign(level="substation"),
            top_u.assign(level="utility", Voronoi_ID=pd.NA),
        ],
        ignore_index=True,
        sort=False,
    )
    data_path = save_plot_data(plotted, stem)
    return _meta(
        figure="14",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Substation / utility",
        variable=r"ΔP_{sub}^{X} ranked",
        scenario="S = 1.00; Regular and Smart 100%",
        year="2050",
        units="MW",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


def fig15_exceedance(paths: Paths, plt) -> dict:
    m = D.metrics(paths, year=2050, scenario=HIGH_ADOPTION, smart_pct=list(SMART_X))
    m["peak_mw"] = m["peak_kw"] / 1e3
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
    ax.set_title("National substation peak-load exceedance curve, S = 1.00, 2050.")
    ax.legend(frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5)
    fig.tight_layout()
    stem = _stem(paths, "figure_15_peak_exceedance")
    paths_out = save_figure(fig, stem, plt)
    data_path = save_plot_data(pd.concat(rows, ignore_index=True), stem)
    return _meta(
        figure="15",
        filename=paths_out["png"].name,
        source="data/outputs/metrics/substation_metrics.parquet",
        geo_unit="Individual substations (non-map)",
        variable=r"ΔP_{sub}^{X} exceedance",
        scenario="S = 1.00; Regular, Smart 25–100%",
        year="2050",
        units="MW",
        extra={"pdf": paths_out["pdf"].name, "plotted_data": data_path.name},
    )


FIGURE_CATALOG = [
    {
        "figure": "1",
        "filename": "figure_01_ev_adoption_rate_2050.png",
        "geographic_resolution": "Census tract",
        "variable": r"100 f_{i,2050}",
        "scenario": "S = 0.20, 0.40, 0.60, 0.80, 1.00",
        "year": "2050",
        "units": "percent",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "2",
        "filename": "figure_02_ev_adoption_counts_2050.png",
        "geographic_resolution": "Census tract",
        "variable": r"EV_{i,2050}",
        "scenario": "S = 0.20, 0.40, 0.60, 0.80, 1.00",
        "year": "2050",
        "units": "EV counts",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "3",
        "filename": "figure_03_logistic_s_curves.png",
        "geographic_resolution": "Selected Census tracts (non-map)",
        "variable": r"f_{i,y,S} with historical penetration",
        "scenario": "S = 0.60",
        "year": "2010–2050",
        "units": "EV adoption rate (%)",
        "source_data": "data/outputs/adoption/historical_tract_adoption.parquet; tract_adoption_forecast.parquet",
    },
    {
        "figure": "4",
        "filename": "figure_04_socioeconomic_data.png",
        "geographic_resolution": "A: Census tract; B: County; C: State",
        "variable": r"r_i^{inc}, r_i^{edu}, state incentive Score",
        "scenario": "n/a (inputs)",
        "year": "ACS / incentive table vintage",
        "units": "A,B: index 0–1; C: score 0–100",
        "source_data": "data/outputs/adoption/tract_features.parquet; data/inputs/adoption/ev_incentive_scores.xlsx",
    },
    {
        "figure": "5",
        "filename": "figure_05_evi_pro_basis_profiles.png",
        "geographic_resolution": "Non-geographic",
        "variable": r"l_{θ,d,t}",
        "scenario": "n/a (basis library)",
        "year": "n/a",
        "units": "kW/EV",
        "source_data": "data/inputs/evi_pro_library/profiles.parquet",
    },
    {
        "figure": "6",
        "filename": "figure_06_smart100_peak_maps.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{1}",
        "scenario": "S = 1.00, Smart 100% (X = 1.00)",
        "year": "2025, 2030, 2040, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "7",
        "filename": "figure_07_regular_peak_maps.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{0}",
        "scenario": "S = 1.00, Regular (X = 0)",
        "year": "2025, 2030, 2040, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "8",
        "filename": "figure_08_regular_vs_smart100_5x2.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{sub}^{0} and ΔP_{sub}^{1}",
        "scenario": "S = 1.00; Regular vs Smart 100%",
        "year": "2025, 2030, 2035, 2040, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "9",
        "filename": "figure_09_substation_peak_violins.png",
        "geographic_resolution": "Individual substations (non-map)",
        "variable": r"ΔP_{sub}^{X}",
        "scenario": "S = 0.60 and S = 1.00; Regular and Smart 100%",
        "year": "2025, 2030, 2035, 2040, 2045, 2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "10A",
        "filename": "figure_10a_managed_charging_participation.png",
        "geographic_resolution": "National sum of substations (non-map)",
        "variable": r"∑(ΔP_sub^0 − ΔP_sub^X)",
        "scenario": "S = 0.20–1.00",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "10B",
        "filename": "figure_10b_peak_deferral_map.png",
        "geographic_resolution": "Substation Voronoi polygon",
        "variable": r"ΔP_{deferral,sub}",
        "scenario": "S = 1.00, Regular vs Smart 100%",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_deferral.parquet",
    },
    {
        "figure": "11",
        "filename": "figure_11_national_adoption_trajectories.png",
        "geographic_resolution": "National (sum of Census tracts)",
        "variable": "National EV adoption rate",
        "scenario": "S20, S40, S60, S80, S100",
        "year": "2010–2050",
        "units": "EV adoption (%)",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet; historical_tract_adoption.parquet",
    },
    {
        "figure": "12",
        "filename": "figure_12_eapi_vs_2050_adoption.png",
        "geographic_resolution": "Individual Census tracts (non-map)",
        "variable": r"R_i vs f_{i,2050}",
        "scenario": "S = 0.20–1.00",
        "year": "2050",
        "units": "EAPI 0–1; adoption %",
        "source_data": "data/outputs/adoption/tract_adoption_forecast.parquet",
    },
    {
        "figure": "13",
        "filename": "figure_13_peak_vs_energy.png",
        "geographic_resolution": "Individual substations (non-map)",
        "variable": r"ΔE_{sub}^{X} vs ΔP_{sub}^{X}",
        "scenario": "S = 1.00; Regular and Smart 100%",
        "year": "2050",
        "units": "GWh, MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "14",
        "filename": "figure_14_priority_substations_utilities.png",
        "geographic_resolution": "Substation / utility",
        "variable": r"ΔP_{sub}^{X} ranked",
        "scenario": "S = 1.00; Regular and Smart 100%",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
    },
    {
        "figure": "15",
        "filename": "figure_15_peak_exceedance.png",
        "geographic_resolution": "Individual substations (non-map)",
        "variable": r"ΔP_{sub}^{X} exceedance",
        "scenario": "S = 1.00; Regular, Smart 25–100%",
        "year": "2050",
        "units": "MW",
        "source_data": "data/outputs/metrics/substation_metrics.parquet",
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
        "PNG and PDF live in `data/outputs/figures/`. Each figure has a sidecar parquet of the values actually plotted (not polygon geometries).",
        "",
        "Geographic resolution is the native resolution of each input or result, not the smallest available polygon.",
        "",
        "| Figure | Filename | Geographic unit | Variable | Scenario | Year | Units | Source data |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            "| {figure} | `{filename}` | {geographic_resolution} | {variable} | {scenario} | {year} | {units} | `{source_data}` |".format(**row)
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
        "Each figure is written as PNG (300 dpi) and PDF. The parquet beside the figure is the table actually plotted (values, not polygon geometries).",
        "",
    ]
    out = paths.out_figures / "README.md"
    out.write_text("\n".join(lines))
    repo_readme = paths.root / "figures" / "README.md"
    repo_readme.parent.mkdir(parents=True, exist_ok=True)
    repo_readme.write_text("\n".join(lines))
    return out


def write_publication_figures(
    paths: Paths | None = None,
    only: list[str] | None = None,
    force_geo: bool = False,
) -> list[dict]:
    paths = paths or Paths()
    paths.out_figures.mkdir(parents=True, exist_ok=True)
    apply_style()
    plt = maybe_mpl()
    if only is None:
        for old in paths.out_figures.glob("figure_*"):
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
    if wanted("6", "06", "7", "07", "8", "08"):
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
        log("Figures: 8  5×2 Regular vs Smart 100%")
        catalog.append(fig08_comparison_5x2(paths, geo, plt, peak_norm=peak_norm, peak_table=peak_table))
    if wanted("9", "09"):
        log("Figures: 9  substation peak violins")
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

    readme = write_figures_readme(paths, catalog)
    log(f"Figures: catalog {readme}")
    return catalog
