# 03_generate_intersections.py
"""
===============================================================================
Script 3 of 4: Intersection Generation
Description:
    This script is dedicated to the core geospatial task: determining which
    census block falls within which Voronoi polygon.

    For each state:
    1. Loads the pre-split state centroids file from 'temp_centroids/'.
    2. Finds all Voronoi GeoJSON files for that state in the 'voronoi_polygons/' folder.
    3. Performs a spatial join ('sjoin') to map each block's GEOID to a
       Voronoi_ID. Uses 'right' join to include ALL Voronoi polygons, even
       those with no centroids (GEOID will be NaN for polygons without centroids).
    4. Saves the resulting mapping as a lightweight CSV file in the
       'outputs/mappings/' directory.

    This isolates the memory-intensive geospatial work from the numerical
    aggregation steps that follow.
===============================================================================
"""

import os
import time
import re
import logging
import gc
import argparse

import geopandas as gpd
import pandas as pd

# Try to use Fiona for fast bbox reads without loading geometries
try:  # pragma: no cover
    import fiona  # type: ignore[import-not-found]
except Exception:  # pragma: no cover
    fiona = None

# ---------------------------------------------------------------------------
# State mapping: name, two-digit FIPS, and abbreviation.
# This is identical to the list in the original script.
# ---------------------------------------------------------------------------
STATES = [
    {"name": "Alabama",     "fips": "01", "abbr": "AL"},
    {"name": "Alaska",      "fips": "02", "abbr": "AK"},
    {"name": "Arizona",     "fips": "04", "abbr": "AZ"},
    {"name": "Arkansas",    "fips": "05", "abbr": "AR"},
    {"name": "California",  "fips": "06", "abbr": "CA"},
    {"name": "Colorado",    "fips": "08", "abbr": "CO"},
    {"name": "Connecticut", "fips": "09", "abbr": "CT"},
    {"name": "Delaware",    "fips": "10", "abbr": "DE"},
    {"name": "District of Columbia", "fips": "11", "abbr": "DC"},
    {"name": "Florida",     "fips": "12", "abbr": "FL"},
    {"name": "Georgia",     "fips": "13", "abbr": "GA"},
    {"name": "Hawaii",      "fips": "15", "abbr": "HI"},
    {"name": "Idaho",       "fips": "16", "abbr": "ID"},
    {"name": "Illinois",    "fips": "17", "abbr": "IL"},
    {"name": "Indiana",     "fips": "18", "abbr": "IN"},
    {"name": "Iowa",        "fips": "19", "abbr": "IA"},
    {"name": "Kansas",      "fips": "20", "abbr": "KS"},
    {"name": "Kentucky",    "fips": "21", "abbr": "KY"},
    {"name": "Louisiana",   "fips": "22", "abbr": "LA"},
    {"name": "Maine",       "fips": "23", "abbr": "ME"},
    {"name": "Maryland",    "fips": "24", "abbr": "MD"},
    {"name": "Massachusetts","fips": "25", "abbr": "MA"},
    {"name": "Michigan",    "fips": "26", "abbr": "MI"},
    {"name": "Minnesota",   "fips": "27", "abbr": "MN"},
    {"name": "Mississippi", "fips": "28", "abbr": "MS"},
    {"name": "Missouri",    "fips": "29", "abbr": "MO"},
    {"name": "Montana",     "fips": "30", "abbr": "MT"},
    {"name": "Nebraska",    "fips": "31", "abbr": "NE"},
    {"name": "Nevada",      "fips": "32", "abbr": "NV"},
    {"name": "New Hampshire","fips": "33", "abbr": "NH"},
    {"name": "New Jersey",  "fips": "34", "abbr": "NJ"},
    {"name": "New Mexico",  "fips": "35", "abbr": "NM"},
    {"name": "New York",    "fips": "36", "abbr": "NY"},
    {"name": "North Carolina","fips": "37", "abbr": "NC"},
    {"name": "North Dakota","fips": "38", "abbr": "ND"},
    {"name": "Ohio",        "fips": "39", "abbr": "OH"},
    {"name": "Oklahoma",    "fips": "40", "abbr": "OK"},
    {"name": "Oregon",      "fips": "41", "abbr": "OR"},
    {"name": "Pennsylvania","fips": "42", "abbr": "PA"},
    {"name": "Rhode Island","fips": "44", "abbr": "RI"},
    {"name": "South Carolina","fips": "45", "abbr": "SC"},
    {"name": "South Dakota","fips": "46", "abbr": "SD"},
    {"name": "Tennessee",   "fips": "47", "abbr": "TN"},
    {"name": "Texas",       "fips": "48", "abbr": "TX"},
    {"name": "Utah",        "fips": "49", "abbr": "UT"},
    {"name": "Vermont",     "fips": "50", "abbr": "VT"},
    {"name": "Virginia",    "fips": "51", "abbr": "VA"},
    {"name": "Washington",  "fips": "53", "abbr": "WA"},
    {"name": "West Virginia","fips": "54", "abbr": "WV"},
    {"name": "Wisconsin",   "fips": "55", "abbr": "WI"},
    {"name": "Wyoming",     "fips": "56", "abbr": "WY"}
]

