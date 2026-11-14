"""Utility service-territory EV fleet growth table."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evload.paths import Paths


def write_utility_growth_table(paths: Paths, out_dir: Path, *, scenario: float = 0.60) -> Path:
    m = pd.read_parquet(
        paths.out_metrics / "substation_metrics.parquet",
        columns=["SERVICE", "STATE", "Voronoi_ID", "scenario", "year", "smart_pct", "EV_count"],
    )
    m = m[(m["year"].isin([2025, 2035])) & np.isclose(m["scenario"], float(scenario)) & np.isclose(m["smart_pct"], 0.0)]
    m = m.drop_duplicates(["Voronoi_ID", "STATE", "year"])
    y25 = m[m["year"] == 2025].groupby("SERVICE", as_index=False).agg(
        ev_2025=("EV_count", "sum"), states=("STATE", lambda s: ",".join(sorted(set(s)))), n_substations=("Voronoi_ID", "nunique")
    )
    y35 = m[m["year"] == 2035].groupby("SERVICE", as_index=False).agg(ev_2035=("EV_count", "sum"))
    g = y25.merge(y35, on="SERVICE", how="inner")
    g["ev_increase"] = g["ev_2035"] - g["ev_2025"]
    g["pct_increase"] = np.where(g["ev_2025"] > 0, 100.0 * g["ev_increase"] / g["ev_2025"], np.nan)
    g = g.sort_values("ev_increase", ascending=False).reset_index(drop=True)
    g["rank_abs_increase"] = np.arange(1, len(g) + 1)
    g["utility_name"] = g["SERVICE"].astype(str)
    out = out_dir / "service_territory_adoption_growth_S60.parquet"
    g.to_parquet(out, index=False)
    return out
