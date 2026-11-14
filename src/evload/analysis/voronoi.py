"""Shared Voronoi polygon aggregation for analysis and figures."""

from __future__ import annotations

import numpy as np
import pandas as pd


def aggregate_voronoi_peaks(
    m: pd.DataFrame,
    *,
    value_cols: tuple[str, ...] = ("peak_kw", "annual_kwh", "EV_count"),
    group_cols: tuple[str, ...] = ("Voronoi_ID", "year", "scenario", "smart_pct"),
) -> pd.DataFrame:
    """One row per Voronoi polygon, summing cross-state slices before metrics."""
    cols = [c for c in group_cols if c in m.columns]
    present = [c for c in value_cols if c in m.columns]
    if not cols or not present:
        return m.copy()
    return m.groupby(list(cols), as_index=False)[present].sum()


def pct_change_vs_regular(
    m: pd.DataFrame,
    smart_x: float,
    *,
    group_cols: tuple[str, ...] = ("Voronoi_ID", "year", "scenario"),
) -> pd.Series:
    """Percent change (smart − regular) / regular at the Voronoi polygon level."""
    gcols = [c for c in group_cols if c in m.columns]
    reg = aggregate_voronoi_peaks(
        m[np.isclose(m["smart_pct"], 0.0)],
        value_cols=("peak_kw",),
        group_cols=tuple(gcols) + ("smart_pct",),
    ).rename(columns={"peak_kw": "regular_kw"})
    smt = aggregate_voronoi_peaks(
        m[np.isclose(m["smart_pct"], float(smart_x))],
        value_cols=("peak_kw",),
        group_cols=tuple(gcols) + ("smart_pct",),
    ).rename(columns={"peak_kw": "smart_kw"})
    d = reg.merge(smt, on=gcols, how="inner")
    return pd.Series(
        np.where(
            d["regular_kw"] > 0,
            100.0 * (d["smart_kw"] - d["regular_kw"]) / d["regular_kw"],
            np.nan,
        ),
        index=d.index,
    )
