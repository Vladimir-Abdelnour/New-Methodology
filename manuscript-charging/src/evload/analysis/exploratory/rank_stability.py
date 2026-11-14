"""Substation rank stability across managed-charging participation."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from evload.analysis.voronoi import aggregate_voronoi_peaks


def rank_stability_section(m: pd.DataFrame, *, year: int = 2050) -> list[str]:
    lines = [
        "## B. How stable are substation priority rankings across charging scenarios?",
        "",
        "**Question.** Do Regular and Smart 25–100% change *which* substations are highest priority, or mainly the magnitude of their peaks?",
        "",
        "**Analysis performed.** For 2050 and each $S$, rank Voronoi polygons by summed $\\Delta P_{sub}^{X}$ and compare $X$ against Regular.",
        "",
    ]
    part = m[m["year"] == year].copy()
    part = aggregate_voronoi_peaks(part, group_cols=("Voronoi_ID", "year", "scenario", "smart_pct"))
    rows = []
    for s in sorted(part["scenario"].dropna().unique()):
        sub = part[np.isclose(part["scenario"], float(s))]
        base = sub[np.isclose(sub["smart_pct"], 0.0)][["Voronoi_ID", "peak_kw"]].sort_values("peak_kw", ascending=False)
        base = base.reset_index(drop=True)
        base["rank0"] = np.arange(1, len(base) + 1)
        n = len(base)
        top20_0 = set(base.head(20)["Voronoi_ID"])
        top100_0 = set(base.head(100)["Voronoi_ID"])
        topdec_0 = set(base.head(max(1, n // 10))["Voronoi_ID"])
        for x in (0.25, 0.5, 0.75, 1.0):
            cur = sub[np.isclose(sub["smart_pct"], x)][["Voronoi_ID", "peak_kw"]]
            merged = base.merge(cur, on="Voronoi_ID", suffixes=("_0", "_x"))
            rho = stats.spearmanr(merged["peak_kw_0"], merged["peak_kw_x"]).statistic
            cur_s = cur.sort_values("peak_kw", ascending=False)
            t20 = set(cur_s.head(20)["Voronoi_ID"])
            t100 = set(cur_s.head(100)["Voronoi_ID"])
            tdec = set(cur_s.head(max(1, n // 10))["Voronoi_ID"])
            rows.append(
                {
                    "S": float(s),
                    "X": float(x),
                    "spearman": rho,
                    "top20_overlap": len(top20_0 & t20) / 20.0,
                    "top100_overlap": len(top100_0 & t100) / 100.0,
                    "topdecile_overlap": len(topdec_0 & tdec) / max(1, n // 10),
                }
            )
    tab = pd.DataFrame(rows)
    lines += [
        "**Quantitative findings (2050; Voronoi-aggregated).**",
        "",
        "| $S$ | $X$ | Spearman $\\rho$ vs Regular | Top-20 overlap | Top-100 overlap | Top-decile overlap |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for rec in tab.itertuples(index=False):
        lines.append(
            f"| {rec.S:.2f} | {rec.X:.2f} | {rec.spearman:.4f} | {100*rec.top20_overlap:.0f}% | "
            f"{100*rec.top100_overlap:.0f}% | {100*rec.topdecile_overlap:.1f}% |"
        )
    lines += [
        "",
        f"Median Spearman vs Regular across $S$ and $X$ = {tab['spearman'].median():.4f}. "
        f"Median top-20 overlap = {100*tab['top20_overlap'].median():.0f}%.",
        "",
        "**Interpretation.** Charging strategy changes peak magnitudes but rarely reshuffles top-priority substations.",
        "",
    ]
    return lines
