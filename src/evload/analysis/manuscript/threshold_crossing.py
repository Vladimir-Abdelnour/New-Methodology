"""Substation peak threshold crossing counts."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from evload.analysis.voronoi import aggregate_voronoi_peaks
from evload.paths import Paths


def write_threshold_summary(paths: Paths, out_dir: Path, *, scenario: float = 1.0) -> Path:
    m = pd.read_parquet(paths.out_metrics / "substation_metrics.parquet")
    m = m[np.isclose(m["scenario"], float(scenario)) & m["smart_pct"].isin([0.0, 0.5, 1.0])].copy()
    m["peak_mw"] = m["peak_kw"] / 1e3
    m = aggregate_voronoi_peaks(m, value_cols=("peak_mw",), group_cols=("Voronoi_ID", "year", "smart_pct"))
    n_modeled = int(m["Voronoi_ID"].nunique())
    thresholds = (1.0, 5.0, 10.0, 25.0, 50.0)
    labels = {0.0: "Regular", 0.5: "Smart 50%", 1.0: "Smart 100%"}
    rows = []
    for x in (0.0, 0.5, 1.0):
        part = m[np.isclose(m["smart_pct"], x)]
        for year, gy in part.groupby("year"):
            for thr in thresholds:
                n = int((gy["peak_mw"] > thr).sum())
                rows.append(
                    {
                        "scenario": float(scenario),
                        "smart_pct": float(x),
                        "charging": labels[float(x)],
                        "year": int(year),
                        "threshold_mw": float(thr),
                        "n_above": n,
                        "n_modeled": n_modeled,
                        "pct_above": 100.0 * n / n_modeled if n_modeled else np.nan,
                    }
                )
    out = out_dir / "substation_threshold_summary_S100.parquet"
    pd.DataFrame(rows).to_parquet(out, index=False)
    return out
