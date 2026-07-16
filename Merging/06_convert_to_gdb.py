"""
06_convert_to_gdb.py

GeoJSON to Geodatabase Conversion
----------------------------------
This script converts GeoJSON files from:
  `outputs/create_final_geojson/geojson_by_scenario/`

to file geodatabase format (.gdb) in:
  `outputs/convert_to_gdb/geodatabases_by_scenario/`

Organizes feature classes by scenario:
  S{scenario}/S{scenario}.gdb with feature classes:
    core_impact_{scenario}_{charging_profile}_{year}

Features:
- Converts CRS to EPSG:4326 (WGS84) for ArcGIS compatibility
- Preserves full field names (geodatabases support up to 64 characters)
- Handles large numeric values without precision loss
- Uses arcpy for conversion (requires ArcGIS/ArcPy)
- Skips feature classes that have already been converted

Note: File geodatabases support longer field names (64 chars) and better
numeric precision than shapefiles, so no field name truncation is needed.
"""

from __future__ import annotations

import argparse
import logging
import os
import time
from pathlib import Path
from typing import List

try:
    import arcpy
except ImportError:
    raise ImportError(
        "arcpy is required for this script. "
        "Please use ArcGIS Pro Python environment or ensure arcpy is available."
    )

try:
    from tqdm import tqdm
except Exception:  # pragma: no cover
    tqdm = None  # type: ignore

try:
    import psutil  # type: ignore
except Exception:  # pragma: no cover
    psutil = None  # type: ignore


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # Suppress arcpy messages
    arcpy.SetLogHistory(False)


def convert_geojson_to_geodatabase(
    geojson_path: Path, 
    gdb_path: Path, 
    feature_class_name: str,
    overwrite: bool = False
) -> tuple[bool, str]:
    """
    Convert a single GeoJSON file to a feature class in a file geodatabase using arcpy.
    
    Args:
        geojson_path: Path to input GeoJSON file
        gdb_path: Path to output file geodatabase (.gdb directory)
        feature_class_name: Name for the feature class within the geodatabase
        overwrite: If True, overwrite existing feature class
        
    Returns:
        Tuple of (success: bool, status: str) where status is "converted", "skipped", or "failed"
    """
    # Ensure gdb_path ends with .gdb
    if not gdb_path.name.endswith(".gdb"):
        gdb_path = gdb_path.parent / f"{gdb_path.name}.gdb"
    
    # Ensure output directory exists
    gdb_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Convert Path objects to strings for arcpy
    geojson_str = str(geojson_path)
    gdb_str = str(gdb_path)
    feature_class_path = f"{gdb_str}\\{feature_class_name}"
    
    # Check if feature class already exists
    if arcpy.Exists(feature_class_path) and not overwrite:
        return (True, "skipped")
    
    temp_feature_class = None
    try:
        # Create geodatabase if it doesn't exist
        if not arcpy.Exists(gdb_str):
            gdb_dir = os.path.dirname(gdb_str)
            gdb_name = os.path.basename(gdb_str)
            arcpy.management.CreateFileGDB(gdb_dir, gdb_name)
            logging.info(f"Created geodatabase: {gdb_name}")
        
        # Convert GeoJSON to feature class in the geodatabase
        # First convert to a temporary feature class, then project if needed
        temp_feature_class = f"{gdb_str}\\{feature_class_name}_temp"
        
        # Check if GeoJSON is empty (arcpy.JSONToFeatures will fail on empty files)
        import json
        with open(geojson_str, 'r') as f:
            geojson_data = json.load(f)
            if 'features' not in geojson_data or len(geojson_data['features']) == 0:
                logging.warning(f"GeoJSON file is empty, skipping: {geojson_path}")
                return (False, "failed")
        
        # Delete existing feature class if overwrite is enabled
        if overwrite and arcpy.Exists(feature_class_path):
            arcpy.management.Delete(feature_class_path)
        
        # Convert GeoJSON to feature class
        arcpy.conversion.JSONToFeatures(geojson_str, temp_feature_class)
        
        # Get spatial reference of input
        desc = arcpy.Describe(temp_feature_class)
        input_sr = desc.spatialReference
        
        # Define output spatial reference (WGS84 - EPSG:4326)
        output_sr = arcpy.SpatialReference(4326)  # WGS84
        
        # Project to WGS84 if needed
        if input_sr.factoryCode != 4326:
            arcpy.management.Project(temp_feature_class, feature_class_path, output_sr)
            # Delete temporary feature class
            arcpy.management.Delete(temp_feature_class)
        else:
            # No projection needed, copy to final location
            arcpy.management.CopyFeatures(temp_feature_class, feature_class_path)
            # Delete temporary feature class
            arcpy.management.Delete(temp_feature_class)
        
        logging.info(f"Converted: {geojson_path.name} -> {gdb_path.name}/{feature_class_name}")
        return (True, "converted")
        
    except Exception as e:
        logging.error(f"Error converting {geojson_path} to {gdb_path}/{feature_class_name}: {e}")
        import traceback
        logging.error(traceback.format_exc())
        # Clean up temporary feature class if it exists
        if temp_feature_class:
            try:
                if arcpy.Exists(temp_feature_class):
                    arcpy.management.Delete(temp_feature_class)
            except Exception:
                pass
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


