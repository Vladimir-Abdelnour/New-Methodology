"""
05_convert_to_shp.py

GeoJSON to Shapefile Conversion
--------------------------------
This script converts GeoJSON files from:
  `outputs/create_final_geojson/geojson_by_scenario/`

to shapefile format (.shp) in:
  `outputs/convert_to_shp/shapefiles_by_scenario/`

Maintains the same directory structure:
  S{scenario}/{charging_profile}/core_impact_{scenario}_{charging_profile}_{year}.shp

Features:
- Converts CRS to EPSG:4326 (WGS84) for ArcGIS compatibility
- Handles field name truncation (shapefiles limit to 10 characters)
- Uses parallel processing with dynamic memory measurement
- Automatically measures actual memory usage per worker and optimizes worker count
- Skips files that have already been converted

Note: Shapefiles have limitations on numeric field width (13 digits for floats).
Very large values (>1e9) may experience precision loss but will still be written.
Field names longer than 10 characters are automatically truncated.
"""

from __future__ import annotations

import argparse
import gc
import logging
import multiprocessing
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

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


# Will be dynamically measured - no fixed value
MEASURED_GB_PER_WORKER: Optional[float] = None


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


def prepare_gdf_for_shapefile(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Prepare GeoDataFrame for shapefile export:
    - Truncate field names to 10 characters (shapefile limitation)
    - Ensure numeric fields use appropriate dtypes (float64 for large numbers)
    - Handle potential duplicate names after truncation
    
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
            # Try to create meaningful shortened names
            if "delta_E_annual_kwh" in col:
                new_name = "delta_E_kw"
            elif "delta_P_peak_kw" in col:
                new_name = "delta_P_kw"
            elif "charging_profile" in col:
                new_name = "chrg_prof"
            elif "Voronoi_ID" in col:
                new_name = "Voronoi_ID"
            else:
                # Generic truncation
                new_name = col[:10]
        else:
            new_name = col
        
        # Handle duplicates
        if new_name in seen_names:
            counter = seen_names[new_name]
            seen_names[new_name] += 1
            # Make unique while staying under 10 chars
            if len(new_name) >= 9:
                new_name = new_name[:8] + str(counter)
            else:
                new_name = new_name + str(counter)
        else:
            seen_names[new_name] = 1
        
        rename_dict[col] = new_name
    
    # Rename columns
    gdf_prep = gdf_prep.rename(columns=rename_dict)
    
    # Ensure large numeric fields use float64 to handle large values
    for col in gdf_prep.columns:
        if col == gdf_prep.geometry.name:
            continue
        
        if gdf_prep[col].dtype in [np.int32, np.int64]:
            # Check if values are large enough to need float
            max_val = gdf_prep[col].abs().max() if not gdf_prep[col].isna().all() else 0
            if max_val > 2e9:  # int32 max is ~2.1e9
                gdf_prep[col] = gdf_prep[col].astype(np.float64)
        elif gdf_prep[col].dtype == np.float32:
            # Use float64 for better precision and to handle large values
            gdf_prep[col] = gdf_prep[col].astype(np.float64)
    
    return gdf_prep


def convert_geojson_to_shapefile(geojson_path: Path, shapefile_path: Path, overwrite: bool = False) -> tuple[bool, str]:
    """
    Convert a single GeoJSON file to shapefile format.
    Handles field name truncation, field widths, and CRS conversion for ArcGIS compatibility.
    
    Args:
        geojson_path: Path to input GeoJSON file
        shapefile_path: Path to output shapefile (without .shp extension, or with .shp)
        overwrite: If True, overwrite existing shapefile
        
    Returns:
        Tuple of (success: bool, status: str) where status is "converted", "skipped", or "failed"
    """
    # Ensure shapefile_path has .shp extension
    if shapefile_path.suffix.lower() != ".shp":
        shapefile_path = shapefile_path.with_suffix(".shp")
    
    # Check if shapefile already exists
    if shapefile_path.exists() and not overwrite:
        return (True, "skipped")  # Already converted
    
    try:
        # Read GeoJSON
        gdf = gpd.read_file(geojson_path, engine="pyogrio")
        
        if gdf.empty:
            logging.warning(f"GeoJSON file is empty, skipping: {geojson_path}")
            return (False, "failed")
        
        # Convert CRS to EPSG:4326 (WGS84) for ArcGIS compatibility
        # Most GeoJSON files use EPSG:3857, but ArcGIS prefers EPSG:4326
        if gdf.crs is None:
            logging.warning(f"No CRS defined in {geojson_path}, assuming EPSG:3857")
            gdf.set_crs("EPSG:3857", inplace=True)
        
        # Reproject to EPSG:4326 (WGS84) for ArcGIS
        if gdf.crs.to_string() != "EPSG:4326":
            gdf = gdf.to_crs("EPSG:4326")
        
        # Prepare GeoDataFrame for shapefile export (field names, dtypes)
        gdf_prep = prepare_gdf_for_shapefile(gdf)
        
        # Ensure output directory exists
        shapefile_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write shapefile with proper handling for large numeric values
        # Shapefiles have limitations: float fields default to width 13, precision 11
        # For very large numbers (>1e9), we need to ensure proper field width
        # Use pyogrio with warnings suppressed, as it handles field widths better than fiona
        import warnings
        
        # Suppress RuntimeWarnings about field width - we'll handle large values by ensuring float64
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=RuntimeWarning, module="pyogrio")
            
            # Ensure all large numeric fields are float64
            for col in gdf_prep.columns:
                if col == gdf_prep.geometry.name:
                    continue
                
                if gdf_prep[col].dtype in [np.int32, np.int64]:
                    max_val = gdf_prep[col].abs().max() if not gdf_prep[col].isna().all() else 0
                    if max_val > 1e9:
                        # Convert large integers to float64
                        gdf_prep[col] = gdf_prep[col].astype(np.float64)
            
            # Write using geopandas/pyogrio
            # Note: Shapefile float fields have a limitation (width 13), but pyogrio
            # will handle this as best as possible. Very large values may lose precision
            # but will still be written (the warnings are about precision, not failure)
            gdf_prep.to_file(shapefile_path, driver="ESRI Shapefile", engine="pyogrio")
        
        logging.info(f"Converted: {geojson_path.name} -> {shapefile_path.name}")
        return (True, "converted")
        
    except Exception as e:
        logging.error(f"Error converting {geojson_path} to {shapefile_path}: {e}")
        import traceback
        logging.error(traceback.format_exc())
        return (False, "failed")


