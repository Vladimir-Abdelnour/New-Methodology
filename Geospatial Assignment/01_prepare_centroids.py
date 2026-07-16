"""
===============================================================================
Script: EV Charging Profile Spatial Aggregation (State-by-State Processing)
Revised: Sequential state processing; fixes for numeric conversion and safe CSV reading.
Author: [Your Name]
Date: [Date]
Description:
    This script processes a large centroids.geojson (~5GB) file state-by-state.
    For each state:
      - Loads its own pre-split centroids file.
      - Checks if “Old Intersections” files (matching state abbreviation in the
        filename) exist. If so, uses them; otherwise, reads GeoJSON files (filtered
        by state abbreviation) to compute intersections.
      - Processes charging profiles stored in per-year / per-state folders.
      - Outputs aggregated charging CSV files under a per-year/per-state folder.
      - Creates combined GeoJSON outputs divided by year and service territory.
===============================================================================
"""

import os
import time
import re
import logging
import subprocess
import gzip
import zipfile
import gc  # garbage collector
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import pandas as pd
import numpy as np

# ---------------------------------------------------------------------------
# State mapping: name, two-digit FIPS, and abbreviation.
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
# Pre-process: Split the large centroids file into per-state GeoJSON files.
# Each state's file is stored in temp_centroids/<FIPS>.geojson.
# ---------------------------------------------------------------------------
def prepare_state_centroids_files(centroids_file, output_dir, states, test_mode=False):
    os.makedirs(output_dir, exist_ok=True)
    for state in states:
        state_fips = state["fips"]
        out_file = os.path.join(output_dir, f"{state_fips}.geojson")
        if os.path.exists(out_file):
            logging.info("Pre-split file for state %s already exists: %s", state_fips, out_file)
            continue
        query = f"STATE='{state_fips}'"
        cmd = ["ogr2ogr", "-f", "GeoJSON", out_file, centroids_file, "-where", query]
        logging.info("Running command: %s", " ".join(cmd))
        try:
            subprocess.run(cmd, check=True)
            logging.info("Created pre-split file for state %s: %s", state_fips, out_file)
        except subprocess.CalledProcessError as e:
            logging.error("ogr2ogr failed for state %s: %s", state_fips, e)

# ---------------------------------------------------------------------------
# Load centroids for a single state.
# ---------------------------------------------------------------------------
def load_state_centroids_for_state(temp_dir, state_fips, test_mode=False):
    file_path = os.path.join(temp_dir, f"{state_fips}.geojson")
    if not os.path.exists(file_path):
        logging.warning("Pre-split file for state %s does not exist: %s", state_fips, file_path)
        return None, 0
    gdf = gpd.read_file(file_path)
    if gdf.empty:
        logging.warning("Empty GeoDataFrame for state %s", state_fips)
        return None, 0
    if test_mode:
        gdf = gdf.head(10000)
    for field in ['STATE', 'COUNTY', 'TRACT']:
        if field not in gdf.columns:
            logging.error("Field %s missing in state %s centroids", field, state_fips)
            return None, 0
    gdf['STATE'] = gdf['STATE'].astype(str).str.zfill(2)
    gdf['COUNTY'] = gdf['COUNTY'].astype(str).str.zfill(3)
    gdf['TRACT'] = gdf['TRACT'].astype(str).str.zfill(6)
    gdf['TRACT_ID'] = gdf['STATE'] + gdf['COUNTY'] + gdf['TRACT']
    return gdf, len(gdf)

