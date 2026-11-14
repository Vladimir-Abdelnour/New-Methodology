"""Run coverage counts for Methods reconciliation."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from evload.paths import Paths


def write_coverage_flag(paths: Paths, out_dir: Path) -> Path:
    manifest_path = paths.out_qa / "reproducibility_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    m = pd.read_parquet(paths.out_metrics / "substation_metrics.parquet")
    s100 = m[(m["year"] == 2050) & np.isclose(m["scenario"], 1.0) & np.isclose(m["smart_pct"], 0.0)]
    n_keys = int(s100.groupby(["Voronoi_ID", "STATE"]).ngroups)
    n_voronoi = int(s100["Voronoi_ID"].nunique())
    payload = {
        "latest_run_n_tracts": manifest.get("n_tracts"),
        "latest_run_n_substations_manifest": manifest.get("n_substations"),
        "latest_run_metric_keys_2050_S100": n_keys,
        "latest_run_unique_voronoi": n_voronoi,
        "run_id": manifest.get("run_id"),
        "timestamp_utc": manifest.get("timestamp_utc"),
        "metrics_rows": int(len(m)),
        "deferral_rows": int(len(pd.read_parquet(paths.out_metrics / "substation_deferral.parquet"))),
        "flag": (
            f"Latest run: n_tracts={manifest.get('n_tracts')}, "
            f"n_substations(manifest)={manifest.get('n_substations')}. "
            f"Metric table 2050 S100 Regular has {n_keys} Voronoi_ID+STATE keys "
            f"({n_voronoi} unique Voronoi IDs)."
        ),
    }
    out = out_dir / "coverage_flag.json"
    out.write_text(json.dumps(payload, indent=2))
    return out