def find_all_geojson_files(input_dir: Path) -> List[Path]:
    """
    Recursively find all GeoJSON files in the input directory.
    
    Args:
        input_dir: Base directory containing GeoJSON files
        
    Returns:
        List of paths to GeoJSON files
    """
    geojson_files = list(input_dir.rglob("*.geojson"))
    return sorted(geojson_files)


def measure_memory_per_worker(
    sample_files: List[Tuple[Path, Path, bool]], logger: logging.Logger
) -> float:
    """
    Measure actual memory usage per worker by doing a test conversion.
    
    Args:
        sample_files: List of (geojson_path, shapefile_path, overwrite) tuples to test
        logger: Logger instance
        
    Returns:
        Measured GB per worker (with safety margin)
    """
    if psutil is None:
        logger.warning("psutil not available, cannot measure memory. Using default 1.5 GB per worker.")
        return 1.5
    
    if not sample_files:
        logger.warning("No sample files provided for memory measurement. Using default 1.5 GB per worker.")
        return 1.5
    
    logger.info(f"Measuring memory usage with {len(sample_files)} sample file(s)...")
    
    # Get baseline memory
    process = psutil.Process()
    baseline_mem_mb = process.memory_info().rss / (1024 * 1024)
    
    peak_mem_mb = baseline_mem_mb
    
    # Do test conversions and track peak memory
    for geojson_path, shapefile_path, overwrite in sample_files:
        try:
            # Check memory before reading
            current_mem_mb = process.memory_info().rss / (1024 * 1024)
            peak_mem_mb = max(peak_mem_mb, current_mem_mb)
            
            # Read and convert one file
            gdf = gpd.read_file(geojson_path, engine="pyogrio")
            
            if gdf.empty:
                continue
            
            # Check memory after reading
            current_mem_mb = process.memory_info().rss / (1024 * 1024)
            peak_mem_mb = max(peak_mem_mb, current_mem_mb)
            
            # Convert CRS if needed
            if gdf.crs is None:
                gdf.set_crs("EPSG:3857", inplace=True)
            if gdf.crs.to_string() != "EPSG:4326":
                gdf = gdf.to_crs("EPSG:4326")
            
            # Check memory after CRS conversion
            current_mem_mb = process.memory_info().rss / (1024 * 1024)
            peak_mem_mb = max(peak_mem_mb, current_mem_mb)
            
            # Prepare for shapefile
            gdf_prep = prepare_gdf_for_shapefile(gdf)
            
            # Check memory after preparation
            current_mem_mb = process.memory_info().rss / (1024 * 1024)
            peak_mem_mb = max(peak_mem_mb, current_mem_mb)
            
            # Write to a temporary location to get accurate measurement
            # Use a temp directory to avoid conflicts
            import tempfile
            with tempfile.TemporaryDirectory() as tmp_dir:
                tmp_path = Path(tmp_dir) / "test_shapefile.shp"
                import warnings
                with warnings.catch_warnings():
                    warnings.filterwarnings("ignore", category=RuntimeWarning, module="pyogrio")
                    gdf_prep.to_file(tmp_path, driver="ESRI Shapefile", engine="pyogrio")
                
                # Check memory after writing
                current_mem_mb = process.memory_info().rss / (1024 * 1024)
                peak_mem_mb = max(peak_mem_mb, current_mem_mb)
            
            # Clean up
            del gdf, gdf_prep
            gc.collect()
            
            # Check memory after cleanup
            current_mem_mb = process.memory_info().rss / (1024 * 1024)
            peak_mem_mb = max(peak_mem_mb, current_mem_mb)
            
        except Exception as e:
            logger.warning(f"Error during memory measurement for {geojson_path.name}: {e}")
            continue
    
    # Calculate memory used per worker
    memory_used_mb = peak_mem_mb - baseline_mem_mb
    memory_used_gb = memory_used_mb / 1024
    
    # Add 30% safety margin to account for variations and overhead
    memory_per_worker_gb = memory_used_gb * 1.30
    
    # Ensure minimum of 0.5 GB per worker (very conservative lower bound)
    memory_per_worker_gb = max(memory_per_worker_gb, 0.5)
    
    logger.info(
        f"Memory measurement complete: baseline={baseline_mem_mb:.1f} MB, "
        f"peak={peak_mem_mb:.1f} MB, used={memory_used_mb:.1f} MB "
        f"({memory_used_gb:.2f} GB), with safety margin: {memory_per_worker_gb:.2f} GB per worker"
    )
    
    return memory_per_worker_gb


