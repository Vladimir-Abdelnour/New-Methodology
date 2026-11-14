"""Human-readable substation and utility labels from HIFLD / EIA attributes."""

from __future__ import annotations

import pandas as pd

from evload.figures.geo import cache_dir
from evload.paths import Paths
from evload.progress import log


def _gpd():
    import geopandas as gpd

    return gpd


def utility_names(paths: Paths, force: bool = False) -> pd.DataFrame:
    """Map SERVICE (EIA retail-service ID) to NAME. Empty frame if the source is absent."""
    cache = cache_dir(paths) / "utility_names.parquet"
    if cache.exists() and not force:
        return pd.read_parquet(cache)
    src = paths.geography_inputs / "Retail_Service_Territories.geojson"
    if not src.exists():
        return pd.DataFrame(columns=["SERVICE", "utility_name"])
    log("  loading utility names from Retail_Service_Territories.geojson")
    gdf = _gpd().read_file(src, ignore_geometry=True)
    id_col = next((c for c in ("ID", "OBJECTID", "SERVICE") if c in gdf.columns), None)
    name_col = next((c for c in ("NAME", "NAME_1", "utility_name") if c in gdf.columns), None)
    if id_col is None or name_col is None:
        return pd.DataFrame(columns=["SERVICE", "utility_name"])
    out = gdf[[id_col, name_col]].copy()
    out["SERVICE"] = out[id_col].astype(str)
    out["utility_name"] = out[name_col].astype(str).str.strip()
    out = out.drop_duplicates("SERVICE")[["SERVICE", "utility_name"]]
    out.to_parquet(cache, index=False)
    return out


def substation_names(paths: Paths, force: bool = False) -> pd.DataFrame:
    """Map HIFLD ID (Voronoi pt_key) to NAME, CITY, COUNTY, STATE."""
    cache = cache_dir(paths) / "substation_names.parquet"
    if cache.exists() and not force:
        return pd.read_parquet(cache)
    src = paths.geography_inputs / "cleaned_substations_parallel.geojson"
    if not src.exists():
        return pd.DataFrame(columns=["hifld_id", "substation_name", "city", "county", "state"])
    log("  loading substation names from cleaned_substations_parallel.geojson")
    gdf = _gpd().read_file(src, ignore_geometry=True)
    rec = pd.DataFrame(
        {
            "hifld_id": gdf.get("ID", pd.Series(dtype=str)).astype(str),
            "substation_name": gdf.get("NAME", pd.Series(dtype=str)).astype(str).str.strip(),
            "city": gdf.get("CITY", pd.Series(dtype=str)).astype(str).str.strip(),
            "county": gdf.get("COUNTY", pd.Series(dtype=str)).astype(str).str.strip(),
            "state": gdf.get("STATE", pd.Series(dtype=str)).astype(str).str.strip(),
        }
    )
    rec = rec.drop_duplicates("hifld_id")
    rec.to_parquet(cache, index=False)
    return rec


def voronoi_pt_key(voronoi_id) -> str:
    s = str(voronoi_id)
    return s.split("-", 1)[-1] if "-" in s else s


def substation_label(row: pd.Series) -> str:
    """Prefer city/county/name; fall back to STATE + Voronoi_ID."""
    name = str(row.get("substation_name") or "").strip()
    city = str(row.get("city") or "").strip()
    county = str(row.get("county") or "").strip()
    state = str(row.get("STATE") or row.get("state") or "").strip()
    place = city if city and city.upper() not in {"", "NOT AVAILABLE", "NAN"} else county
    if name and name.upper() not in {"", "NOT AVAILABLE", "NAN"} and place:
        return f"{name}, {place}, {state}"
    if place:
        return f"{place}, {state}  {row.get('Voronoi_ID', '')}"
    return f"{state}  {row.get('Voronoi_ID', '')}"


def utility_label(row: pd.Series) -> str:
    name = str(row.get("utility_name") or "").strip()
    if name and name.upper() not in {"", "NOT AVAILABLE", "NAN"}:
        return name
    return str(row.get("SERVICE", ""))