# ---------------------------------------------------------------------------
# Setup logging.
# ---------------------------------------------------------------------------
def setup_logging():
    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s [%(levelname)s] %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S')

# ---------------------------------------------------------------------------
# Load and prepare centroids for a single state.
# ---------------------------------------------------------------------------
def load_state_centroids(temp_dir, state_fips):
    file_path = os.path.join(temp_dir, f"{state_fips}.geojson")
    if not os.path.exists(file_path):
        logging.warning(f"Centroid file for state {state_fips} does not exist: {file_path}")
        return None

    logging.info(f"Loading centroids for state {state_fips} from {file_path}")
    gdf = gpd.read_file(file_path)

    if gdf.empty:
        logging.warning(f"Empty GeoDataFrame for state {state_fips}")
        return None

    # Ensure required fields exist, matching original script
    for field in ['STATE', 'COUNTY', 'TRACT', 'GEOID']:
        if field not in gdf.columns:
            logging.error(f"Field '{field}' missing in state {state_fips} centroids. Cannot proceed.")
            return None
            
    # Data cleaning and ID creation from original script
    gdf['STATE'] = gdf['STATE'].astype(str).str.zfill(2)
    gdf['COUNTY'] = gdf['COUNTY'].astype(str).str.zfill(3)
    gdf['TRACT'] = gdf['TRACT'].astype(str).str.zfill(6)
    
    # Selecting only necessary columns to reduce memory footprint
    return gdf[['GEOID', 'STATE', 'COUNTY', 'TRACT', 'geometry']].copy()

# ---------------------------------------------------------------------------
# Create state Voronoi mapping by joining centroids with Voronoi polygons.
# ---------------------------------------------------------------------------
def safe_sjoin(left, right, how, predicate):
    """
    GeoPandas API compatibility: predicate= (new) vs op= (old).
    """
    try:
        return gpd.sjoin(left, right, how=how, predicate=predicate)
    except TypeError:
        return gpd.sjoin(left, right, how=how, op=predicate)


def bboxes_intersect(a, b) -> bool:
    """
    a, b are (minx, miny, maxx, maxy)
    """
    return not (a[2] < b[0] or a[0] > b[2] or a[3] < b[1] or a[1] > b[3])


def build_voronoi_file_index(voronoi_folder):
    """
    Build a list of Voronoi files with their bounds and parsed service ID.

    IMPORTANT: We do NOT rely on the state prefix in the filename for routing.
    Instead, we use bounding box overlap against each state's centroid bbox.
    """
    index = []
    for root, _, files in os.walk(voronoi_folder):
        for file in files:
            if not file.endswith("_voronoi.geojson"):
                continue

            file_path = os.path.join(root, file)
            base_name = os.path.basename(file)
            match = re.match(r"([A-Z]{2})(\d+)_voronoi", base_name)
            service_territory = match.group(2) if match else "NA"

            bounds = None
            if fiona is not None:
                try:
                    with fiona.open(file_path) as src:
                        bounds = src.bounds  # (minx, miny, maxx, maxy)
                except Exception as e:
                    logging.warning(f"Could not read bounds via fiona for {file_path}: {e}")

            # Fallback: read with GeoPandas (slower)
            if bounds is None:
                try:
                    tmp = gpd.read_file(file_path)
                    if not tmp.empty:
                        bounds = tuple(tmp.total_bounds)
                    del tmp
                except Exception as e:
                    logging.warning(f"Could not read bounds via geopandas for {file_path}: {e}")
                    bounds = None

            index.append({
                "file": file,
                "path": file_path,
                "service": service_territory,
                "bounds": bounds,
            })
    return index