# ---------------------------------------------------------------------------
# Process a single Voronoi GeoJSON file.
# ---------------------------------------------------------------------------
def process_voronoi_file(voronoi_file, state_centroids, output_dir=None):
    try:
        logging.info("Processing Voronoi file: %s", voronoi_file)
        voronoi_gdf = gpd.read_file(voronoi_file)
        if voronoi_gdf.empty:
            logging.warning("Empty Voronoi file: %s", voronoi_file)
            return pd.DataFrame()
        base_name = os.path.basename(voronoi_file)
        match = re.match(r'([A-Z]{2})(\d+)_voronoi', base_name)
        if match:
            state_abbr = match.group(1)
            service_territory = match.group(2)
        else:
            logging.warning("Filename %s does not match expected pattern.", base_name)
            state_abbr, service_territory = "NA", "NA"
        voronoi_gdf['STATE'] = state_abbr
        voronoi_gdf['SERVICE'] = service_territory
        voronoi_gdf.sindex  # build spatial index

        joined = gpd.sjoin(state_centroids, voronoi_gdf[['Voronoi_ID', 'geometry']], how="inner", op="within")
        if joined.empty:
            logging.warning("No spatial join results for file: %s", voronoi_file)
            return pd.DataFrame()
        mapping_dict = joined.groupby('Voronoi_ID')['GEOID'].apply(list).to_dict()
        if mapping_dict:
            max_len = max(len(v) for v in mapping_dict.values())
            df_mapping = pd.DataFrame({k: v + [None]*(max_len - len(v)) for k, v in mapping_dict.items()})
        else:
            df_mapping = pd.DataFrame()
        if output_dir is not None:
            output_file = os.path.join(output_dir, f"Voronoi_Block_Intersection_{state_abbr}{service_territory}.csv")
            df_mapping.to_csv(output_file, index=False)
            logging.info("Saved Voronoi-Block Intersection CSV: %s", output_file)
        mapping_df = joined[['GEOID', 'Voronoi_ID']].copy()
        mapping_df['STATE'] = state_abbr
        mapping_df['SERVICE'] = service_territory
        del joined, voronoi_gdf
        gc.collect()
        return mapping_df
    except Exception as e:
        logging.error("Error processing Voronoi file %s: %s", voronoi_file, e)
        return pd.DataFrame()

# ---------------------------------------------------------------------------
# Create state Voronoi mapping.
# ---------------------------------------------------------------------------
def create_state_voronoi_mapping(state_centroids, geojson_folder, state_abbr, voronoi_output_folder):
    old_intersections_folder = "Old Intersections"
    if os.path.exists(old_intersections_folder):
        old_files = [f for f in os.listdir(old_intersections_folder)
                     if f.startswith(f"Voronoi_Block_Intersection_{state_abbr}") and f.endswith(".csv")]
        if old_files:
            mappings = []
            for file in old_files:
                file_path = os.path.join(old_intersections_folder, file)
                try:
                    df = pd.read_csv(file_path)
                    df_melted = df.melt(var_name="Voronoi_ID", value_name="GEOID")
                    df_melted = df_melted.dropna(subset=["GEOID"])
                    df_melted["GEOID"] = df_melted["GEOID"].astype(str).str.zfill(15)
                    df_melted["STATE"] = state_abbr
                    mappings.append(df_melted)
                except Exception as e:
                    logging.error("Error reading old intersection file %s: %s", file_path, e)
            if mappings:
                combined_old = pd.concat(mappings, ignore_index=True)
                logging.info("Loaded old intersections for state %s from %d CSVs (%d rows total).",
                             state_abbr, len(old_files), len(combined_old))
                return combined_old
            else:
                logging.warning("No valid data found in old intersection files for state %s", state_abbr)
    precomputed_folder = "Voronoi-Block Intersection"
    mappings = []
    if os.path.exists(precomputed_folder):
        for file in os.listdir(precomputed_folder):
            if file.endswith('.csv') and file.startswith(state_abbr):
                file_path = os.path.join(precomputed_folder, file)
                try:
                    mapping_df = pd.read_csv(file_path)
                    mappings.append(mapping_df)
                    logging.info("Loaded precomputed Voronoi mapping from %s", file_path)
                except Exception as e:
                    logging.error("Error reading precomputed Voronoi mapping %s: %s", file_path, e)
    for root, _, files in os.walk(geojson_folder):
        for file in files:
            if file.endswith('.geojson') and file.startswith(state_abbr):
                file_path = os.path.join(root, file)
                mapping_df = process_voronoi_file(file_path, state_centroids, voronoi_output_folder)
                if not mapping_df.empty:
                    mappings.append(mapping_df)
    if mappings:
        state_mapping = pd.concat(mappings, ignore_index=True)
        logging.info("State %s: Combined block-to-Voronoi mapping with %d entries", state_abbr, len(state_mapping))
        return state_mapping
    else:
        logging.warning("No Voronoi mappings found for state %s", state_abbr)
        return pd.DataFrame(columns=['GEOID', 'Voronoi_ID', 'STATE', 'SERVICE'])

