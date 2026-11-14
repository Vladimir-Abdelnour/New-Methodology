"""Peak vs energy correlation analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from evload.analysis.voronoi import aggregate_voronoi_peaks


def peak_energy_section(m: pd.DataFrame) -> list[str]:
    lines = [
        "## A. Why are annual peak power and annual energy throughput so strongly correlated?",
        "",
        "**Question.** Why does the $\\Delta E_{sub}^{X}$ vs $\\Delta P_{sub}^{X}$ plot appear almost one-dimensional?",
        "",
        "**Analysis performed.** Pearson and Spearman correlations of substation annual energy and annual peak, "
        "aggregated to one row per Voronoi polygon before correlation. Residuals from a log-log OLS identify outliers.",
        "",
    ]
    df = aggregate_voronoi_peaks(m)
    df = df[(df["peak_kw"] > 0) & (df["annual_kwh"] > 0)].copy()
    r_p = stats.pearsonr(df["annual_kwh"], df["peak_kw"])
    r_s = stats.spearmanr(df["annual_kwh"], df["peak_kw"])
    r_log = stats.pearsonr(np.log(df["annual_kwh"]), np.log(df["peak_kw"]))
    lines += [
        "**Quantitative findings (all years, $S$, $X$; Voronoi-aggregated).**",
        "",
        f"- Pearson $r$ = {r_p.statistic:.4f} ($p$ = {r_p.pvalue:.2e})",
        f"- Spearman $\\rho$ = {r_s.statistic:.4f}",
        f"- Pearson in log space = {r_log.statistic:.4f}",
        f"- $n$ = {len(df):,} polygon-$S$-year-$X$ rows",
        "",
        "| Slice | Pearson $r$ | Spearman $\\rho$ | $n$ |",
        "| --- | --- | --- | --- |",
    ]
    for year, g in df.groupby("year"):
        rp = stats.pearsonr(g["annual_kwh"], g["peak_kw"]).statistic
        rs = stats.spearmanr(g["annual_kwh"], g["peak_kw"]).statistic
        lines.append(f"| year {int(year)} | {rp:.4f} | {rs:.4f} | {len(g):,} |")
    for s, g in df.groupby("scenario"):
        rp = stats.pearsonr(g["annual_kwh"], g["peak_kw"]).statistic
        rs = stats.spearmanr(g["annual_kwh"], g["peak_kw"]).statistic
        lines.append(f"| $S$ = {float(s):.2f} | {rp:.4f} | {rs:.4f} | {len(g):,} |")
    for x, g in df.groupby("smart_pct"):
        rp = stats.pearsonr(g["annual_kwh"], g["peak_kw"]).statistic
        rs = stats.spearmanr(g["annual_kwh"], g["peak_kw"]).statistic
        lines.append(f"| $X$ = {float(x):.2f} | {rp:.4f} | {rs:.4f} | {len(g):,} |")

    df["ratio"] = df["peak_kw"] / (df["annual_kwh"] / 8760.0)
    df["peak_per_ev"] = df["peak_kw"] / df["EV_count"].replace(0, np.nan)
    df["energy_per_ev"] = df["annual_kwh"] / df["EV_count"].replace(0, np.nan)
    x = np.log(df["annual_kwh"].to_numpy())
    y = np.log(df["peak_kw"].to_numpy())
    slope, intercept = np.polyfit(x, y, 1)
    resid = y - (slope * x + intercept)
    df = df.assign(log_resid=resid)
    q99 = df["log_resid"].abs().quantile(0.99)
    n_out = int((df["log_resid"].abs() > q99).sum())
    r_ev_p = stats.pearsonr(df["EV_count"], df["peak_kw"])
    r_ev_e = stats.pearsonr(df["EV_count"], df["annual_kwh"])
    lines += [
        "",
        f"- Pearson of $EV_{{sub}}$ vs $\\Delta P$ = {r_ev_p.statistic:.4f}",
        f"- Pearson of $EV_{{sub}}$ vs $\\Delta E$ = {r_ev_e.statistic:.4f}",
        f"- Median peak/mean-kW ratio = {float(df['ratio'].median()):.3f}",
        f"- Median peak kW/EV = {float(df['peak_per_ev'].median()):.4f}; energy kWh/EV = {float(df['energy_per_ev'].median()):.1f}",
        f"- Log-log slope = {slope:.3f}; 99th-percentile |residual| flags {n_out:,} rows ({100*n_out/len(df):.2f}%)",
        "",
        "**Interpretation.** Incremental load scales almost linearly with $EV_{sub}$; peak and energy rank together.",
        "",
    ]
    return lines