def compute_max_workers(memory_per_worker_gb: float, logger: logging.Logger) -> int:
    """
    Compute a safe max number of workers based on CPU and measured memory usage.
    
    Args:
        memory_per_worker_gb: Measured GB per worker (with safety margin)
        logger: Logger instance
        
    Returns:
        Optimal number of workers
    """
    cpu_count = os.cpu_count() or 1
    max_workers_by_cpu = cpu_count  # Allow more workers since each conversion is lighter
    
    if psutil is None:
        # Fallback: use CPU count but cap reasonably
        logger.warning("psutil not available, using CPU-based worker count (capped at 4)")
        return min(4, max_workers_by_cpu)
    
    mem = psutil.virtual_memory()
    
    # Use available memory (not total) for more accurate calculation
    available_mem_gb = mem.available / (1024**3)
    # Reserve 15% for system (slightly more conservative)
    available_mem_for_workers_gb = available_mem_gb * 0.85
    
    # Calculate max workers based on memory
    max_by_mem = max(int(available_mem_for_workers_gb / memory_per_worker_gb), 1)
    
    # Take the minimum of CPU-based and memory-based limits
    optimal_workers = max(1, min(max_workers_by_cpu, max_by_mem))
    
    logger.info(
        f"Worker calculation: CPU={cpu_count}, available_mem={available_mem_gb:.2f} GB, "
        f"mem_per_worker={memory_per_worker_gb:.2f} GB, "
        f"max_by_cpu={max_workers_by_cpu}, max_by_mem={max_by_mem}, "
        f"optimal_workers={optimal_workers}"
    )
    
    return optimal_workers


def convert_file_worker(args: tuple[Path, Path, bool]) -> tuple[Path, bool, str]:
    """
    Worker function for converting a single file.
    
    Args:
        args: Tuple of (geojson_path, shapefile_path, overwrite)
        
    Returns:
        Tuple of (geojson_path, success, status) where status is "converted", "skipped", or "failed"
    """
    geojson_path, shapefile_path, overwrite = args
    success, status = convert_geojson_to_shapefile(geojson_path, shapefile_path, overwrite)
    return (geojson_path, success, status)