# ---------------------------------------------------------------------------
# Process charging profiles for a state using chunking.
# Clean numeric values before converting to float32.
# ---------------------------------------------------------------------------
def process_state_charging_profile(charging_csv_path, state_fips, state_centroids, tract_to_blocks=None, chunksize=1000):
    block_load_dict = {}
    if tract_to_blocks is None:
        state_blocks = state_centroids[state_centroids['STATE'] == state_fips]
        tract_to_blocks = state_blocks.groupby('TRACT_ID')['GEOID'].apply(list).to_dict()
    chunk_iter = pd.read_csv(charging_csv_path, chunksize=chunksize)
    for chunk in chunk_iter:
        new_columns = {}
        for col in chunk.columns:
            if col.lower() == 'hour':
                new_columns[col] = col
            else:
                new_columns[col] = str(col).strip().zfill(11)
        chunk.rename(columns=new_columns, inplace=True)
        if 'hour' in chunk.columns:
            chunk.set_index('hour', inplace=True)
        # Clean: remove commas and extra spaces from all columns
        for col in chunk.columns:
            chunk[col] = chunk[col].astype(str).str.replace(',', '', regex=True).str.strip()
        try:
            chunk = chunk.astype(np.float32)
        except Exception as e:
            logging.error("Error converting chunk to float32: %s", e)
            continue
        for tract_id in chunk.columns:
            if tract_id in tract_to_blocks:
                blocks = tract_to_blocks[tract_id]
                count = len(blocks)
                series = chunk[tract_id] / count
                for block in blocks:
                    if block in block_load_dict:
                        block_load_dict[block] = pd.concat([block_load_dict[block], series])
                    else:
                        block_load_dict[block] = series
            else:
                logging.warning("Tract ID %s not found for state %s", tract_id, state_fips)
        del chunk
        gc.collect()
    for block in block_load_dict:
        block_load_dict[block] = block_load_dict[block].sort_index()
    state_block_load = pd.DataFrame(block_load_dict)
    return state_block_load

