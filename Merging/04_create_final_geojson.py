"""
04_create_final_geojson.py

Priority Substations GeoJSON Export (New Workflow)
-------------------------------------------------
This script generates map-ready GeoJSON files by merging:

- Voronoi geometries:
  `inputs/Geojson (distance cleaned)/*.geojson`

- Core impact results (wide, years as columns):
  `outputs/priority_substations_analysis/core_impact_by_scenario/{S20,S40,S60,S80,S100}/{charging_profile}.csv`

For each (scenario, charging_profile, year) combination, the output GeoJSON includes BOTH:
- `delta_P_peak_kw`   (from `peak_kw_{year}`)
- `delta_E_annual_kwh` (from `annual_kwh_{year}`)

Outputs are written as one file per year, organized by scenario and charging profile:

outputs/create_final_geojson/geojson_by_scenario/
└── S{scenario}/
    └── {charging_profile}/
        └── core_impact_{scenario}_{charging_profile}_{year}.geojson

See `README_create_final_geojson.md` for details.
"""

from __future__ import annotations

import argparse
import gc
import logging
import multiprocessing
import os
import re
import time
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Set, Tuple

import geopandas as gpd
import pandas as pd

try:
    from tqdm import tqdm
except Exception:  # pragma: no cover
    tqdm = None  # type: ignore

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover
    psutil = None  # type: ignore


DEFAULT_SCENARIOS: List[str] = ["S20", "S40", "S60", "S80", "S100"]
DEFAULT_CHARGING_PROFILES: List[str] = ["regular", "smart_25", "smart_50", "smart_75", "smart_100"]

YEAR_COL_RE = re.compile(r"^(peak_kw|annual_kwh)_(\d{4})$")

MAX_GB_PER_WORKER = 10 / 3  # ~3.33 GB per worker (10 GB total with 3 workers max)


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # Suppress Fiona warnings (if Fiona is installed via geopandas stack)
    logging.getLogger("fiona").setLevel(logging.ERROR)


def log_memory_usage(stage_name: str) -> None:
    if psutil is None:
        return
    try:
        process = psutil.Process()
        memory_mb = process.memory_info().rss / (1024 * 1024)
        logging.info(f"[Memory Usage] {stage_name}: {memory_mb:.2f} MB")
    except Exception:
        # Memory logging should never break the pipeline
        return


def _iter_progress(items: Sequence[Path], desc: str) -> Iterable[Path]:
    if tqdm is None:
        return items
    return tqdm(items, desc=desc)


def read_geojson_file(file_path: Path) -> Optional[gpd.GeoDataFrame]:
    try:
        return gpd.read_file(file_path, engine="pyogrio")
    except Exception as e:
        logging.error(f"Error reading GeoJSON file {file_path}: {e}")
        return None


def load_national_voronoi_geometry(geojson_dir: Path) -> gpd.GeoDataFrame:
    if not geojson_dir.exists():
        raise FileNotFoundError(f"Voronoi GeoJSON directory not found: {geojson_dir}")

    geojson_files = sorted(geojson_dir.glob("*.geojson"))
    if not geojson_files:
        raise FileNotFoundError(f"No GeoJSON files found in: {geojson_dir}")

    gdfs: List[gpd.GeoDataFrame] = []
    # Target CRS: WGS84 (EPSG:4326) - Standard for GeoJSON
    target_crs = "EPSG:4326"

    for fp in _iter_progress(geojson_files, desc="Loading Voronoi geometries"):
        gdf = read_geojson_file(fp)
        if gdf is None or gdf.empty:
            continue
        if "Voronoi_ID" not in gdf.columns:
            logging.warning(f"Missing Voronoi_ID in geometry file, skipping: {fp.name}")
            continue
        
        # Ensure consistent CRS (reproject if necessary)
        if gdf.crs != target_crs:
            try:
                gdf = gdf.to_crs(target_crs)
            except Exception as e:
                logging.warning(f"Failed to reproject {fp.name} to {target_crs}: {e}")
                continue
                
        gdfs.append(gdf)

    if not gdfs:
        raise RuntimeError(f"No valid Voronoi geometries loaded from: {geojson_dir}")

    # Concatenate all (now consistent) GeoDataFrames
    combined = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True), crs=target_crs)
    combined["Voronoi_ID"] = combined["Voronoi_ID"].astype(str).str.strip()

    return combined


def parse_csv_list(value: Optional[str]) -> Optional[List[str]]:
    if value is None:
        return None
    items = [v.strip() for v in value.split(",") if v.strip()]
    return items or None


def extract_available_years(columns: Iterable[str]) -> List[int]:
    peak_years: Set[int] = set()
    annual_years: Set[int] = set()

    for col in columns:
        m = YEAR_COL_RE.match(col)
        if not m:
            continue
        metric, year_s = m.group(1), m.group(2)
        year_i = int(year_s)
        if metric == "peak_kw":
            peak_years.add(year_i)
        elif metric == "annual_kwh":
            annual_years.add(year_i)

    years = sorted(peak_years.intersection(annual_years))
    return years


