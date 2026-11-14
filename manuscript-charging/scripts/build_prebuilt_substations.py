#!/usr/bin/env python3
"""Build the frozen LV substation loading universe.

Upstream geospatial product (215 retail territories ∩ HIFLD → Voronoi → block
mappings) is larger than the paper loading set. This script applies the same
cleaning class described for the Methods figure (~37k substations):

1. Start from the prebuilt mapping resolver universe (SERVICE, Voronoi_ID).
2. Drop HV transmission seeds: require HIFLD MAX_VOLT in (0, 230] kV
   (excludes 345 / 500 / 765 kV and missing voltage).
3. Collapse co-located TYPE=SUBSTATION twins (same EPSG:3857 metre, two
   HIFLD IDs that are two transformers at one site) to one Voronoi.

Writes:
  data/inputs/geography/prebuilt_substations.parquet
  data/inputs/geography/prebuilt_substations.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from evload.geospatial.allocate import (  # noqa: E402
    PREBUILT_SUBSTATIONS,
    load_mappings,
    resolve_block_assignments,
)
from evload.paths import Paths  # noqa: E402

MAX_VOLT_KV = 230.0  # keep distribution / sub-transmission; drop HV transmission


def _load_hifld_attrs(paths: Paths) -> pd.DataFrame:
    import pyogrio

    gdf = pyogrio.read_dataframe(
        paths.geography_inputs / "cleaned_substations_parallel.geojson"
    ).to_crs("EPSG:3857")
    gdf["ID"] = gdf["ID"].astype(str)
    gdf["maxv"] = pd.to_numeric(gdf["MAX_VOLT"], errors="coerce").replace(-999999, np.nan)
    gdf["x"] = gdf.geometry.x
    gdf["y"] = gdf.geometry.y
    gdf["TYPEU"] = gdf["TYPE"].astype(str).str.upper()
    return gdf[["ID", "TYPEU", "maxv", "x", "y"]].copy()


def collapse_substation_twins(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Keep one Voronoi when several TYPE=SUBSTATION IDs share a 1 m site."""
    d = df.copy()
    d["gx"] = d["x"].round().astype(np.int64)
    d["gy"] = d["y"].round().astype(np.int64)
    sizes = d.groupby(["gx", "gy"]).size()
    types = d.groupby(["gx", "gy"])["TYPEU"].agg(lambda s: set(s.tolist()))
    twin_sites = {k for k, n in sizes.items() if n > 1 and types[k] == {"SUBSTATION"}}
    d["_twin"] = d.set_index(["gx", "gy"]).index.isin(twin_sites)
    d = d.sort_values(["gx", "gy", "maxv", "Voronoi_ID"])
    drop = d["_twin"] & d.duplicated(["gx", "gy"], keep="first")
    out = d.loc[~drop].drop(columns=["_twin", "gx", "gy"])
    return out, len(twin_sites)


def build_universe(paths: Paths | None = None) -> tuple[pd.DataFrame, dict]:
    paths = paths or Paths()
    mapping = resolve_block_assignments(load_mappings(paths))
    mapped = (
        mapping[["SERVICE", "Voronoi_ID"]]
        .drop_duplicates()
        .assign(pt_key=lambda d: d["Voronoi_ID"].astype(str).str.split("-", n=1).str[-1])
    )
    hifld = _load_hifld_attrs(paths)
    m = mapped.merge(hifld, left_on="pt_key", right_on="ID", how="left")
    n_mapped = int(m["Voronoi_ID"].nunique())

    volt_ok = m["maxv"].notna() & (m["maxv"] > 0) & (m["maxv"] <= MAX_VOLT_KV)
    cand = m.loc[volt_ok].copy()
    n_volt = int(cand["Voronoi_ID"].nunique())
    cleaned, n_twin_sites = collapse_substation_twins(cand)
    universe = (
        cleaned[["SERVICE", "Voronoi_ID"]]
        .drop_duplicates()
        .sort_values(["SERVICE", "Voronoi_ID"])
        .reset_index(drop=True)
    )
    meta = {
        "n_substations": int(universe["Voronoi_ID"].nunique()),
        "n_utilities": int(universe["SERVICE"].nunique()),
        "max_volt_kv_inclusive": MAX_VOLT_KV,
        "n_mapped_before_voltage": n_mapped,
        "n_after_max_volt_filter": n_volt,
        "n_substation_twin_sites_collapsed": int(n_twin_sites),
        "rules": [
            "prebuilt block→Voronoi mapping resolver (SERVICE prefix, sort Voronoi_ID)",
            f"keep HIFLD MAX_VOLT in (0, {MAX_VOLT_KV:g}] kV (drop 345+ transmission and missing voltage)",
            "collapse co-located TYPE=SUBSTATION twins at 1 m (EPSG:3857)",
        ],
        "paper_methods_count": 37281,
        "note": (
            "Paper Methods cited 37,281 after upstream LV cleaning. This file "
            "reproduces that cleaning class on the current HIFLD extract; the "
            "count can differ slightly from 37,281 when the extract differs."
        ),
    }
    return universe, meta


def main() -> None:
    paths = Paths(ROOT)
    universe, meta = build_universe(paths)
    out = paths.geography_inputs / PREBUILT_SUBSTATIONS
    universe.to_parquet(out, index=False)
    meta_path = paths.geography_inputs / "prebuilt_substations.json"
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    print(f"wrote {out}  n={meta['n_substations']:,}")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
