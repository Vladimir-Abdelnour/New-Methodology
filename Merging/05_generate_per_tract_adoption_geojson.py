"""
05_generate_per_tract_adoption_geojson.py

Per-Tract Adoption GeoJSON and Shapefile Generation
----------------------------------------------------
This script generates geospatial files (GeoJSON and Shapefiles) containing
EV adoption trajectory data at the census tract level.

Inputs:
- Adoption trajectory data: `inputs/adoption_trajectories/adoption_trajectories_S{scenario}.csv`
- Tract boundaries: `inputs/tract_boundaries.geojson`

Outputs:
- GeoJSON files: `outputs/adoption_per_tract/geojson/adoption_trajectories_S{scenario}.geojson`
- Shapefiles: `outputs/adoption_per_tract/shapefiles/adoption_trajectories_S{scenario}.shp`

For each scenario (S20, S40, S60, S80, S100), creates:
- One GeoJSON file with all adoption data (numbers and percentages)
- One Shapefile with the same data

Features:
- Joins adoption trajectory data with tract boundary geometries
- Includes all adoption metrics: fleet numbers, adoption percentages by year (2025-2050)
- Converts CRS to EPSG:4326 (WGS84) for compatibility
- Handles field name truncation for shapefiles (10 character limit)
- Parallel processing: processes multiple scenarios concurrently (memory-aware)
- Each worker loads its own copy of tract boundaries to avoid serialization issues
"""

from __future__ import annotations

import argparse
import logging
import multiprocessing
import os
from pathlib import Path
from typing import List, Optional, Tuple

import geopandas as gpd
import numpy as np
import pandas as pd

try:
    from tqdm import tqdm
except Exception:  # pragma: no cover
    tqdm = None  # type: ignore

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover
    psutil = None  # type: ignore


SCENARIOS: List[str] = ["S20", "S40", "S60", "S80", "S100"]

MAX_GB_PER_WORKER = 1.5  # 2 GB per worker (tract boundaries + adoption data)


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


def load_tract_boundaries(tract_boundaries_path: Path) -> gpd.GeoDataFrame:
    """
    Load tract boundaries GeoJSON file.
    
    Args:
        tract_boundaries_path: Path to tract_boundaries.geojson
        
    Returns:
        GeoDataFrame with tract boundary geometries
    """
    if not tract_boundaries_path.exists():
        raise FileNotFoundError(f"Tract boundaries file not found: {tract_boundaries_path}")
    
    logging.info(f"Loading tract boundaries from: {tract_boundaries_path}")
    gdf = gpd.read_file(tract_boundaries_path, engine="pyogrio")
    
    # Ensure CRS is set (default to EPSG:4326 if not specified)
    if gdf.crs is None:
        logging.warning("No CRS defined in tract boundaries, assuming EPSG:4326")
        gdf.set_crs("EPSG:4326", inplace=True)
    
    # Convert to EPSG:4326 (WGS84) for consistency
    target_crs = "EPSG:4326"
    if gdf.crs.to_string() != target_crs:
        logging.info(f"Reprojecting tract boundaries from {gdf.crs} to {target_crs}")
        gdf = gdf.to_crs(target_crs)
    
    log_memory_usage("After loading tract boundaries")
    return gdf


def load_adoption_trajectories(adoption_file: Path) -> pd.DataFrame:
    """
    Load adoption trajectory CSV file.
    
    Args:
        adoption_file: Path to adoption_trajectories_S{scenario}.csv
        
    Returns:
        DataFrame with adoption trajectory data
    """
    if not adoption_file.exists():
        raise FileNotFoundError(f"Adoption trajectory file not found: {adoption_file}")
    
    logging.info(f"Loading adoption trajectories from: {adoption_file}")
    df = pd.read_csv(adoption_file)
    
    # Ensure tract_id is string for joining
    if "tract_id" in df.columns:
        df["tract_id"] = df["tract_id"].astype(str).str.zfill(11)  # Ensure 11 digits
    
    log_memory_usage("After loading adoption trajectories")
    return df