def load_core_impact_wide(csv_path: Path) -> pd.DataFrame:
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        raise FileNotFoundError(f"Core impact CSV missing or empty: {csv_path}")

    df = pd.read_csv(csv_path, dtype={"Voronoi_ID": str, "SERVICE": str}, low_memory=False)
    if "Voronoi_ID" not in df.columns:
        raise ValueError(f"Missing required column Voronoi_ID in: {csv_path}")

    df["Voronoi_ID"] = df["Voronoi_ID"].astype(str).str.strip()
    if "SERVICE" in df.columns:
        df["SERVICE"] = df["SERVICE"].astype(str).str.strip()
    return df


def build_impacts_for_year(
    wide_df: pd.DataFrame, *, scenario: str, charging_profile: str, year: int
) -> pd.DataFrame:
    peak_col = f"peak_kw_{year}"
    annual_col = f"annual_kwh_{year}"

    missing = [c for c in [peak_col, annual_col] if c not in wide_df.columns]
    if missing:
        raise ValueError(f"Missing required year columns {missing} for year={year}")

    keep_cols: List[str] = ["Voronoi_ID"]
    for optional in ["SERVICE", "SERVICE_NAME"]:
        if optional in wide_df.columns:
            keep_cols.append(optional)
    keep_cols += [peak_col, annual_col]

    out = wide_df[keep_cols].copy()
    out = out.rename(
        columns={
            peak_col: "delta_P_peak_kw",
            annual_col: "delta_E_annual_kwh",
        }
    )
    out["scenario"] = scenario
    out["charging_profile"] = charging_profile
    out["year"] = year

    # Ensure numeric metrics
    out["delta_P_peak_kw"] = pd.to_numeric(out["delta_P_peak_kw"], errors="coerce").fillna(0.0)
    out["delta_E_annual_kwh"] = pd.to_numeric(out["delta_E_annual_kwh"], errors="coerce").fillna(0.0)

    return out


def compute_max_workers() -> int:
    """
    Compute a safe max number of workers based on CPU and memory.
    Caps workers at 3 as requested (one per scenario).
    """
    cpu_count = os.cpu_count() or 1
    max_workers_by_cpu = min(3, cpu_count)

    if psutil is None:
        # Fallback: no memory-based cap available
        return max_workers_by_cpu

    mem = psutil.virtual_memory()
    # Avoid division by zero
    if MAX_GB_PER_WORKER <= 0:
        return max_workers_by_cpu

    # Use available memory (not total) for more accurate calculation
    available_mem_gb = mem.available / (1024**3)
    # Reserve 10% for system
    available_mem_for_workers_gb = available_mem_gb * 0.90
    max_by_mem = max(int(available_mem_for_workers_gb / MAX_GB_PER_WORKER), 1)
    
    return max(1, min(max_workers_by_cpu, max_by_mem))


def process_scenario_worker(
    scenario: str,
    voronoi_geojson_dir: Path,
    core_impact_dir: Path,
    out_base_dir: Path,
    profiles: List[str],
    year_filter: Optional[int],
    overwrite: bool,
) -> None:
    """
    Worker entry point for each scenario:
        - Load Voronoi geometry
        - Process all charging profiles for this scenario
        - Generate GeoJSON outputs for all years
    """
    setup_logging()
    logger = logging.getLogger()
    
    scenario_dir = core_impact_dir / scenario
    if not scenario_dir.exists():
        logger.warning(f"Scenario directory not found, skipping: {scenario_dir}")
        return

    logger.info(f"Processing scenario {scenario}")
    log_memory_usage(f"Worker start for scenario={scenario}")

    # Load Voronoi geometry (each worker loads its own copy)
    logger.info(f"Loading Voronoi geometry for scenario={scenario}")
    voronoi_gdf = load_national_voronoi_geometry(voronoi_geojson_dir)
    logger.info(f"Loaded Voronoi geometries: rows={len(voronoi_gdf):,} cols={len(voronoi_gdf.columns):,}")
    log_memory_usage(f"After loading geometry for scenario={scenario}")

    for profile in profiles:
        start_profile = time.time()
        csv_path = scenario_dir / f"{profile}.csv"
        if not csv_path.exists():
            logger.warning(f"Core impact file not found, skipping: {csv_path}")
            continue

        logger.info(f"Loading core impact data: scenario={scenario} profile={profile}")
        wide_df = load_core_impact_wide(csv_path)
        years = extract_available_years(wide_df.columns)
        if not years:
            logger.warning(f"No year columns found in {csv_path.name}. Skipping.")
            continue

        years_to_run = [y for y in years if year_filter is None or y == year_filter]
        if not years_to_run:
            logger.warning(
                f"No matching years to run for scenario={scenario} profile={profile}. "
                f"Available years={years}"
            )
            continue

        out_dir = out_base_dir / scenario / profile
        out_dir.mkdir(parents=True, exist_ok=True)

        for year in years_to_run:
            out_file = out_dir / f"core_impact_{scenario}_{profile}_{year}.geojson"
            if out_file.exists() and not overwrite:
                logger.info(f"Output exists, skipping: {out_file}")
                continue

            impacts_df = build_impacts_for_year(wide_df, scenario=scenario, charging_profile=profile, year=year)
            merged = voronoi_gdf.merge(impacts_df, on="Voronoi_ID", how="left")

            # Fill missing impacts (polygons with no modeled impact row)
            merged["delta_P_peak_kw"] = merged["delta_P_peak_kw"].fillna(0.0)
            merged["delta_E_annual_kwh"] = merged["delta_E_annual_kwh"].fillna(0.0)

            missing_both = ((merged["delta_P_peak_kw"] == 0.0) & (merged["delta_E_annual_kwh"] == 0.0)).sum()
            logger.info(
                f"Writing GeoJSON: {out_file.name} "
                f"(rows={len(merged):,}, zeros_for_both_metrics={missing_both:,})"
            )

            merged.to_file(out_file, driver="GeoJSON", engine="pyogrio")
            gc.collect()

        logger.info(
            f"Finished scenario={scenario} profile={profile} in {time.time() - start_profile:.2f}s"
        )
        log_memory_usage(f"After scenario={scenario} profile={profile}")

    logger.info(f"Completed scenario {scenario}")
    log_memory_usage(f"Worker end for scenario={scenario}")