# ---------------------------------------------------------------------------
# Process charging profiles for a given state and year.
# ---------------------------------------------------------------------------
def process_state_year_charging_profiles(year_folder, state_fips, state_centroids, block_voronoi_df,
                                         output_charging_folder, tract_to_blocks, limited_mode=False):
    state_year_folder = os.path.join(year_folder, state_fips)
    if not os.path.isdir(state_year_folder):
        logging.warning("No charging profile folder for state %s in year %s", state_fips, os.path.basename(year_folder))
        return None
    charging_csv_unzipped = os.path.join(state_year_folder, "charging_profiles.csv")
    charging_csv_gz = os.path.join(state_year_folder, "charging_profiles.csv.gz")
    if os.path.exists(charging_csv_unzipped):
        charging_csv = charging_csv_unzipped
    elif os.path.exists(charging_csv_gz):
        logging.info("Decompressing %s", charging_csv_gz)
        try:
            with gzip.open(charging_csv_gz, 'rt') as f_in, open(charging_csv_unzipped, 'w') as f_out:
                f_out.write(f_in.read())
        except Exception as e:
            logging.error("Error decompressing %s: %s", charging_csv_gz, e)
            return None
        charging_csv = charging_csv_unzipped
    else:
        logging.warning("No charging profile file found for state %s in year %s", state_fips, os.path.basename(year_folder))
        return None

    state_block_load = process_state_charging_profile(charging_csv, state_fips, state_centroids, tract_to_blocks)
    if state_block_load.empty:
        logging.warning("No block-level loads generated for state %s in year %s", state_fips, os.path.basename(year_folder))
        return None

    if limited_mode:
        aggregated_rows = []
        unique_voronoi = block_voronoi_df['Voronoi_ID'].unique()
        for voronoi_id in unique_voronoi:
            relevant_blocks = block_voronoi_df[block_voronoi_df['Voronoi_ID'] == voronoi_id]['GEOID'].tolist()
            blocks_in_data = [b for b in relevant_blocks if b in state_block_load.columns]
            if not blocks_in_data:
                continue
            utility_load = state_block_load[blocks_in_data].sum(axis=1)
            max_load = utility_load.max()
            row = {'Voronoi_ID': voronoi_id, 'max_load': max_load}
            row.update(utility_load.to_dict())
            aggregated_rows.append(row)
        voronoi_grouped = pd.DataFrame(aggregated_rows) if aggregated_rows else pd.DataFrame()
    else:
        block_load_by_block = state_block_load.T
        hour_columns = block_load_by_block.columns
        block_load_by_block['max_load'] = block_load_by_block[hour_columns].max(axis=1)
        block_load_by_block = block_load_by_block.reset_index().rename(columns={'index': 'GEOID'})
        merged = pd.merge(block_load_by_block, block_voronoi_df, on='GEOID', how='inner')
        agg_dict = {col: 'sum' for col in hour_columns}
        voronoi_grouped = merged.groupby('Voronoi_ID').agg(agg_dict).reset_index()
        voronoi_grouped['max_load'] = voronoi_grouped[hour_columns].max(axis=1)
        del block_load_by_block, merged
        gc.collect()

    year_str = os.path.basename(year_folder)
    state_output_folder = os.path.join(output_charging_folder, year_str, state_fips)
    os.makedirs(state_output_folder, exist_ok=True)
    output_file = os.path.join(state_output_folder, f"Voronoi_Charging_{state_fips}_{year_str}.csv")
    voronoi_grouped.to_csv(output_file, index=False)
    logging.info("Saved Voronoi Charging CSV for state %s, year %s: %s", state_fips, year_str, output_file)
    del state_block_load, voronoi_grouped
    gc.collect()
    return None

# ---------------------------------------------------------------------------
# Helper for parallel reading of GeoJSON files.
# ---------------------------------------------------------------------------
def read_geojson_file(file_path):
    try:
        gdf = gpd.read_file(file_path)
        if 'Voronoi_ID' not in gdf.columns:
            logging.warning("Voronoi_ID missing in file %s", file_path)
            return None
        return gdf
    except Exception as e:
        logging.error("Error reading file %s: %s", file_path, e)
        return None

