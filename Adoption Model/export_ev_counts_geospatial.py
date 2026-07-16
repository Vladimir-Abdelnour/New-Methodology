"""
Export EV counts from adoption trajectories to geospatial files (Shapefile + GeoJSON).

Uses census tract polygon boundaries from tiger_cache (TIGER/Line tl_2023_*_tract)
and joins EV counts from outputs/adoption_trajectories/adoption_trajectories_S*.csv.
For each year (2025, 2030, 2035, 2040, 2045, 2050) writes one folder per year
containing all scenarios as polygon layers with EV count attributes.

Runs scenarios in parallel; worker count is capped to keep total RAM under MAX_RAM_GB.

Requires: pandas, geopandas (and thus shapely).
Run: python export_ev_counts_geospatial.py [--year YEAR ...]
  e.g. python export_ev_counts_geospatial.py --year 2030
  e.g. python export_ev_counts_geospatial.py --year 2025 --year 2050

Note: Full run (5 scenarios × 6 years × 2 formats) can take several minutes due to
large polygon layers (~68k tracts per file). TIGER cache expected under tiger_cache/
with subdirs like tl_2023_01_tract, tl_2023_02_tract, ... (one .shp per state).
"""

from __future__ import annotations

import argparse
import logging
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import List, Optional

import pandas as pd

try:
    import geopandas as gpd
except ImportError as e:
    raise ImportError(
        "geopandas and shapely are required. Install with: pip install geopandas"
    ) from e

# -----------------------------------------------------------------------------
# Configuration
# -----------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent
INPUTS_DIR = PROJECT_ROOT / "inputs"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
ADOPTION_DIR = OUTPUTS_DIR / "adoption_trajectories"
TIGER_CACHE = PROJECT_ROOT / "tiger_cache"
OUT_BASE = OUTPUTS_DIR / "ev_counts_geospatial"

# Years and EV columns in adoption CSVs
YEARS = [2025, 2030, 2035, 2040, 2045, 2050]
EV_COLUMNS = [f"EV_{y}" for y in YEARS]

# Scenarios (S20, S40, S60, S80, S100)
SCENARIOS = [20, 40, 60, 80, 100]

# Parallel processing: stay under this RAM (GB) across all workers
MAX_RAM_GB = 18.0
# Rough per-worker peak (GB): TIGER polygons + one adoption CSV + one output GDF
ESTIMATED_RAM_PER_WORKER_GB = 0.7

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# Worker process global: set by _worker_init(), used by process_scenario()
_tracts_gdf: Optional[gpd.GeoDataFrame] = None


def standardize_tract_id(raw: object) -> Optional[str]:
    """Standardize tract ID to 11-digit GEOID for joining."""
    if raw is None:
        return None
    s = str(raw).strip()
    if s == "" or s.lower() == "nan":
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) < 11:
        return None
    return digits[-11:].zfill(11)


def load_tiger_tract_polygons() -> gpd.GeoDataFrame:
    """Load all TIGER tract polygon shapefiles from tiger_cache and merge into one GeoDataFrame."""
    if not TIGER_CACHE.is_dir():
        raise FileNotFoundError(f"TIGER cache directory not found: {TIGER_CACHE}")

    # Find all tl_2023_*_tract directories (containing .shp)
    tract_dirs = sorted(
        d for d in TIGER_CACHE.iterdir()
        if d.is_dir() and d.name.startswith("tl_2023_") and d.name.endswith("_tract")
    )
    if not tract_dirs:
        raise FileNotFoundError(
            f"No tl_2023_*_tract directories found in {TIGER_CACHE}"
        )

    frames = []
    for d in tract_dirs:
        shp_path = d / f"{d.name}.shp"
        if not shp_path.exists():
            logger.warning("Missing shapefile: %s", shp_path)
            continue
        gdf = gpd.read_file(shp_path)
        # Ensure tract_id: TIGER tract files use GEOID or (STATEFP, COUNTYFP, TRACTCE)
        if "GEOID" in gdf.columns:
            gdf["tract_id"] = gdf["GEOID"].astype(str).str.zfill(11)
        elif all(c in gdf.columns for c in ("STATEFP", "COUNTYFP", "TRACTCE")):
            gdf["tract_id"] = (
                gdf["STATEFP"].astype(str).str.zfill(2)
                + gdf["COUNTYFP"].astype(str).str.zfill(3)
                + gdf["TRACTCE"].astype(str).str.zfill(6)
            )
        else:
            logger.warning("No GEOID or STATEFP/COUNTYFP/TRACTCE in %s", shp_path)
            continue
        gdf["tract_id"] = gdf["tract_id"].apply(standardize_tract_id)
        gdf = gdf.dropna(subset=["tract_id"]).copy()
        # Keep only geometry and tract_id to avoid column name clashes when concatenating
        frames.append(gdf[["tract_id", "geometry"]].copy())

    out = gpd.GeoDataFrame(
        pd.concat(frames, ignore_index=True),
        crs=frames[0].crs if frames else "EPSG:4326",
    )
    # Drop duplicate tract_ids (same tract in multiple states shouldn't happen; keep first)
    out = out.drop_duplicates(subset=["tract_id"], keep="first").copy()
    logger.info(
        "Loaded %d tract polygons from %d state shapefiles in %s",
        len(out),
        len(frames),
        TIGER_CACHE,
    )
    return out