def convert_geojsons_to_geodatabases(args: argparse.Namespace) -> None:
    """
    Main function to convert all GeoJSON files to file geodatabases using arcpy.
    Organizes feature classes by scenario (one geodatabase per scenario).
    Note: arcpy doesn't support multiprocessing well, so processing is sequential.
    """
    base_dir = Path(__file__).resolve().parent
    input_dir = base_dir / "outputs" / "create_final_geojson" / "geojson_by_scenario"
    output_dir = base_dir / "outputs" / "convert_to_gdb" / "geodatabases_by_scenario"
    
    if not input_dir.exists():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")
    
    setup_logging()
    logger = logging.getLogger()
    logger.info("--- GeoJSON to File Geodatabase Conversion (using arcpy) ---")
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
    
    # Prepare conversion tasks
    # Organize by scenario: one geodatabase per scenario
    # Feature class name: core_impact_{scenario}_{charging_profile}_{year}
    conversion_tasks = []
    for geojson_path in geojson_files:
        # Get relative path from input_dir
        relative_path = geojson_path.relative_to(input_dir)
        
        # Parse path structure: S{scenario}/{charging_profile}/core_impact_{scenario}_{charging_profile}_{year}.geojson
        parts = relative_path.parts
        if len(parts) < 3:
            logger.warning(f"Unexpected path structure, skipping: {geojson_path}")
            continue
        
        scenario_dir = parts[0]  # e.g., "S60"
        charging_profile_dir = parts[1]  # e.g., "regular"
        filename = parts[-1]  # e.g., "core_impact_S60_regular_2030.geojson"
        
        # Extract feature class name (remove .geojson extension)
        feature_class_name = Path(filename).stem  # e.g., "core_impact_S60_regular_2030"
        
        # Build geodatabase path: outputs/.../S{scenario}/S{scenario}.gdb
        gdb_path = output_dir / scenario_dir / f"{scenario_dir}.gdb"
        
        conversion_tasks.append((geojson_path, gdb_path, feature_class_name, args.overwrite))
    
    # Process files sequentially (arcpy doesn't work well with multiprocessing)
    start_time = time.time()
    results = []
    
    if tqdm is not None:
        task_iter = tqdm(conversion_tasks, desc="Converting GeoJSON to Geodatabase")
    else:
        task_iter = conversion_tasks
    
    for geojson_path, gdb_path, feature_class_name, overwrite in task_iter:
        success, status = convert_geojson_to_geodatabase(
            geojson_path, gdb_path, feature_class_name, overwrite
        )
        results.append((geojson_path, success, status))
    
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
    parser = argparse.ArgumentParser(
        description=(
            "Convert GeoJSON files from geojson_by_scenario to file geodatabase format using arcpy, "
            "organizing feature classes by scenario (one geodatabase per scenario)."
        )
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing feature classes in geodatabases if they already exist.",
    )
    args = parser.parse_args()
    convert_geojsons_to_geodatabases(args)