def find_geoid_column(gdf: gpd.GeoDataFrame) -> Optional[str]:
    """
    Find the GEOID column in the tract boundaries GeoDataFrame.
    Tries common column names: GEOID, GEOID10, GEOID20, tract_id, etc.
    
    Args:
        gdf: GeoDataFrame to search
        
    Returns:
        Column name if found, None otherwise
    """
    possible_names = ["GEOID", "GEOID10", "GEOID20", "tract_id", "TRACT_ID", "geoid", "TRACTCE"]
    
    for col in possible_names:
        if col in gdf.columns:
            return col
    
    # If not found, check for columns containing "GEOID" or "TRACT"
    for col in gdf.columns:
        if "GEOID" in col.upper() or "TRACT" in col.upper():
            return col
    
    return None


def join_adoption_with_boundaries(
    adoption_df: pd.DataFrame,
    boundaries_gdf: gpd.GeoDataFrame
) -> gpd.GeoDataFrame:
    """
    Join adoption trajectory data with tract boundary geometries.
    
    Args:
        adoption_df: DataFrame with adoption trajectory data (has tract_id)
        boundaries_gdf: GeoDataFrame with tract boundaries
        
    Returns:
        GeoDataFrame with joined data
    """
    # Find the GEOID column in boundaries
    geoid_col = find_geoid_column(boundaries_gdf)
    
    if geoid_col is None:
        raise ValueError(
            f"Could not find GEOID column in tract boundaries. "
            f"Available columns: {list(boundaries_gdf.columns)}"
        )
    
    logging.info(f"Using '{geoid_col}' column from tract boundaries for joining")
    
    # Prepare join keys
    # tract_id in adoption_df is 11 digits
    # GEOID in boundaries might be 11 or 15 digits (full FIPS code)
    # We'll try to match on the last 11 digits of GEOID if it's 15 digits
    
    boundaries_join = boundaries_gdf.copy()
    
    # Create a join key from GEOID (use last 11 digits if GEOID is 15 digits)
    if boundaries_join[geoid_col].dtype == 'object':
        # Try to extract last 11 digits
        boundaries_join["_join_key"] = boundaries_join[geoid_col].astype(str).str[-11:].str.zfill(11)
    else:
        boundaries_join["_join_key"] = boundaries_join[geoid_col].astype(str).str.zfill(11)
    
    # Prepare adoption_df join key
    adoption_join = adoption_df.copy()
    adoption_join["_join_key"] = adoption_join["tract_id"].astype(str).str.zfill(11)
    
    # Perform the join
    logging.info(f"Joining {len(adoption_join)} adoption records with {len(boundaries_join)} tract boundaries")
    result = boundaries_join.merge(
        adoption_join.drop(columns=["tract_id"]),  # Drop tract_id since we have _join_key
        on="_join_key",
        how="inner"
    )
    
    # Drop the temporary join key
    result = result.drop(columns=["_join_key"])
    
    # Log join statistics
    matched = len(result)
    total_adoption = len(adoption_df)
    total_boundaries = len(boundaries_gdf)
    
    logging.info(f"Join complete: {matched} tracts matched out of {total_adoption} adoption records")
    if matched < total_adoption:
        logging.warning(f"Warning: {total_adoption - matched} adoption records did not match any tract boundaries")
    if matched < total_boundaries:
        logging.info(f"Note: {total_boundaries - matched} tract boundaries did not have matching adoption data")
    
    log_memory_usage("After joining adoption with boundaries")
    return result