def create_state_mapping(state_centroids, voronoi_index, state_abbr, state_bounds):
    mappings = []
    
    voronoi_files_found = 0

    # Iterate over ALL Voronoi files, but only process those whose bbox overlaps
    # this state's centroid bbox. This fixes the “wrong state label in filename” issue.
    for item in voronoi_index:
        file_path = item["path"]
        file = item["file"]
        service_territory = item["service"]
        bounds = item["bounds"]

        if bounds is not None and state_bounds is not None:
            if not bboxes_intersect(state_bounds, bounds):
                continue

        voronoi_files_found += 1
        logging.info(f"Processing Voronoi file (bbox overlap): {file_path}")

        try:
            voronoi_gdf = gpd.read_file(file_path)
            if voronoi_gdf.empty:
                logging.warning(f"Skipping empty Voronoi file: {file}")
                continue

            # Verify Voronoi_ID column exists
            if 'Voronoi_ID' not in voronoi_gdf.columns:
                logging.error(f"Voronoi file {file} missing required 'Voronoi_ID' column. Skipping.")
                continue

            joined = safe_sjoin(
                state_centroids,
                voronoi_gdf[['Voronoi_ID', 'geometry']],
                how="right",  # Keep all Voronoi polygons, even if they have no centroids
                predicate="within"
            )

            # Create mapping dataframe with all Voronoi polygons
            # For polygons with no centroids, GEOID will be NaN
            mapping_df = joined[['GEOID', 'Voronoi_ID']].copy()
            mapping_df['STATE'] = state_abbr
            mapping_df['SERVICE'] = service_territory
            
            # Count polygons with and without centroids
            polygons_with_centroids = mapping_df['GEOID'].notna().sum()
            polygons_without_centroids = mapping_df['GEOID'].isna().sum()
            
            # For polygons without centroids, we can optionally fill GEOID with a placeholder
            # or leave it as NaN. Leaving as NaN allows downstream code to filter if needed.
            # If you want a placeholder instead, uncomment the next line:
            # mapping_df.loc[mapping_df['GEOID'].isna(), 'GEOID'] = 'NO_CENTROID'
            
            mappings.append(mapping_df)
            logging.info(f"Found {polygons_with_centroids} intersections (polygons with centroids) and {polygons_without_centroids} polygons without centroids in {file} -> {state_abbr}")

            del joined, voronoi_gdf
            gc.collect()

        except Exception as e:
            logging.error(f"Error processing Voronoi file {file_path}: {e}")

    if not voronoi_files_found:
        logging.warning(f"No Voronoi GeoJSON files matched bbox overlap for state {state_abbr}.")
        return pd.DataFrame()

    if not mappings:
        logging.warning(f"No intersections found for state {state_abbr} after processing all files.")
        return pd.DataFrame()

    # Concatenate all mappings from different files into one DataFrame
    full_state_mapping = pd.concat(mappings, ignore_index=True)
    logging.info(f"State {state_abbr}: Combined mapping created with {len(full_state_mapping)} entries.")
    return full_state_mapping