def load_adoption_trajectories(scenario: int) -> pd.DataFrame:
    """Load adoption trajectories CSV for one scenario; ensure tract_id and EV columns exist."""
    path = ADOPTION_DIR / f"adoption_trajectories_S{scenario}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Adoption trajectories not found: {path}")
    df = pd.read_csv(path, dtype={"tract_id": str})
    df["tract_id"] = df["tract_id"].apply(standardize_tract_id)
    df = df.dropna(subset=["tract_id"]).copy()
    missing = [c for c in EV_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Adoption file missing EV columns: {missing}")
    logger.info("Loaded %d tracts for scenario S%d from %s", len(df), scenario, path)
    return df


def build_gdf_for_year_scenario(
    adoption: pd.DataFrame,
    tracts_gdf: gpd.GeoDataFrame,
    year: int,
    scenario: int,
) -> gpd.GeoDataFrame:
    """Build a GeoDataFrame of tract polygons with EV count for the given year and scenario."""
    ev_col = f"EV_{year}"
    cols = ["tract_id", ev_col]
    for c in ("county_id", "state_id", "state_name"):
        if c in adoption.columns:
            cols.append(c)
    adf = adoption[[c for c in cols if c in adoption.columns]].copy()
    adf = adf.rename(columns={ev_col: "EV_count"})
    # Join adoption data to tract polygons (inner: only tracts with both geometry and EV data)
    merged = tracts_gdf.merge(adf, on="tract_id", how="inner")
    gdf = gpd.GeoDataFrame(merged, geometry="geometry", crs=tracts_gdf.crs)
    if gdf.crs != "EPSG:4326":
        gdf = gdf.to_crs("EPSG:4326")
    gdf["year"] = year
    gdf["scenario"] = scenario
    return gdf


def _max_workers_for_ram() -> int:
    """Max workers so that (workers * ESTIMATED_RAM_PER_WORKER_GB) stays under MAX_RAM_GB."""
    return max(1, int(MAX_RAM_GB / ESTIMATED_RAM_PER_WORKER_GB))


def _worker_init() -> None:
    """Load TIGER tract polygons once per worker (called in worker process)."""
    global _tracts_gdf
    _tracts_gdf = load_tiger_tract_polygons()


def process_scenario(scenario: int, years: List[int]) -> tuple[int, Optional[str]]:
    """
    Process one scenario: load adoption CSV, build and write shapefile + geojson per year.
    Runs in a worker process; uses global _tracts_gdf set by _worker_init().
    Returns (scenario, None) on success, (scenario, error_message) on failure.
    """
    global _tracts_gdf
    if _tracts_gdf is None:
        return (scenario, "_tracts_gdf not initialized")
    try:
        adoption = load_adoption_trajectories(scenario)
    except Exception as e:
        return (scenario, str(e))
    out_base = OUT_BASE
    for year in years:
        year_dir = out_base / str(year)
        year_dir.mkdir(parents=True, exist_ok=True)
        gdf = build_gdf_for_year_scenario(adoption, _tracts_gdf, year, scenario)
        name = f"EV_counts_S{scenario}"
        shp_path = year_dir / f"{name}.shp"
        gdf.to_file(shp_path, driver="ESRI Shapefile")
        geojson_path = year_dir / f"{name}.geojson"
        gdf.to_file(geojson_path, driver="GeoJSON")
    return (scenario, None)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export EV counts to geospatial files (Shapefile + GeoJSON) by year and scenario."
    )
    parser.add_argument(
        "--year",
        type=int,
        action="append",
        dest="years",
        metavar="YEAR",
        help="Year(s) to export (e.g. --year 2030 or --year 2025 --year 2050). Default: all (2025, 2030, 2035, 2040, 2045, 2050).",
    )
    args = parser.parse_args()
    if args.years:
        invalid = [y for y in args.years if y not in YEARS]
        if invalid:
            parser.error(f"Invalid year(s): {invalid}. Allowed: {YEARS}")
        args.years = sorted(set(args.years))
    else:
        args.years = list(YEARS)
    return args


def main() -> None:
    args = _parse_args()
    years = args.years
    logger.info("Exporting years: %s", years)

    out_base = OUT_BASE
    out_base.mkdir(parents=True, exist_ok=True)

    n_workers = min(
        len(SCENARIOS),
        os.cpu_count() or 4,
        _max_workers_for_ram(),
    )
    n_workers = max(1, n_workers)
    logger.info(
        "Using %d worker(s) (MAX_RAM_GB=%.1f, est %.1f GB/worker)",
        n_workers,
        MAX_RAM_GB,
        ESTIMATED_RAM_PER_WORKER_GB,
    )

    failed = []
    with ProcessPoolExecutor(
        max_workers=n_workers,
        initializer=_worker_init,
        initargs=(),
    ) as executor:
        future_to_scenario = {
            executor.submit(process_scenario, s, years): s for s in SCENARIOS
        }
        for future in as_completed(future_to_scenario):
            scenario = future_to_scenario[future]
            try:
                result_scenario, err = future.result()
                if err:
                    failed.append((result_scenario, err))
                    logger.warning("Scenario S%d failed: %s", result_scenario, err)
                else:
                    logger.info("Completed scenario S%d", result_scenario)
            except Exception as e:
                failed.append((scenario, str(e)))
                logger.exception("Scenario S%d raised: %s", scenario, e)

    if failed:
        logger.warning("Failed scenarios: %s", failed)
    else:
        logger.info("Done. Outputs under %s", out_base)


if __name__ == "__main__":
    main()