def generate_geojsons(args: argparse.Namespace) -> None:
    base_dir = Path(__file__).resolve().parent
    voronoi_geojson_dir = base_dir / "inputs" / "Geojson (distance cleaned)"
    core_impact_dir = base_dir / "outputs" / "priority_substations_analysis" / "core_impact_by_scenario"
    out_base_dir = base_dir / "outputs" / "create_final_geojson" / "geojson_by_scenario"

    scenarios = parse_csv_list(args.scenario) or DEFAULT_SCENARIOS
    profiles = parse_csv_list(args.profile) or DEFAULT_CHARGING_PROFILES
    year_filter = int(args.year) if args.year is not None else None

    setup_logging()
    logger = logging.getLogger()
    logger.info("--- Priority Substations GeoJSON Export ---")
    logger.info(f"Scenarios: {scenarios}")
    logger.info(f"Charging profiles: {profiles}")
    logger.info(f"Year filter: {year_filter if year_filter is not None else 'ALL'}")
    logger.info(f"Overwrite: {args.overwrite}")

    max_workers = compute_max_workers()
    
    # Log memory information if available
    if psutil is not None:
        mem = psutil.virtual_memory()
        available_mem_gb = mem.available / (1024**3)
        logger.info(
            "Available memory: %.2f GB, using up to %d parallel workers for scenarios.",
            available_mem_gb,
            max_workers,
        )
    else:
        logger.info("Using up to %d parallel workers for scenarios.", max_workers)

    # Prepare job arguments for parallel processing
    job_args = [
        (
            scenario,
            voronoi_geojson_dir,
            core_impact_dir,
            out_base_dir,
            profiles,
            year_filter,
            args.overwrite,
        )
        for scenario in scenarios
    ]

    # Use multiprocessing.Pool with spawn context (like priority_substations_analysis.py)
    ctx = multiprocessing.get_context("spawn")
    with ctx.Pool(processes=max_workers) as pool:
        # Process scenarios in parallel with progress tracking
        if tqdm is not None:
            list(
                tqdm(
                    pool.starmap(process_scenario_worker, job_args),
                    total=len(job_args),
                    desc="Processing Scenarios",
                )
            )
        else:
            pool.starmap(process_scenario_worker, job_args)

    logger.info("All requested outputs complete.")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    parser = argparse.ArgumentParser(
        description=(
            "Generate per-year GeoJSON files by merging Voronoi geometries with "
            "priority_substations core impact outputs (S20/S40/S60/S80/S100)."
        )
    )
    parser.add_argument(
        "--scenario",
        type=str,
        help="Comma-separated scenarios to run (default: S20,S40,S60,S80,S100). Example: --scenario S60,S100",
    )
    parser.add_argument(
        "--profile",
        type=str,
        help="Comma-separated charging profiles to run (default: regular,smart_25,smart_50,smart_75,smart_100).",
    )
    parser.add_argument(
        "--year",
        type=int,
        help="Optional: run a single year (e.g., 2030). Default runs all available years in each profile CSV.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output GeoJSON files if they already exist.",
    )
    args = parser.parse_args()
    generate_geojsons(args)