def prepare_gdf_for_shapefile(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Prepare GeoDataFrame for shapefile export:
    - Truncate field names to 10 characters (shapefile limitation)
    - Ensure numeric fields use appropriate dtypes
    
    Args:
        gdf: GeoDataFrame to prepare
        
    Returns:
        Prepared GeoDataFrame with shapefile-compatible column names
    """
    gdf_prep = gdf.copy()
    
    # Build rename dictionary for field names (max 10 chars)
    rename_dict = {}
    seen_names = {}
    
    for col in gdf_prep.columns:
        if col == gdf_prep.geometry.name:
            continue
        
        # Create shapefile-compatible field name (max 10 characters)
        if len(col) > 10:
            short_name = col[:10]
            # Handle duplicates by appending number
            if short_name in seen_names:
                counter = seen_names[short_name]
                short_name = f"{short_name[:8]}{counter:02d}"
                seen_names[col[:10]] = counter + 1
            else:
                seen_names[short_name] = 1
            
            rename_dict[col] = short_name
    
    if rename_dict:
        logging.info(f"Truncating {len(rename_dict)} field names for shapefile compatibility")
        gdf_prep = gdf_prep.rename(columns=rename_dict)
    
    # Ensure all large numeric fields are float64
    for col in gdf_prep.columns:
        if col == gdf_prep.geometry.name:
            continue
        
        if gdf_prep[col].dtype in [np.int32, np.int64]:
            max_val = gdf_prep[col].abs().max() if not gdf_prep[col].isna().all() else 0
            if max_val > 1e9:
                gdf_prep[col] = gdf_prep[col].astype(np.float64)
    
    return gdf_prep


def compute_max_workers() -> int:
    """
    Compute a safe max number of workers based on CPU and memory.
    Uses MAX_GB_PER_WORKER to limit memory usage.
    """
    cpu_count = os.cpu_count() or 1
    max_workers_by_cpu = min(5, cpu_count)  # Cap at 5 (one per scenario max)
    
    if psutil is None:
        # Fallback: use CPU count but cap reasonably
        return min(3, max_workers_by_cpu)
    
    mem = psutil.virtual_memory()
    # Avoid division by zero
    if MAX_GB_PER_WORKER <= 0:
        return min(3, max_workers_by_cpu)
    
    # Use available memory (not total) for more accurate calculation
    available_mem_gb = mem.available / (1024**3)
    # Reserve 10% for system
    available_mem_for_workers_gb = available_mem_gb * 0.90
    max_by_mem = max(int(available_mem_for_workers_gb / MAX_GB_PER_WORKER), 1)
    
    return max(1, min(max_workers_by_cpu, max_by_mem))


def process_scenario_worker(args: Tuple[str, Path, Path, Path, bool]) -> Tuple[str, bool, str]:
    """
    Worker function for processing a single scenario.
    Each worker loads its own copy of tract boundaries to avoid serialization issues.
    
    Args:
        args: Tuple of (scenario, adoption_trajectories_dir, tract_boundaries_path, output_dir, overwrite)
        
    Returns:
        Tuple of (scenario, success, status)
    """
    scenario, adoption_trajectories_dir, tract_boundaries_path, output_dir, overwrite = args
    
    # Setup logging in worker (each process needs its own logger)
    setup_logging()
    logger = logging.getLogger()
    logger.info(f"Worker processing scenario: {scenario}")
    
    try:
        # Load adoption trajectories
        adoption_file = adoption_trajectories_dir / f"adoption_trajectories_{scenario}.csv"
        adoption_df = load_adoption_trajectories(adoption_file)
        
        # Load tract boundaries (each worker loads its own copy)
        boundaries_gdf = load_tract_boundaries(tract_boundaries_path)
        
        # Join adoption data with boundaries
        result_gdf = join_adoption_with_boundaries(adoption_df, boundaries_gdf)
        
        if result_gdf.empty:
            logger.warning(f"No data to export for scenario {scenario}")
            return (scenario, False, "empty")
        
        # Create output directories
        geojson_dir = output_dir / "geojson"
        shapefile_dir = output_dir / "shapefiles"
        geojson_dir.mkdir(parents=True, exist_ok=True)
        shapefile_dir.mkdir(parents=True, exist_ok=True)
        
        # Output file paths
        geojson_path = geojson_dir / f"adoption_trajectories_{scenario}.geojson"
        shapefile_path = shapefile_dir / f"adoption_trajectories_{scenario}.shp"
        
        # Export GeoJSON
        if geojson_path.exists() and not overwrite:
            logger.info(f"GeoJSON already exists, skipping: {geojson_path.name}")
        else:
            logger.info(f"Writing GeoJSON: {geojson_path}")
            result_gdf.to_file(geojson_path, driver="GeoJSON", engine="pyogrio")
            logger.info(f"✓ GeoJSON written: {geojson_path.name} ({len(result_gdf)} features)")
        
        # Export Shapefile
        if shapefile_path.exists() and not overwrite:
            logger.info(f"Shapefile already exists, skipping: {shapefile_path.name}")
        else:
            logger.info(f"Preparing and writing Shapefile: {shapefile_path}")
            # Prepare for shapefile (truncate field names, etc.)
            result_gdf_prep = prepare_gdf_for_shapefile(result_gdf)
            
            # Ensure CRS is EPSG:4326 for shapefile
            if result_gdf_prep.crs is None:
                result_gdf_prep.set_crs("EPSG:4326", inplace=True)
            elif result_gdf_prep.crs.to_string() != "EPSG:4326":
                result_gdf_prep = result_gdf_prep.to_crs("EPSG:4326")
            
            # Write shapefile
            import warnings
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=RuntimeWarning, module="pyogrio")
                result_gdf_prep.to_file(shapefile_path, driver="ESRI Shapefile", engine="pyogrio")
            
            logger.info(f"✓ Shapefile written: {shapefile_path.name} ({len(result_gdf_prep)} features)")
        
        log_memory_usage(f"After processing {scenario}")
        return (scenario, True, "success")
        
    except Exception as e:
        logger.error(f"Error processing scenario {scenario}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return (scenario, False, f"error: {str(e)}")


def process_scenario(
    scenario: str,
    adoption_trajectories_dir: Path,
    boundaries_gdf: gpd.GeoDataFrame,
    output_dir: Path,
    overwrite: bool = False
) -> tuple[bool, str]:
    """
    Process a single scenario: load data, join, and export GeoJSON and Shapefile.
    
    Args:
        scenario: Scenario identifier (e.g., "S20", "S40", "S60", "S80", "S100")
        adoption_trajectories_dir: Directory containing adoption trajectory CSV files
        boundaries_gdf: GeoDataFrame with tract boundaries (already loaded)
        output_dir: Base output directory
        overwrite: If True, overwrite existing files
        
    Returns:
        Tuple of (success: bool, status: str)
    """
    try:
        # Load adoption trajectories
        adoption_file = adoption_trajectories_dir / f"adoption_trajectories_{scenario}.csv"
        adoption_df = load_adoption_trajectories(adoption_file)
        
        # Join adoption data with boundaries
        result_gdf = join_adoption_with_boundaries(adoption_df, boundaries_gdf)
        
        if result_gdf.empty:
            logging.warning(f"No data to export for scenario {scenario}")
            return (False, "empty")
        
        # Create output directories
        geojson_dir = output_dir / "geojson"
        shapefile_dir = output_dir / "shapefiles"
        geojson_dir.mkdir(parents=True, exist_ok=True)
        shapefile_dir.mkdir(parents=True, exist_ok=True)
        
        # Output file paths
        geojson_path = geojson_dir / f"adoption_trajectories_{scenario}.geojson"
        shapefile_path = shapefile_dir / f"adoption_trajectories_{scenario}.shp"
        
        # Export GeoJSON
        if geojson_path.exists() and not overwrite:
            logging.info(f"GeoJSON already exists, skipping: {geojson_path.name}")
        else:
            logging.info(f"Writing GeoJSON: {geojson_path}")
            result_gdf.to_file(geojson_path, driver="GeoJSON", engine="pyogrio")
            logging.info(f"✓ GeoJSON written: {geojson_path.name} ({len(result_gdf)} features)")
        
        # Export Shapefile
        if shapefile_path.exists() and not overwrite:
            logging.info(f"Shapefile already exists, skipping: {shapefile_path.name}")
        else:
            logging.info(f"Preparing and writing Shapefile: {shapefile_path}")
            # Prepare for shapefile (truncate field names, etc.)
            result_gdf_prep = prepare_gdf_for_shapefile(result_gdf)
            
            # Ensure CRS is EPSG:4326 for shapefile
            if result_gdf_prep.crs is None:
                result_gdf_prep.set_crs("EPSG:4326", inplace=True)
            elif result_gdf_prep.crs.to_string() != "EPSG:4326":
                result_gdf_prep = result_gdf_prep.to_crs("EPSG:4326")
            
            # Write shapefile
            import warnings
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=RuntimeWarning, module="pyogrio")
                result_gdf_prep.to_file(shapefile_path, driver="ESRI Shapefile", engine="pyogrio")
            
            logging.info(f"✓ Shapefile written: {shapefile_path.name} ({len(result_gdf_prep)} features)")
        
        log_memory_usage(f"After processing {scenario}")
        return (True, "success")
        
    except Exception as e:
        logging.error(f"Error processing scenario {scenario}: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return (False, f"error: {str(e)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate per-tract adoption GeoJSON and Shapefiles"
    )
    parser.add_argument(
        "--adoption-dir",
        type=Path,
        default=Path("inputs/adoption_trajectories"),
        help="Directory containing adoption trajectory CSV files (default: inputs/adoption_trajectories)",
    )
    parser.add_argument(
        "--tract-boundaries",
        type=Path,
        default=Path("inputs/tract_boundaries.geojson"),
        help="Path to tract boundaries GeoJSON file (default: inputs/tract_boundaries.geojson)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/adoption_per_tract"),
        help="Output directory (default: outputs/adoption_per_tract)",
    )
    parser.add_argument(
        "--scenarios",
        nargs="+",
        default=SCENARIOS,
        help=f"Scenarios to process (default: {SCENARIOS})",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output files",
    )
    
    args = parser.parse_args()
    
    setup_logging()
    
    logging.info("=" * 80)
    logging.info("Per-Tract Adoption GeoJSON and Shapefile Generation")
    logging.info("=" * 80)
    logging.info(f"Adoption trajectories directory: {args.adoption_dir}")
    logging.info(f"Tract boundaries file: {args.tract_boundaries}")
    logging.info(f"Output directory: {args.output_dir}")
    logging.info(f"Scenarios: {args.scenarios}")
    logging.info(f"Overwrite existing files: {args.overwrite}")
    logging.info("")
    
    # Validate inputs
    if not args.adoption_dir.exists():
        raise FileNotFoundError(f"Adoption trajectories directory not found: {args.adoption_dir}")
    
    if not args.tract_boundaries.exists():
        raise FileNotFoundError(f"Tract boundaries file not found: {args.tract_boundaries}")
    
    # Compute max workers based on memory
    max_workers = compute_max_workers()
    
    # Log memory information if available
    if psutil is not None:
        mem = psutil.virtual_memory()
        available_mem_gb = mem.available / (1024**3)
        logging.info(
            "Available memory: %.2f GB, using up to %d parallel workers (max %.1f GB per worker).",
            available_mem_gb,
            max_workers,
            MAX_GB_PER_WORKER,
        )
    else:
        logging.info("Using up to %d parallel workers.", max_workers)
    
    # Prepare job arguments for parallel processing
    job_args = [
        (scenario, args.adoption_dir, args.tract_boundaries, args.output_dir, args.overwrite)
        for scenario in args.scenarios
    ]
    
    # Process scenarios in parallel
    if len(args.scenarios) == 1 or max_workers == 1:
        # Single scenario or single worker: process sequentially
        logging.info("Processing scenarios sequentially...")
        
        # Load tract boundaries once (reused for all scenarios in sequential mode)
        logging.info("Loading tract boundaries (will be reused for all scenarios)...")
        boundaries_gdf = load_tract_boundaries(args.tract_boundaries)
        logging.info(f"Loaded {len(boundaries_gdf)} tract boundaries")
        
        results = {}
        for scenario in args.scenarios:
            logging.info("")
            logging.info(f"{'=' * 80}")
            logging.info(f"Processing scenario: {scenario}")
            logging.info(f"{'=' * 80}")
            
            success, status = process_scenario(
                scenario=scenario,
                adoption_trajectories_dir=args.adoption_dir,
                boundaries_gdf=boundaries_gdf,
                output_dir=args.output_dir,
                overwrite=args.overwrite
            )
            
            results[scenario] = (success, status)
    else:
        # Multiple scenarios: process in parallel
        logging.info(f"Processing {len(args.scenarios)} scenarios in parallel with {max_workers} workers...")
        
        # Use multiprocessing.Pool with spawn context (Windows compatible)
        ctx = multiprocessing.get_context("spawn")
        
        with ctx.Pool(processes=max_workers) as pool:
            # Use imap_unordered for progress tracking if tqdm is available
            if tqdm is not None:
                worker_results = list(
                    tqdm(
                        pool.imap_unordered(process_scenario_worker, job_args),
                        total=len(job_args),
                        desc="Processing scenarios"
                    )
                )
            else:
                worker_results = pool.map(process_scenario_worker, job_args)
        
        # Organize results by scenario
        results = {}
        for scenario, success, status in worker_results:
            results[scenario] = (success, status)
    
    # Summary
    logging.info("")
    logging.info("=" * 80)
    logging.info("Processing Summary")
    logging.info("=" * 80)
    
    for scenario, (success, status) in results.items():
        status_symbol = "✓" if success else "✗"
        logging.info(f"{status_symbol} {scenario}: {status}")
    
    successful = sum(1 for success, _ in results.values() if success)
    total = len(results)
    
    logging.info("")
    logging.info(f"Completed: {successful}/{total} scenarios processed successfully")
    
    if successful == total:
        logging.info("✓ All scenarios processed successfully!")
    else:
        logging.warning(f"⚠ {total - successful} scenario(s) had errors")


if __name__ == "__main__":
    main()
