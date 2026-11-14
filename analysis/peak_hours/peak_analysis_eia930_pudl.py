#!/usr/bin/env python3
"""
Peak-hour analysis using:
1) EIA Form 930 hourly balancing-authority demand (via PUDL output)
2) FERC Form 714 hourly planning-area demand (via PUDL output)

Outputs (publication layout under peak_analysis_outputs/):
- images/*.png (300 dpi), pdf/*.pdf, svg/*.svg
- data/*.parquet (plotted values)
- *.csv (tabular summaries)

Method:
- Use complete years only (default 2019-2025 for EIA-930; 2006-2025 for FERC-714)
- Analyze annual summer peaks (June-September)
- Convert timestamps to local time before extracting peak hour
- Also calculate the share of summer peak events falling within candidate windows:
  12:00-20:00, 15:00-20:00, and 16:00-21:00 local time
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from evload.figures.style import (  # noqa: E402
    CMAP_PEAK,
    FIG_H_CHART,
    FIG_W,
    TRACT_CURVE_COLORS,
    apply_style,
    save_figure,
    save_plot_data,
)

apply_style()
import matplotlib.pyplot as plt

EIA930_URL = (
    "https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/nightly/"
    "out_eia930__hourly_operations.parquet"
)
FERC714_URL = (
    "https://s3.us-west-2.amazonaws.com/pudl.catalyst.coop/nightly/"
    "out_ferc714__hourly_planning_area_demand.parquet"
)

OUTDIR = Path("peak_analysis_outputs")
IMAGE_DIR = OUTDIR / "images"
PDF_DIR = OUTDIR / "pdf"
SVG_DIR = OUTDIR / "svg"
DATA_DIR = OUTDIR / "data"

# EIA balancing-authority codes for the seven U.S. organized markets.
MARKETS = {
    "CISO": ("CAISO", "America/Los_Angeles"),
    "ERCO": ("ERCOT", "America/Chicago"),
    "MISO": ("MISO", "America/Chicago"),
    "PJM": ("PJM", "America/New_York"),
    "NYIS": ("NYISO", "America/New_York"),
    "ISNE": ("ISO-NE", "America/New_York"),
    "SWPP": ("SPP", "America/Chicago"),
}

MARKET_ORDER = ["CAISO", "ERCOT", "ISO-NE", "MISO", "NYISO", "PJM", "SPP"]
MARKET_COLOR = {
    market: TRACT_CURVE_COLORS[i % len(TRACT_CURVE_COLORS)]
    for i, market in enumerate(MARKET_ORDER)
}

CONTINENTAL_TZ = {
    "America/Los_Angeles": "Pacific",
    "America/Denver": "Mountain",
    "America/Chicago": "Central",
    "America/New_York": "Eastern",
}
TZ_COLOR = {
    tz: TRACT_CURVE_COLORS[i % len(TRACT_CURVE_COLORS)]
    for i, tz in enumerate(CONTINENTAL_TZ)
}

HOUR_TICKS = list(range(0, 24, 2))
HOUR_LABELS = [f"{h:02d}:00" for h in HOUR_TICKS]

# Note: MISO spans Central and Eastern time zones. A single BA-level series cannot be
# perfectly represented by one local clock. America/Chicago is used here as a practical
# convention; the FERC-714 respondent analysis below uses each respondent's reported
# timezone and is the stronger geography-wide validation.


def download(url: str, path: str) -> str:
    if os.path.exists(path):
        print(f"Using cached {path}")
        return path
    print(f"Downloading {url}")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    return path


def summer_filter(df: pd.DataFrame, dt_col: str) -> pd.DataFrame:
    return df[df[dt_col].dt.month.isin([6, 7, 8, 9])].copy()


def normalize_mixed_local_datetime(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    return series.map(
        lambda ts: pd.Timestamp(ts).tz_localize(None) if pd.notna(ts) else pd.NaT
    )


def peak_hour_records(
    df: pd.DataFrame,
    group_cols: list[str],
    dt_col: str,
    demand_col: str,
) -> pd.DataFrame:
    x = df.dropna(subset=[demand_col]).copy()
    idx = x.groupby(group_cols, observed=True)[demand_col].idxmax()
    out = x.loc[idx, group_cols + [dt_col, demand_col]].copy()
    out["peak_hour_local"] = out[dt_col].dt.hour
    return out.reset_index(drop=True)


def candidate_window_summary(hours: pd.Series, label: str) -> list[dict]:
    h = hours.dropna().astype(int)
    n = len(h)

    def share(lo, hi):
        # half-open [lo, hi): e.g. 12-20 means noon through 7:59 pm
        return float(((h >= lo) & (h < hi)).mean()) if n else np.nan

    return [
        {"dataset": label, "metric": "N peak events", "value": n},
        {"dataset": label, "metric": "Share 12:00-20:00", "value": share(12, 20)},
        {"dataset": label, "metric": "Share 15:00-20:00", "value": share(15, 20)},
        {"dataset": label, "metric": "Share 16:00-21:00", "value": share(16, 21)},
        {"dataset": label, "metric": "Median peak hour", "value": float(h.median()) if n else np.nan},
        {"dataset": label, "metric": "Mean peak hour", "value": float(h.mean()) if n else np.nan},
    ]


def style_axes(ax, *, yint: bool = False) -> None:
    from matplotlib.ticker import MaxNLocator

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, color="#e6e6e6", lw=0.5, zorder=0)
    if yint:
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))


def format_hour_axis(ax, *, xmin: int = 0, xmax: int = 23) -> None:
    ax.set_xlim(xmin, xmax)
    ticks = [h for h in HOUR_TICKS if xmin <= h <= xmax]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{h:02d}:00" for h in ticks])


def shade_candidate_windows(ax) -> None:
    ax.axvspan(12, 20, color="#efefef", alpha=0.8, zorder=0)
    ax.axvspan(15, 20, color="#e0e0e0", alpha=0.8, zorder=0)
    ax.axvspan(16, 21, color="#d4d4d4", alpha=0.8, zorder=0)


def add_source_note(fig, text: str) -> None:
    fig.text(
        0.01,
        0.01,
        text,
        ha="left",
        va="bottom",
        fontsize=7,
        color="#666666",
    )


def save_pub_figure(fig, stem: str, plot_df: pd.DataFrame, plt) -> None:
    stem_path = IMAGE_DIR / stem
    save_figure(fig, stem_path, plt, pdf_dir=PDF_DIR, svg_dir=SVG_DIR)
    save_plot_data(plot_df, stem_path, data_dir=DATA_DIR)


def run_eia930(outdir: Path, plt):
    local = download(EIA930_URL, "out_eia930__hourly_operations.parquet")
    cols = [
        "datetime_utc",
        "balancing_authority_code_eia",
        "demand_imputed_pudl_mwh",
        "demand_imputed_eia_mwh",
        "demand_reported_mwh",
    ]
    df = pd.read_parquet(local, columns=cols)
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)

    df["demand_mwh"] = (
        df["demand_imputed_pudl_mwh"]
        .fillna(df["demand_imputed_eia_mwh"])
        .fillna(df["demand_reported_mwh"])
    )
    df = df[df["balancing_authority_code_eia"].isin(MARKETS)].copy()
    df = df[(df["datetime_utc"].dt.year >= 2019) & (df["datetime_utc"].dt.year <= 2025)]

    pieces = []
    for code, (market, tz) in MARKETS.items():
        sub = df[df["balancing_authority_code_eia"] == code].copy()
        if sub.empty:
            print(f"WARNING: no EIA-930 rows for {code}")
            continue
        sub["datetime_local"] = sub["datetime_utc"].dt.tz_convert(tz)
        sub["year"] = sub["datetime_local"].dt.year
        sub["market"] = market
        pieces.append(sub)

    df = pd.concat(pieces, ignore_index=True)
    df["datetime_local"] = normalize_mixed_local_datetime(df["datetime_local"])
    summer = summer_filter(df, "datetime_local")

    peaks = peak_hour_records(
        summer,
        group_cols=["market", "year"],
        dt_col="datetime_local",
        demand_col="demand_mwh",
    )
    peaks.to_csv(outdir / "eia930_market_summer_peak_hour_distribution.csv", index=False)

    ct = (
        peaks.groupby(["market", "peak_hour_local"])
        .size()
        .rename("count")
        .reset_index()
    )

    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    shade_candidate_windows(ax)
    for market in MARKET_ORDER:
        g = ct[ct["market"] == market].sort_values("peak_hour_local")
        if g.empty:
            continue
        ax.plot(
            g["peak_hour_local"],
            g["count"],
            color=MARKET_COLOR[market],
            lw=2.0,
            marker="o",
            ms=5,
            label=market,
            zorder=3,
        )
    format_hour_axis(ax, xmin=14, xmax=22)
    ax.set_xlabel("Local clock hour (summer annual peak)")
    ax.set_ylabel("Market-years")
    ax.legend(frameon=False, ncol=2, loc="upper left")
    style_axes(ax, yint=True)
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    add_source_note(
        fig,
        "Source: EIA Form 930 via PUDL (2019–2025). Shaded bands: candidate peak windows "
        "12:00–20:00, 15:00–20:00, and 16:00–21:00 local.",
    )
    save_pub_figure(fig, "eia930_market_summer_peak_hour_distribution", ct, plt)

    summer["hour_local"] = summer["datetime_local"].dt.hour
    summer["weekday"] = summer["datetime_local"].dt.dayofweek < 5
    wk = summer[summer["weekday"]].copy()
    prof = (
        wk.groupby(["market", "year", "hour_local"], observed=True)["demand_mwh"]
        .mean()
        .reset_index()
    )
    prof["normalized"] = prof.groupby(["market", "year"])["demand_mwh"].transform(
        lambda s: s / s.max()
    )
    prof2 = prof.groupby(["market", "hour_local"])["normalized"].mean().reset_index()

    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    for market in MARKET_ORDER:
        g = prof2[prof2["market"] == market].sort_values("hour_local")
        if g.empty:
            continue
        ax.plot(
            g["hour_local"],
            g["normalized"],
            color=MARKET_COLOR[market],
            lw=2.0,
            marker="o",
            ms=4,
            label=market,
            zorder=3,
        )
    format_hour_axis(ax)
    ax.set_ylim(0.6, 1.02)
    ax.set_xlabel("Local clock hour (summer weekday average)")
    ax.set_ylabel("Load normalized to market-year maximum")
    ax.legend(frameon=False, ncol=2, loc="lower left")
    style_axes(ax)
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    add_source_note(
        fig,
        "Source: EIA Form 930 via PUDL (2019–2025). Weekday-only average; each market-year "
        "normalized to its own summer maximum.",
    )
    save_pub_figure(fig, "eia930_market_summer_daily_profiles", prof2, plt)

    return peaks


def run_ferc714(outdir: Path, plt):
    local = download(FERC714_URL, "out_ferc714__hourly_planning_area_demand.parquet")
    cols = [
        "respondent_id_ferc714",
        "report_date",
        "datetime_utc",
        "timezone",
        "demand_imputed_pudl_mwh",
        "demand_reported_mwh",
    ]
    df = pd.read_parquet(local, columns=cols)
    df["datetime_utc"] = pd.to_datetime(df["datetime_utc"], utc=True)
    df["report_date"] = pd.to_datetime(df["report_date"])
    df["year"] = df["report_date"].dt.year
    df = df[(df["year"] >= 2006) & (df["year"] <= 2025)].copy()
    df["demand_mwh"] = df["demand_imputed_pudl_mwh"].fillna(df["demand_reported_mwh"])

    chunks = []
    for tz, g in df.groupby("timezone", dropna=True):
        try:
            gg = g.copy()
            gg["datetime_local"] = gg["datetime_utc"].dt.tz_convert(str(tz))
            gg["hour_local"] = gg["datetime_local"].dt.hour
            chunks.append(gg)
        except Exception as exc:
            print(f"Skipping timezone {tz!r}: {exc}")

    x = pd.concat(chunks, ignore_index=True)
    x["datetime_local"] = normalize_mixed_local_datetime(x["datetime_local"])
    summer = summer_filter(x, "datetime_local")

    peaks = peak_hour_records(
        summer,
        group_cols=["respondent_id_ferc714", "year", "timezone"],
        dt_col="datetime_local",
        demand_col="demand_mwh",
    )
    peaks.to_csv(outdir / "ferc714_summer_peak_hour_distribution.csv", index=False)

    counts = peaks["peak_hour_local"].value_counts().sort_index()
    bar_df = counts.rename_axis("peak_hour_local").reset_index(name="count")
    cmap = plt.get_cmap(CMAP_PEAK)
    colors = [cmap(0.25 + 0.65 * h / 23.0) for h in bar_df["peak_hour_local"]]

    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    shade_candidate_windows(ax)
    ax.bar(
        bar_df["peak_hour_local"],
        bar_df["count"],
        width=0.85,
        color=colors,
        edgecolor="white",
        linewidth=0.4,
        zorder=3,
    )
    format_hour_axis(ax)
    ax.set_xlabel("Local clock hour (summer annual peak)")
    ax.set_ylabel("Planning-area-years")
    style_axes(ax, yint=True)
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    add_source_note(
        fig,
        "Source: FERC Form 714 via PUDL (2006–2025). One summer annual peak per "
        "planning-area respondent-year.",
    )
    save_pub_figure(fig, "ferc714_summer_peak_hour_distribution", bar_df, plt)

    tz_counts = (
        peaks.groupby(["timezone", "peak_hour_local"])
        .size()
        .rename("count")
        .reset_index()
    )
    tz_plot_rows = []
    fig, ax = plt.subplots(figsize=(FIG_W * 0.78, FIG_H_CHART))
    shade_candidate_windows(ax)
    for tz in CONTINENTAL_TZ:
        g = tz_counts[tz_counts["timezone"] == tz].sort_values("peak_hour_local")
        if g.empty:
            continue
        denom = g["count"].sum()
        share = g["count"] / denom
        tz_plot_rows.append(
            g.assign(share=share, timezone_label=CONTINENTAL_TZ[tz]).rename(
                columns={"count": "planning_area_years"}
            )
        )
        ax.plot(
            g["peak_hour_local"],
            share,
            color=TZ_COLOR[tz],
            lw=2.0,
            marker="o",
            ms=5,
            label=CONTINENTAL_TZ[tz],
            zorder=3,
        )
    format_hour_axis(ax, xmin=12, xmax=22)
    ax.set_xlabel("Local clock hour (summer annual peak)")
    ax.set_ylabel("Share of planning-area-years within timezone")
    ax.set_ylim(0, None)
    ax.legend(frameon=False, title="Local timezone", loc="upper left")
    style_axes(ax)
    fig.tight_layout(rect=[0, 0.03, 1, 1])
    add_source_note(
        fig,
        "Source: FERC Form 714 via PUDL (2006–2025). Continental U.S. timezones only; "
        "each series normalized within its timezone.",
    )
    tz_plot_df = pd.concat(tz_plot_rows, ignore_index=True) if tz_plot_rows else pd.DataFrame()
    save_pub_figure(fig, "ferc714_peak_hour_by_timezone", tz_plot_df, plt)

    return peaks


def main():
    for d in (OUTDIR, IMAGE_DIR, PDF_DIR, SVG_DIR, DATA_DIR):
        d.mkdir(parents=True, exist_ok=True)

    summary = []

    eia_peaks = run_eia930(OUTDIR, plt)
    summary.extend(candidate_window_summary(eia_peaks["peak_hour_local"], "EIA-930 seven markets"))

    ferc_peaks = run_ferc714(OUTDIR, plt)
    summary.extend(candidate_window_summary(ferc_peaks["peak_hour_local"], "FERC-714 planning areas"))

    pd.DataFrame(summary).to_csv(OUTDIR / "summary_metrics.csv", index=False)

    print("\nSummary")
    print(pd.DataFrame(summary).to_string(index=False))
    print(f"\nOutputs written to: {OUTDIR}/")
    print(f"  PNG: {IMAGE_DIR}/")
    print(f"  PDF: {PDF_DIR}/")
    print(f"  SVG: {SVG_DIR}/")
    print(f"  Data: {DATA_DIR}/")


if __name__ == "__main__":
    main()
