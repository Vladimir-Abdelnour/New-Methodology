"""S vs X separability in national peak-percent reductions."""

from __future__ import annotations

import numpy as np
import pandas as pd

from evload.analysis.voronoi import aggregate_voronoi_peaks


def separability_section(m: pd.DataFrame, *, year: int = 2050) -> list[str]:
    lines = [
        "## C. Why do adoption scenario $S$ and managed participation $X$ appear approximately separable?",
        "",
        "**Question.** Do percentage peak changes vs Regular collapse across $S$?",
        "",
        r"**Analysis performed.** For each $S$ and $X$, compute $100(\Delta P_{sub}^{X}-\Delta P_{sub}^{0})/\Delta P_{sub}^{0}$ "
        "at the national aggregate and the median across Voronoi polygons (sign: negative = managed lowers the peak).",
        "",
    ]
    part = m[m["year"] == year].copy()
    part = aggregate_voronoi_peaks(part, group_cols=("Voronoi_ID", "year", "scenario", "smart_pct"))
    rows = []
    for s in sorted(part["scenario"].dropna().unique()):
        sub = part[np.isclose(part["scenario"], float(s))]
        base = sub[np.isclose(sub["smart_pct"], 0.0)].set_index("Voronoi_ID")["peak_kw"]
        p0_sum = float(base.sum())
        for x in sorted(sub["smart_pct"].unique()):
            cur = sub[np.isclose(sub["smart_pct"], float(x))].set_index("Voronoi_ID")["peak_kw"]
            aligned = pd.concat([base.rename("p0"), cur.rename("px")], axis=1).fillna(0.0)
            nat = 100.0 * float((aligned["px"] - aligned["p0"]).sum()) / p0_sum if p0_sum else np.nan
            ratio = np.where(aligned["p0"] > 0, 100.0 * (aligned["px"] - aligned["p0"]) / aligned["p0"], np.nan)
            rows.append(
                {
                    "S": float(s),
                    "X": float(x),
                    "national_pct": nat,
                    "median_sub_pct": float(np.nanmedian(ratio)),
                }
            )
    tab = pd.DataFrame(rows)
    lines += [
        "**Quantitative findings (2050).**",
        "",
        "| $S$ | $X$ | National % vs Regular | Median substation % vs Regular |",
        "| --- | --- | --- | --- |",
    ]
    for rec in tab.itertuples(index=False):
        lines.append(f"| {rec.S:.2f} | {rec.X:.2f} | {rec.national_pct:.2f} | {rec.median_sub_pct:.2f} |")
    lines += ["", "Spread of the national percentage across $S$ at each $X$:"]
    for x, g in tab.groupby("X"):
        lines.append(
            f"- $X$ = {float(x):.2f}: min {g['national_pct'].min():.2f}, max {g['national_pct'].max():.2f}, "
            f"range {g['national_pct'].max()-g['national_pct'].min():.2f} percentage points"
        )
    lines += [
        "",
        "**Interpretation.** Percentage peak change vs Regular is nearly $S$-invariant when county charging mix is fixed.",
        "",
    ]
    return lines