# ---------------------------------------------------------------------------
# Combine Voronoi GeoJSON files for a given year.
# ---------------------------------------------------------------------------
def create_year_geojson_output(year_str, aggregated_year_voronoi_df, geojson_folder, output_geojson_folder, state_abbr):
    state_geojson_files = []
    for root, _, files in os.walk(geojson_folder):
        for file in files:
            if file.endswith('.geojson') and file.startswith(state_abbr):
                state_geojson_files.append(os.path.join(root, file))
    if not state_geojson_files:
        logging.warning("No Voronoi GeoJSON files found for state %s.", state_abbr)
        return

    with ThreadPoolExecutor(max_workers=4) as executor:
        geojson_results = list(executor.map(read_geojson_file, state_geojson_files))
    voronoi_gdfs = [gdf for gdf in geojson_results if gdf is not None]
    if not voronoi_gdfs:
        logging.warning("No valid Voronoi GeoJSON files found for state %s.", state_abbr)
        return

    combined_voronoi_gdf = gpd.GeoDataFrame(pd.concat(voronoi_gdfs, ignore_index=True),
                                            crs=voronoi_gdfs[0].crs)
    merged_gdf = combined_voronoi_gdf.merge(aggregated_year_voronoi_df[['Voronoi_ID', 'max_load']],
                                            on='Voronoi_ID', how='left')
    year_output_folder = os.path.join(output_geojson_folder, year_str)
    os.makedirs(year_output_folder, exist_ok=True)
    for service, group in merged_gdf.groupby("SERVICE"):
        output_file = os.path.join(year_output_folder, f"EV_load_per_voronoi_{state_abbr}_{year_str}_{service}.geojson")
        group.to_file(output_file, driver='GeoJSON')
        logging.info("Saved combined GeoJSON output for state %s, year %s, service %s: %s",
                     state_abbr, year_str, service, output_file)
    del voronoi_gdfs, combined_voronoi_gdf, merged_gdf
    gc.collect()

# ---------------------------------------------------------------------------
# Process a single state sequentially.
# ---------------------------------------------------------------------------
def process_state_wrapper(state, temp_centroids_dir, geojson_folder, charging_profiles_folder,
                          voronoi_output_folder, charging_output_folder, geojson_output_folder,
                          year_folders, test_mode=False, limited_mode=False):
    state_fips = state["fips"]
    state_abbr = state["abbr"]
    state_name = state["name"]

    state_centroids, num_points = load_state_centroids_for_state(temp_centroids_dir, state_fips, test_mode)
    if state_centroids is None or state_centroids.empty:
        logging.warning("Skipping state %s as no centroids were loaded.", state_fips)
        return {"state_name": state_name, "state_fips": state_fips, "state_abbr": state_abbr,
                "num_points": 0, "time": 0, "aggregated_data": {}}
    tract_to_blocks = state_centroids.groupby('TRACT_ID')['GEOID'].apply(list).to_dict()

    state_voronoi_mapping = create_state_voronoi_mapping(state_centroids, geojson_folder, state_abbr, voronoi_output_folder)
    if state_voronoi_mapping.empty:
        logging.warning("Skipping state %s due to missing Voronoi mapping.", state_fips)
        return {"state_name": state_name, "state_fips": state_fips, "state_abbr": state_abbr,
                "num_points": num_points, "time": 0, "aggregated_data": {}}

    state_start = time.time()
    for year_folder in year_folders:
        year_str = os.path.basename(year_folder)
        logging.info("Processing charging profiles for state %s (%s), year %s", state_fips, state_abbr, year_str)
        process_state_year_charging_profiles(year_folder, state_fips, state_centroids,
                                             state_voronoi_mapping, charging_output_folder,
                                             tract_to_blocks, limited_mode)
        # Safely read the aggregated CSV and create GeoJSON outputs.
        agg_csv = os.path.join(charging_output_folder, year_str, state_fips, f"Voronoi_Charging_{state_fips}_{year_str}.csv")
        if os.path.exists(agg_csv) and os.path.getsize(agg_csv) > 0:
            try:
                aggregated_df = pd.read_csv(agg_csv)
                if not aggregated_df.empty:
                    create_year_geojson_output(year_str, aggregated_df, geojson_folder, geojson_output_folder, state_abbr)
                else:
                    logging.warning("Aggregated CSV is empty for state %s, year %s", state_abbr, year_str)
            except pd.errors.EmptyDataError:
                logging.warning("Aggregated CSV has no data for state %s, year %s", state_abbr, year_str)
    state_elapsed = time.time() - state_start
    return {"state_name": state_name, "state_fips": state_fips, "state_abbr": state_abbr,
            "num_points": num_points, "time": state_elapsed, "aggregated_data": {}}

