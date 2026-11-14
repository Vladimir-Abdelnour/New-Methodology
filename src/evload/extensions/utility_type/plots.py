"""Journal-style utility-ownership comparison figures (Section 3.4)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from evload.extensions.utility_type.compute import THRESHOLDS_MW
from evload.figures.style import FORECAST_YEARS, SCENARIOS, SMART_X, maybe_mpl, save_figure, save_plot_data

PAGE_W = 7.2
OWNERSHIP_LABEL = {
    "investor_owned": "Investor-owned",
    "cooperative": "Cooperative",
    "municipal": "Municipal",
}
OWNERSHIP_SHORT = {
    "investor_owned": "IOU",
    "cooperative": "Cooperative",
    "municipal": "Municipal",
}
# Publication palette: gray = majority/reference class, maroon and gold for
# the two smaller ownership types (ASU maroon / gold; blue reserved for a
# fourth series when needed).
OWNERSHIP_COLOR = {
    "investor_owned": "#606060",
    "cooperative": "#8C1D40",
    "municipal": "#FFC627",
}
OWNERSHIP_EDGE = {
    "investor_owned": "#3A3A3A",
    "cooperative": "#6B1630",
    "municipal": "#B38B12",
}
OWNERSHIP_COLOR_OKABEITO = {
    "investor_owned": "#0072B2",
    "cooperative": "#009E73",
    "municipal": "#D55E00",
}
OWNERSHIP_EDGE_OKABEITO = {
    "investor_owned": "#004C7A",
    "cooperative": "#006B4E",
    "municipal": "#9C3F00",
}
PRIMARY = ("investor_owned", "cooperative", "municipal")
FIGURE_A_DPI = 600


def _threshold_list_text() -> str:
    return ", ".join(f"{t:g}" for t in THRESHOLDS_MW) + " MW"


def _style(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, axis="y", color="#e6e6e6", lw=0.5, zorder=0)
    ax.set_axisbelow(True)


def _export(
    fig,
    out_dir: Path,
    stem: str,
    plt,
    plot_data: pd.DataFrame,
    *,
    dpi: int | None = None,
) -> Path:
    fig_dir = out_dir
    pdf_dir = out_dir / "pdf"
    svg_dir = out_dir / "svg"
    data_dir = out_dir / "data"
    paths_out = save_figure(fig, fig_dir / stem, plt, pdf_dir=pdf_dir, svg_dir=svg_dir, dpi=dpi)
    save_plot_data(plot_data, fig_dir / stem, data_dir=data_dir)
    return paths_out["png"]


def _ownership_counts(frame: pd.DataFrame) -> dict[str, int]:
    return {own: int((frame["ownership_class"] == own).sum()) for own in PRIMARY}


def _draw_figure_a(
    sub: pd.DataFrame,
    *,
    years: list[int],
    counts: dict[str, int],
    floor: float,
    ymax: float,
    fill: dict[str, str],
    edge: dict[str, str],
    plt,
):
    fig, axes = plt.subplots(2, 3, figsize=(PAGE_W, 5.55), sharey=True)
    summary_rows: list[dict] = []
    for ax, year in zip(axes.ravel(), years):
        gy = sub[sub["year"] == int(year)]
        data = []
        positions = []
        for i, own in enumerate(PRIMARY):
            vals = gy.loc[gy["ownership_class"] == own, "peak_mw"].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            plotted = vals[vals >= floor]
            data.append(np.log10(plotted) if plotted.size else np.array([np.nan]))
            positions.append(i)
            q1, med, q3 = (
                np.percentile(vals, [25, 50, 75]) if vals.size else (np.nan, np.nan, np.nan)
            )
            summary_rows.append(
                {
                    "year": int(year),
                    "ownership_class": own,
                    "n": int(vals.size),
                    "n_zero": int((vals == 0).sum()) if vals.size else 0,
                    "p25_mw": float(q1),
                    "p50_mw": float(med),
                    "p75_mw": float(q3),
                    "p90_mw": float(np.percentile(vals, 90)) if vals.size else np.nan,
                    "max_mw": float(vals.max()) if vals.size else np.nan,
                }
            )
            y1 = np.log10(q1) if q1 > 0 else np.nan
            y2 = np.log10(q3) if q3 > 0 else np.nan
            ym = np.log10(med) if med > 0 else np.nan
            if np.isfinite(y1) and np.isfinite(y2):
                ax.plot([i, i], [y1, y2], color="#111111", lw=2.2, solid_capstyle="butt", zorder=4)
            if np.isfinite(ym):
                ax.plot([i - 0.16, i + 0.16], [ym, ym], color="#111111", lw=1.5, zorder=5)
            if vals.size and vals.max() > 0:
                ax.scatter([i], [np.log10(vals.max())], s=7, color="#111111", zorder=6)
        parts = ax.violinplot(data, positions=positions, widths=0.62, showmedians=False, showextrema=False)
        for body, own in zip(parts["bodies"], PRIMARY):
            body.set_facecolor(fill[own])
            body.set_edgecolor(edge[own])
            body.set_linewidth(0.7)
            body.set_alpha(0.90)
            body.set_zorder(2)
        ax.set_xlim(-0.55, 2.55)
        ax.set_xticks(positions)
        ax.set_xticklabels(
            [OWNERSHIP_SHORT[o] for o in PRIMARY],
            fontsize=8,
            rotation=28,
            ha="right",
            rotation_mode="anchor",
        )
        ax.tick_params(axis="x", pad=2)
        ax.set_title(str(year), fontsize=11, pad=4)
        _style(ax)
        ax.autoscale(False)

    tick_lo = int(np.floor(np.log10(floor)))
    tick_hi = int(np.ceil(np.log10(ymax)))
    ticks = list(range(tick_lo, tick_hi + 1))
    lo = float(tick_lo) - 0.05
    hi = max(np.log10(ymax) + 0.08, float(tick_hi) + 0.02)
    for ax in axes.ravel():
        ax.set_ylim(lo, hi)
        ax.set_yticks(ticks)
        ax.set_yticklabels([f"{10 ** t:g}" for t in ticks])
    for ax in axes[0]:
        ax.tick_params(labelbottom=False)

    handles = [
        Patch(
            facecolor=fill[own],
            edgecolor=edge[own],
            linewidth=0.8,
            label=f"{OWNERSHIP_LABEL[own]} ($n$ = {counts[own]:,})",
        )
        for own in PRIMARY
    ]
    fig.subplots_adjust(left=0.14, right=0.985, top=0.94, bottom=0.24, hspace=0.34, wspace=0.16)
    y_center = 0.5 * (axes[0, 0].get_position().y1 + axes[1, 0].get_position().y0)
    fig.supylabel(
        "Annual peak EV load addition [MW]\n(logarithmic scale)",
        fontsize=10,
        y=y_center,
    )
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=3,
        frameon=False,
        fontsize=11,
        handlelength=1.6,
        columnspacing=1.6,
        handletextpad=0.55,
        bbox_to_anchor=(0.54, 0.02),
        borderaxespad=0.0,
    )
    return fig, summary_rows


def figure_a_peak_distributions(polygons: pd.DataFrame, out_dir: Path) -> Path:
    """2×3 violins by forecast year; three ownership types at S = 1, X = 0."""
    plt = maybe_mpl()
    sub = polygons[
        np.isclose(polygons["scenario"], 1.0)
        & np.isclose(polygons["smart_pct"], 0.0)
        & polygons["ownership_class"].isin(PRIMARY)
    ].copy()
    years = list(FORECAST_YEARS)
    counts = _ownership_counts(sub[sub["year"] == years[-1]])
    # Display floor: keep every IQR visible (2025 P25 ≈ 0.006 MW) without a 10⁻⁶ tail.
    floor = 1e-3
    ymax = float(sub["peak_mw"].max())
    kwargs = dict(years=years, counts=counts, floor=floor, ymax=ymax, plt=plt)
    fig, summary_rows = _draw_figure_a(
        sub, fill=OWNERSHIP_COLOR, edge=OWNERSHIP_EDGE, **kwargs
    )
    png = _export(
        fig,
        out_dir,
        "figure_A_peak_distributions_by_ownership",
        plt,
        pd.DataFrame(summary_rows),
        dpi=FIGURE_A_DPI,
    )
    fig_okabe, _ = _draw_figure_a(
        sub, fill=OWNERSHIP_COLOR_OKABEITO, edge=OWNERSHIP_EDGE_OKABEITO, **kwargs
    )
    _export(
        fig_okabe,
        out_dir,
        "figure_A_peak_distributions_by_ownership_okabeito",
        plt,
        pd.DataFrame(summary_rows),
        dpi=FIGURE_A_DPI,
    )
    return png


def figure_b_threshold_exceedance(metrics_long: pd.DataFrame, out_dir: Path) -> Path:
    """Grouped bars: share of substations above MW thresholds in 2050, S = 1, X = 0."""
    plt = maybe_mpl()
    row = metrics_long[
        metrics_long["ownership_class"].isin(PRIMARY)
        & np.isclose(metrics_long["scenario"], 1.0)
        & np.isclose(metrics_long["smart_pct"], 0.0)
        & (metrics_long["year"] == 2050)
    ].copy()
    if row.empty:
        raise ValueError("No metrics for Figure B.")

    x = np.arange(len(THRESHOLDS_MW))
    width = 0.24
    fig, ax = plt.subplots(figsize=(PAGE_W * 1.02, 3.55))
    plot_rows: list[dict] = []
    for i, own in enumerate(PRIMARY):
        r = row[row["ownership_class"] == own].iloc[0]
        vals = [float(r[f"pct_substations_above_{t:g}_mw"]) for t in THRESHOLDS_MW]
        ax.bar(
            x + (i - 1) * width,
            vals,
            width=width,
            label=f"{OWNERSHIP_LABEL[own]} ($n$ = {int(r['n_substations']):,})",
            color=OWNERSHIP_COLOR[own],
            edgecolor=OWNERSHIP_EDGE[own],
            linewidth=0.4,
            zorder=3,
        )
        for thr, val in zip(THRESHOLDS_MW, vals):
            plot_rows.append(
                {
                    "ownership_class": own,
                    "threshold_mw": float(thr),
                    "pct_above": val,
                    "n_substations": int(r["n_substations"]),
                    "n_above": int(r[f"n_substations_above_{thr:g}_mw"]),
                    "year": 2050,
                    "scenario": 1.0,
                    "smart_pct": 0.0,
                }
            )

    ax.set_xticks(x)
    ax.set_xticklabels([f"{t:g}" for t in THRESHOLDS_MW], fontsize=10)
    ax.set_xlabel("Peak addition threshold [MW]")
    ax.set_ylabel("Substations exceeding threshold (%)")
    ax.set_ylim(0, 100)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.legend(frameon=False, loc="upper right", fontsize=11, borderaxespad=0.2)
    _style(ax)
    fig.tight_layout()
    return _export(
        fig,
        out_dir,
        "figure_B_threshold_exceedance_by_ownership",
        plt,
        pd.DataFrame(plot_rows),
        dpi=FIGURE_A_DPI,
    )


def managed_response_similarity(managed: pd.DataFrame, *, scenario: float = 1.0, year: int = 2050) -> dict:
    """Check whether median % peak change vs X = 0 differs across ownership types."""
    sub = managed[(managed["scenario"] == scenario) & (managed["year"] == year)]
    sub = sub[sub["ownership_class"].isin(PRIMARY)]
    pivot = sub.pivot(index="smart_pct", columns="ownership_class", values="median_pct_change_vs_x0")
    spread = pivot.max(axis=1) - pivot.min(axis=1)
    return {
        "max_median_spread_pp": float(spread.max()) if len(spread) else np.nan,
        "per_x_spread_pp": {float(k): float(v) for k, v in spread.to_dict().items()},
    }


def _ecdf_xy(vals: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    v = np.sort(np.asarray(vals, dtype=float))
    v = v[np.isfinite(v)]
    if v.size == 0:
        return v, v
    y = np.arange(1, v.size + 1, dtype=float) / float(v.size)
    return v, y


def _downsample(xs: np.ndarray, ys: np.ndarray, n: int = 800) -> tuple[np.ndarray, np.ndarray]:
    if xs.size <= n:
        return xs, ys
    step = max(xs.size // n, 1)
    return xs[::step], ys[::step]


def _cdf_style(ax) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5, zorder=0)
    ax.set_axisbelow(True)
    ax.set_ylim(0, 1)


def _threshold_guides(ax) -> None:
    for thr in THRESHOLDS_MW:
        ax.axvline(thr, color="#8a8a8a", lw=0.7, ls="--", zorder=1)


def _draw_ownership_curves(
    ax,
    frame: pd.DataFrame,
    *,
    complementary: bool,
    counts: dict[str, int] | None = None,
    y_scale: float = 1.0,
    log: bool = True,
) -> list[dict]:
    rows: list[dict] = []
    for own in PRIMARY:
        vals = frame.loc[frame["ownership_class"] == own, "peak_mw"].to_numpy(dtype=float)
        xs, cdf = _ecdf_xy(vals)
        ys = ((1.0 - cdf) if complementary else cdf) * float(y_scale)
        draw = xs > 0 if log else np.ones(xs.shape, dtype=bool)
        label = OWNERSHIP_LABEL[own]
        if counts is not None:
            label = f"{label} ($n$ = {counts[own]:,})"
        if draw.any():
            ax.step(xs[draw], ys[draw], where="post", color=OWNERSHIP_COLOR[own], lw=1.7, label=label)
        keep_x, keep_y = _downsample(xs, cdf)
        for x, c in zip(keep_x, keep_y):
            rows.append(
                {
                    "ownership_class": own,
                    "peak_mw": float(x),
                    "cdf": float(c),
                    "ccdf": float(1.0 - c),
                    "n": int(vals.size),
                }
            )
    return rows


def _shared_log_xlim(frame: pd.DataFrame) -> tuple[float, float]:
    v = frame["peak_mw"].to_numpy(dtype=float)
    pos = v[np.isfinite(v) & (v > 0)]
    lo = max(float(np.quantile(pos, 0.002)), 1e-3) if pos.size else 1e-3
    hi = float(np.max(pos)) if pos.size else 10.0
    return lo * 0.85, hi * 1.08


LINEAR_XMAX_MW = 80.0


def _shared_linear_xlim(frame: pd.DataFrame) -> tuple[float, float]:
    v = frame["peak_mw"].to_numpy(dtype=float)
    v = v[np.isfinite(v)]
    hi = float(np.max(v)) if v.size else LINEAR_XMAX_MW
    return 0.0, min(LINEAR_XMAX_MW, hi * 1.02)


def _linear_xticks(hi: float) -> np.ndarray:
    hi = float(hi)
    end = max(10.0, np.ceil(hi / 10.0) * 10.0)
    ticks = np.arange(0.0, end + 1e-9, 10.0)
    return ticks[ticks <= hi + 1e-9]


def _apply_linear_ticks(ax, hi: float, *, y_as_percent: bool) -> None:
    ax.set_xlim(0.0, float(hi))
    ax.set_xticks(_linear_xticks(hi))
    if y_as_percent:
        ax.set_ylim(0, 100)
        ax.set_yticks([0, 25, 50, 75, 100])
    else:
        ax.set_ylim(0, 1)
        ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])


def _ownership_handles(plt, counts: dict[str, int]):
    return [
        plt.Line2D(
            [0],
            [0],
            color=OWNERSHIP_COLOR[own],
            lw=2.2,
            label=f"{OWNERSHIP_LABEL[own]} ($n$ = {counts[own]:,})",
        )
        for own in PRIMARY
    ]


def figure_b_peak_cdf(
    polygons: pd.DataFrame,
    out_dir: Path,
    *,
    complementary: bool = False,
    log: bool = True,
) -> Path:
    """Empirical CDF or CCDF of peak additions by ownership (2050, S = 1, X = 0)."""
    plt = maybe_mpl()
    sub = polygons[
        np.isclose(polygons["scenario"], 1.0)
        & np.isclose(polygons["smart_pct"], 0.0)
        & (polygons["year"] == 2050)
        & polygons["ownership_class"].isin(PRIMARY)
    ].copy()
    if sub.empty:
        raise ValueError("No polygon peaks for ownership CDF.")
    counts = _ownership_counts(sub)
    fig, ax = plt.subplots(figsize=(PAGE_W * 0.92, 4.15))
    y_scale = 100.0 if complementary else 1.0
    rows = _draw_ownership_curves(
        ax, sub, complementary=complementary, counts=counts, y_scale=y_scale, log=log
    )
    if complementary:
        for own in PRIMARY:
            vals = sub.loc[sub["ownership_class"] == own, "peak_mw"].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            ys = [100.0 * float(np.mean(vals > thr)) for thr in THRESHOLDS_MW]
            ax.scatter(THRESHOLDS_MW, ys, s=18, color=OWNERSHIP_COLOR[own], zorder=5, edgecolors="white", linewidths=0.4)
    if log or complementary:
        _threshold_guides(ax)
    if log:
        lo, hi = _shared_log_xlim(sub)
        ax.set_xscale("log")
        ax.set_xlim(max(lo, 0.05), hi)
        ax.set_xticks([0.1, 1, 2.5, 5, 10, 25, 100, 500])
        ax.set_xticklabels(["0.1", "1", "2.5", "5", "10", "25", "100", "500"])
        xlab = "Annual peak EV load addition [MW] (logarithmic scale)"
        stem_suffix = ""
        trunc = ""
    else:
        _, hi = _shared_linear_xlim(sub)
        xlab = "Annual peak EV load addition [MW]"
        stem_suffix = "_linear"
        trunc = f" Linear axis truncated at {hi:g} MW; ticks every 10 MW."
    ax.set_xlabel(xlab)
    if complementary:
        ax.set_ylabel("Substations exceeding the indicated addition (%)")
        if not log:
            _apply_linear_ticks(ax, hi, y_as_percent=True)
        else:
            ax.set_ylim(0, 100)
            ax.set_yticks([0, 20, 40, 60, 80, 100])
        stem = "figure_B_peak_ccdf_by_ownership" + stem_suffix
        note = (
            r"$S = 1.00$, $X = 0$, 2050. Complementary empirical CDF within each ownership class. "
            f"Markers and dashed lines are the Figure B thresholds ({_threshold_list_text()})."
            + trunc
        )
    else:
        ax.set_ylabel("Cumulative share of substations")
        stem = "figure_B_peak_cdf_by_ownership" + stem_suffix
        if log:
            cdf_note = (
                f"Dashed lines: {_threshold_list_text()}. Figure B equals one minus this curve at those points."
            )
        else:
            cdf_note = f"Figure B bar heights equal one minus this curve at the {_threshold_list_text()} thresholds."
        note = r"$S = 1.00$, $X = 0$, 2050. Empirical CDF within each ownership class. " + cdf_note + trunc
    ax.legend(frameon=False, loc="lower right" if not complementary else "upper right")
    if complementary:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(True, color="#e6e6e6", lw=0.5, zorder=0)
        ax.set_axisbelow(True)
    else:
        _cdf_style(ax)
        if not log:
            _apply_linear_ticks(ax, hi, y_as_percent=False)
    fig.subplots_adjust(left=0.11, right=0.98, top=0.97, bottom=0.22)
    fig.text(0.5, 0.035, note, ha="center", va="center", fontsize=6.4, color="#333333")
    plot = pd.DataFrame(rows)
    plot["year"] = 2050
    plot["scenario"] = 1.0
    plot["smart_pct"] = 0.0
    return _export(fig, out_dir, stem, plt, plot)


def _cdf_panel_figure(
    polygons: pd.DataFrame,
    out_dir: Path,
    *,
    stem: str,
    panel_values: tuple,
    panel_key: str,
    panel_title,
    fixed: dict[str, float | int],
    xlab: str,
    note: str,
    log: bool = True,
) -> Path:
    plt = maybe_mpl()
    mask = polygons["ownership_class"].isin(PRIMARY)
    for col, val in fixed.items():
        if col == "year":
            mask = mask & (polygons[col] == int(val))
        else:
            mask = mask & np.isclose(polygons[col].astype(float), float(val))
    sub = polygons.loc[mask].copy()
    if sub.empty:
        raise ValueError(f"No polygon peaks for {stem}.")
    last = panel_values[-1]
    if panel_key == "year":
        counts = _ownership_counts(sub[sub["year"] == int(last)])
    else:
        counts = _ownership_counts(sub[np.isclose(sub[panel_key].astype(float), float(last))])
    n = len(panel_values)
    fig, axes = plt.subplots(2, 3, figsize=(PAGE_W, 5.55), sharex=True, sharey=True)
    axes_flat = axes.ravel()
    lo, hi = _shared_log_xlim(sub) if log else _shared_linear_xlim(sub)
    all_rows: list[dict] = []
    for ax, value in zip(axes_flat, panel_values):
        if panel_key == "year":
            gy = sub[sub["year"] == int(value)]
        else:
            gy = sub[np.isclose(sub[panel_key].astype(float), float(value))]
        rows = _draw_ownership_curves(ax, gy, complementary=False, log=log)
        for rec in rows:
            rec[panel_key] = int(value) if panel_key == "year" else float(value)
            rec.update({k: (int(v) if k == "year" else float(v)) for k, v in fixed.items()})
            all_rows.append(rec)
        if log:
            ax.set_xscale("log")
            ax.set_xlim(lo, hi)
        else:
            _apply_linear_ticks(ax, hi, y_as_percent=False)
        ax.set_title(panel_title(value), fontsize=10, pad=3)
        if log:
            _cdf_style(ax)
        else:
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.grid(True, color="#e6e6e6", lw=0.5, zorder=0)
            ax.set_axisbelow(True)
        _threshold_guides(ax)
    for ax in axes_flat[n:]:
        ax.set_visible(False)
    for ax in axes[0]:
        ax.tick_params(labelbottom=False)
    handles = _ownership_handles(plt, counts)
    fig.supylabel("Cumulative share of substations")
    fig.subplots_adjust(left=0.11, right=0.985, top=0.90, bottom=0.24, hspace=0.34, wspace=0.12)
    fig.supxlabel(xlab, y=0.155)
    fig.text(0.5, 0.105, note, ha="center", va="center", fontsize=6.4, color="#333333")
    fig.legend(
        handles=handles,
        loc="upper center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 0.045),
        borderaxespad=0.0,
    )
    return _export(fig, out_dir, stem, plt, pd.DataFrame(all_rows))


def figure_cdf_by_year(polygons: pd.DataFrame, out_dir: Path, *, log: bool = True) -> Path:
    suffix = "" if log else "_linear"
    xlab = "Annual peak EV load addition [MW]" + (" (logarithmic scale)" if log else "")
    note = rf"$S = 1.00$, $X = 0$. Empirical CDF within ownership class. Dashed lines: {_threshold_list_text()}."
    if not log:
        note += f" Linear axis truncated at {LINEAR_XMAX_MW:g} MW."
    return _cdf_panel_figure(
        polygons,
        out_dir,
        stem="figure_B_peak_cdf_by_year" + suffix,
        panel_values=FORECAST_YEARS,
        panel_key="year",
        panel_title=lambda y: str(int(y)),
        fixed={"scenario": 1.0, "smart_pct": 0.0},
        xlab=xlab,
        note=note,
        log=log,
    )


def figure_cdf_by_scenario(polygons: pd.DataFrame, out_dir: Path, *, log: bool = True) -> Path:
    suffix = "" if log else "_linear"
    xlab = "Annual peak EV load addition [MW]" + (" (logarithmic scale)" if log else "")
    note = rf"2050, $X = 0$. Empirical CDF within ownership class. Dashed lines: {_threshold_list_text()}."
    if not log:
        note += f" Linear axis truncated at {LINEAR_XMAX_MW:g} MW."
    return _cdf_panel_figure(
        polygons,
        out_dir,
        stem="figure_B_peak_cdf_by_scenario" + suffix,
        panel_values=SCENARIOS,
        panel_key="scenario",
        panel_title=lambda s: rf"$S = {float(s):.2f}$",
        fixed={"year": 2050, "smart_pct": 0.0},
        xlab=xlab,
        note=note,
        log=log,
    )


def figure_cdf_by_x(polygons: pd.DataFrame, out_dir: Path, *, log: bool = True) -> Path:
    suffix = "" if log else "_linear"
    xlab = "Annual peak EV load addition [MW]" + (" (logarithmic scale)" if log else "")
    note = rf"$S = 1.00$, 2050. Empirical CDF within ownership class. Dashed lines: {_threshold_list_text()}."
    if not log:
        note += f" Linear axis truncated at {LINEAR_XMAX_MW:g} MW."
    return _cdf_panel_figure(
        polygons,
        out_dir,
        stem="figure_B_peak_cdf_by_x" + suffix,
        panel_values=SMART_X,
        panel_key="smart_pct",
        panel_title=lambda x: r"$X = 0$" if float(x) == 0 else rf"$X = {float(x):.2f}$",
        fixed={"year": 2050, "scenario": 1.0},
        xlab=xlab,
        note=note,
        log=log,
    )


def write_cdf_figures(polygons: pd.DataFrame, out_dir: Path) -> dict[str, Path]:
    """Journal-style ownership CDFs: 2050 companion plus year, S, and X panels."""
    return {
        "cdf_2050": figure_b_peak_cdf(polygons, out_dir, complementary=False, log=True),
        "ccdf_2050": figure_b_peak_cdf(polygons, out_dir, complementary=True, log=True),
        "cdf_by_year": figure_cdf_by_year(polygons, out_dir, log=True),
        "cdf_by_scenario": figure_cdf_by_scenario(polygons, out_dir, log=True),
        "cdf_by_x": figure_cdf_by_x(polygons, out_dir, log=True),
        "cdf_2050_linear": figure_b_peak_cdf(polygons, out_dir, complementary=False, log=False),
        "ccdf_2050_linear": figure_b_peak_cdf(polygons, out_dir, complementary=True, log=False),
        "cdf_by_year_linear": figure_cdf_by_year(polygons, out_dir, log=False),
        "cdf_by_scenario_linear": figure_cdf_by_scenario(polygons, out_dir, log=False),
        "cdf_by_x_linear": figure_cdf_by_x(polygons, out_dir, log=False),
    }


def figure_c_managed_charging(managed: pd.DataFrame, out_dir: Path) -> Path | None:
    sim = managed_response_similarity(managed)
    if sim["max_median_spread_pp"] < 1.0:
        return None
    plt = maybe_mpl()
    sub = managed[(managed["scenario"] == 1.0) & (managed["year"] == 2050)]
    sub = sub[sub["ownership_class"].isin(PRIMARY)].copy()
    fig, ax = plt.subplots(figsize=(PAGE_W * 0.85, 3.8))
    for own in PRIMARY:
        g = sub[sub["ownership_class"] == own].sort_values("smart_pct")
        ax.plot(
            g["smart_pct"],
            g["median_pct_change_vs_x0"],
            marker="o",
            ms=4.5,
            lw=1.8,
            color=OWNERSHIP_COLOR[own],
            label=OWNERSHIP_LABEL[own],
        )
    ax.axhline(0, color="#666666", lw=0.8)
    ax.set_xlabel(r"Managed charging fraction, $X$")
    ax.set_ylabel(r"Median peak change vs $X = 0$ (%)")
    ax.set_xticks(list(sorted(sub["smart_pct"].unique())))
    ax.legend(frameon=False)
    _style(ax)
    fig.tight_layout()
    return _export(fig, out_dir, "figure_C_managed_charging_by_ownership", plt, sub)