# ---------------------------------------------------------------------------
# Main function.
# ---------------------------------------------------------------------------
def main(args):
    setup_logging()
    overall_start = time.time()
    logging.info("--- Script 3: Intersection Generation ---")

    # Define paths consistent with updated script 02
    # Input/output paths (tuned for ≤12 GB RAM environment)
    temp_centroids_dir = os.path.join("outputs", "temp_centroids")
    voronoi_folder = os.path.join("outputs", "voronoi_polygons")
    mappings_output_dir = os.path.join("outputs", "mappings")
    summary_file = os.path.join("outputs", "intersection_generation_summary.txt")
    
    os.makedirs(mappings_output_dir, exist_ok=True)
    
    # Clear previous summary file
    if os.path.exists(summary_file):
        os.remove(summary_file)
    
    if not os.path.isdir(voronoi_folder):
        logging.error(f"Voronoi polygons folder not found: {voronoi_folder}")
        logging.error("Please run script 02_generate_voronoi.py first to create Voronoi polygons.")
        return

    logging.info("Building Voronoi file index (for bbox-based routing)...")
    voronoi_index = build_voronoi_file_index(voronoi_folder)
    logging.info("Indexed %d Voronoi file(s).", len(voronoi_index))

    # Determine which states to process
    if args.state:
        states_to_run = [s for s in STATES if s['abbr'] == args.state.upper()]
        if not states_to_run:
            logging.error(f"State abbreviation '{args.state}' not found.")
            return
    else:
        states_to_run = STATES

    processed_states = 0
    skipped_states = 0
    failed_states = 0
    total_intersections = 0
    state_stats = []

    for state in states_to_run:
        state_fips = state["fips"]
        state_abbr = state["abbr"]
        
        start_time = time.time()
        logging.info(f"--- Starting processing for state: {state['name']} ({state_abbr}) ---")

        output_file = os.path.join(mappings_output_dir, f"{state_abbr}_mapping.csv")
        if not args.overwrite and os.path.exists(output_file):
            logging.info(f"Skipping state {state_abbr}: Mapping file already exists. Use --overwrite to re-run.")
            skipped_states += 1
            continue

        # 1. Load Centroids
        state_centroids_gdf = load_state_centroids(temp_centroids_dir, state_fips)
        if state_centroids_gdf is None:
            logging.warning(f"Skipping state {state_abbr} due to centroid loading issues.")
            failed_states += 1
            continue

        # State bbox for fast pre-filtering of Voronoi files
        state_bounds = tuple(state_centroids_gdf.total_bounds)
        
        # 2. Create Mapping
        try:
            mapping_df = create_state_mapping(state_centroids_gdf, voronoi_index, state_abbr, state_bounds)
        except Exception as e:
            logging.error(f"Error creating mapping for state {state_abbr}: {e}")
            failed_states += 1
            del state_centroids_gdf
            gc.collect()
            continue

        # 3. Save Mapping
        if not mapping_df.empty:
            try:
                mapping_df.to_csv(output_file, index=False)
                num_intersections = len(mapping_df)
                total_intersections += num_intersections
                elapsed = time.time() - start_time
                logging.info(f"Successfully saved mapping for {state_abbr} to {output_file}")
                logging.info(f"  Created {num_intersections:,} block-to-Voronoi mappings in {elapsed:.2f} seconds")
                processed_states += 1
                state_stats.append({
                    "state": state_abbr,
                    "state_name": state['name'],
                    "intersections": num_intersections,
                    "time": elapsed
                })
            except Exception as e:
                logging.error(f"Failed to save mapping for {state_abbr}: {e}")
                failed_states += 1
        else:
            logging.warning(f"No mapping data generated for {state_abbr}, so no file was saved.")
            failed_states += 1

        del state_centroids_gdf, mapping_df
        gc.collect()
        
        elapsed = time.time() - start_time
        logging.info(f"--- Finished processing for {state_abbr} in {elapsed:.2f} seconds ---")

    overall_elapsed = time.time() - overall_start
    logging.info("--- Intersection generation complete in %.2f seconds ---", overall_elapsed)
    logging.info("Summary: processed=%d skipped=%d failed=%d total_intersections=%d", 
                 processed_states, skipped_states, failed_states, total_intersections)

    # Write summary file
    with open(summary_file, "w") as f:
        f.write("Block-to-Voronoi Intersection Generation Summary\n")
        f.write("=" * 70 + "\n\n")
        f.write(f"Overall processing time: {overall_elapsed:.2f} seconds\n\n")
        f.write(f"States processed: {processed_states}\n")
        f.write(f"States skipped: {skipped_states}\n")
        f.write(f"States failed: {failed_states}\n")
        f.write(f"Total block-to-Voronoi intersections: {total_intersections:,}\n")
        f.write(f"Average intersections per state: {total_intersections / processed_states if processed_states > 0 else 0:.0f}\n\n")
        f.write(f"Input Voronoi folder: {voronoi_folder}\n")
        f.write(f"Output mappings folder: {mappings_output_dir}\n\n")
        f.write("State Details:\n")
        f.write("-" * 70 + "\n")
        f.write(f"{'State':<6} {'State Name':<20} {'Intersections':<15} {'Time (s)':<10}\n")
        f.write("-" * 70 + "\n")
        for stat in sorted(state_stats, key=lambda x: x["state"]):
            f.write(f"{stat['state']:<6} {stat['state_name']:<20} {stat['intersections']:<15,} {stat['time']:<10.2f}\n")

    logging.info("Summary written to: %s", summary_file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate Block-to-Voronoi mapping CSV files for each state.")
    parser.add_argument("--state", type=str, help="Run processing for a single state abbreviation (e.g., 'CA').")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing mapping files.")
    args = parser.parse_args()
    main(args)