# ---------------------------------------------------------------------------
# Main function.
# ---------------------------------------------------------------------------
def main(test_mode=False, limited_mode=False):
    overall_start = time.time()
    setup_logging()
    logging.info("EV_Charging_Aggregation (State-by-State) - Script started. Test mode: %s, Limited mode: %s",
                 test_mode, limited_mode)

    # Input paths (respect 12 GB RAM ceiling; keep disk I/O sequential)
    centroids_path = os.path.join("inputs", "centroids.geojson")
    charging_profiles_folder = os.path.join("charging profiles per tract (Full Year)")
    geojson_folder = os.path.join("outputs", "GeoJSON")

    outputs_folder = "outputs"
    if not os.path.exists("Old Intersections"):
        voronoi_output_folder = os.path.join(outputs_folder, "Voronoi-Block Intersection")
        os.makedirs(voronoi_output_folder, exist_ok=True)
    else:
        voronoi_output_folder = None
    charging_output_folder = os.path.join(outputs_folder, "Voronoi Charging")
    geojson_output_folder = os.path.join(outputs_folder, "GeoJSON")
    os.makedirs(charging_output_folder, exist_ok=True)
    os.makedirs(geojson_output_folder, exist_ok=True)

    year_items = os.listdir(charging_profiles_folder)
    year_folders = []
    for item in year_items:
        item_path = os.path.join(charging_profiles_folder, item)
        if item.endswith('.zip'):
            folder_name = item[:-4]
            folder_path = os.path.join(charging_profiles_folder, folder_name)
            if not os.path.isdir(folder_path):
                logging.info("Unzipping %s", item_path)
                with zipfile.ZipFile(item_path, 'r') as zip_ref:
                    zip_ref.extractall(folder_path)
            year_folders.append(folder_path)
        elif os.path.isdir(item_path):
            year_folders.append(item_path)

    if limited_mode:
        important_years = {'2025', '2030', '2035', '2040'}
        year_folders = [yf for yf in year_folders if os.path.basename(yf) in important_years]

    temp_centroids_dir = os.path.join(outputs_folder, "temp_centroids")
    temp_complete = os.path.isdir(temp_centroids_dir) and all(
        os.path.exists(os.path.join(temp_centroids_dir, f"{state['fips']}.geojson")) for state in STATES
    )
    if not temp_complete:
        prepare_state_centroids_files(centroids_path, temp_centroids_dir, STATES, test_mode=test_mode)
    else:
        logging.info("temp_centroids already processed; skipping re-processing.")

    state_results = []
    for state in STATES:
        result = process_state_wrapper(state, temp_centroids_dir, geojson_folder, charging_profiles_folder,
                                       voronoi_output_folder, charging_output_folder, geojson_output_folder,
                                       year_folders, test_mode=test_mode, limited_mode=limited_mode)
        if result is not None:
            state_results.append(result)

    overall_elapsed = time.time() - overall_start
    logging.info("EV_Charging_Aggregation (State-by-State) - Script completed in %.2f seconds", overall_elapsed)

    summary_lines = []
    header = f"{'State Name':<20} {'FIPS':<6} {'Abbr':<6} {'Data Points':<12} {'Time (s)':<10}"
    summary_lines.append(header)
    summary_lines.append("-" * len(header))
    for res in sorted(state_results, key=lambda x: x["state_fips"]):
        line = f"{res['state_name']:<20} {res['state_fips']:<6} {res['state_abbr']:<6} {res['num_points']:<12} {res['time']:<10.2f}"
        summary_lines.append(line)
    summary_text = "\n".join(summary_lines)
    summary_file = os.path.join(outputs_folder, "state_summary.txt")
    with open(summary_file, "w") as f:
        f.write(summary_text)
    logging.info("State summary written to %s", summary_file)
    print(summary_text)

if __name__ == "__main__":
    main(test_mode=False, limited_mode=True)