def convert_geojsons_to_shapefiles(args: argparse.Namespace) -> None:
    """
    Main function to convert all GeoJSON files to shapefiles.
    """
    base_dir = Path(__file__).resolve().parent
    input_dir = base_dir / "outputs" / "create_final_geojson" / "geojson_by_scenario"
    output_dir = base_dir / "outputs" / "convert_to_shp" / "shapefiles_by_scenario"
    
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")
    
    setup_logging()
    logger = logging.getLogger()
    logger.info("--- GeoJSON to Shapefile Conversion ---")
    logger.info(f"Input directory: {input_dir}")
    logger.info(f"Output directory: {output_dir}")
    logger.info(f"Overwrite: {args.overwrite}")
    
    # Find all GeoJSON files
    logger.info("Scanning for GeoJSON files...")
    geojson_files = find_all_geojson_files(input_dir)
    
    if not geojson_files:
        logger.warning(f"No GeoJSON files found in: {input_dir}")
        return
    
    logger.info(f"Found {len(geojson_files)} GeoJSON file(s) to convert")
    
    # Measure actual memory usage per worker using a sample of files
    # Use up to 3 sample files, or all files if there are fewer than 3
    num_samples = min(3, len(geojson_files))
    sample_files = []
    for i in range(num_samples):
        geojson_path = geojson_files[i]
        relative_path = geojson_path.relative_to(input_dir)
        shapefile_name = relative_path.with_suffix(".shp")
        shapefile_path = output_dir / shapefile_name
        sample_files.append((geojson_path, shapefile_path, args.overwrite))
    
    # Measure memory usage
    memory_per_worker_gb = measure_memory_per_worker(sample_files, logger)
    
    # Compute optimal number of workers based on measured memory
    max_workers = compute_max_workers(memory_per_worker_gb, logger)
    
    # Log memory information
    if psutil is not None:
        mem = psutil.virtual_memory()
        available_mem_gb = mem.available / (1024**3)
        logger.info(
            "Available memory: %.2f GB, using up to %d parallel workers "
            "(measured %.2f GB per worker with safety margin).",
            available_mem_gb,
            max_workers,
            memory_per_worker_gb,
        )
    else:
        logger.info("Using up to %d parallel workers.", max_workers)
    
    # Prepare job arguments
    # Convert relative paths from input_dir to output_dir, maintaining structure
    job_args = []
    for geojson_path in geojson_files:
        # Get relative path from input_dir
        relative_path = geojson_path.relative_to(input_dir)
        # Change extension from .geojson to .shp
        shapefile_name = relative_path.with_suffix(".shp")
        # Build output path
        shapefile_path = output_dir / shapefile_name
        
        job_args.append((geojson_path, shapefile_path, args.overwrite))
    
    # Use multiprocessing.Pool with spawn context
    ctx = multiprocessing.get_context("spawn")
    
    start_time = time.time()
    with ctx.Pool(processes=max_workers) as pool:
        # Process files in parallel with progress tracking
        if tqdm is not None:
            results = list(
                tqdm(
                    pool.imap(convert_file_worker, job_args),
                    total=len(job_args),
                    desc="Converting GeoJSON to Shapefile",
                )
            )
        else:
            results = list(pool.imap(convert_file_worker, job_args))
    
    # Summarize results
    converted = sum(1 for _, _, status in results if status == "converted")
    skipped = sum(1 for _, _, status in results if status == "skipped")
    failed = sum(1 for _, _, status in results if status == "failed")
    
    elapsed_time = time.time() - start_time
    logger.info("=" * 60)
    logger.info(f"Conversion complete in {elapsed_time:.2f} seconds")
    logger.info(f"Total files: {len(results)}")
    logger.info(f"Converted: {converted}")
    logger.info(f"Skipped (already existed): {skipped}")
    logger.info(f"Failed: {failed}")
    logger.info("=" * 60)
    
    if failed > 0:
        failed_files = [path for path, _, status in results if status == "failed"]
        logger.warning("Failed files:")
        for path in failed_files:
            logger.warning(f"  - {path}")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    parser = argparse.ArgumentParser(
        description=(
            "Convert GeoJSON files from geojson_by_scenario to shapefile format, "
            "maintaining the same directory structure."
        )
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing shapefile files if they already exist.",
    )
    args = parser.parse_args()
    convert_geojsons_to_shapefiles(args)
