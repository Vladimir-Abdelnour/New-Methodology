#!/usr/bin/env python3
"""
Thread: Input Explanation & Overview
---------------------------------------
Inputs:
    - File: 'inputs/cleaned_substations_parallel.geojson'
      • Expected Content: GeoJSON features representing substations.
      • Key Column: Geometry (required for spatial analysis).
      
    - File: 'inputs/retail_service_territories.geojson'
      • Expected Content: GeoJSON polygons representing service territories.
      • Key Columns: 
            "ID"    – Unique identifier for each service territory.
            "STATE" – State abbreviation associated with the territory.
            
Outputs:
    - Folder: 'outputs/GeoJSON'
      • Contains individual GeoJSON files (Voronoi/service-territory polygons for this stage),
        each named after the territory (or "Lonely" for no match).

    - File: 'outputs/substations_by_territory.gpkg'
      • A single GeoPackage file with each territory's substations as a separate layer
        (written alongside the GeoJSON deliverables).
      
    - File: 'outputs/spatial_analysis_report.txt'
      • Contains timing details for each section of the analysis.
      
Description:
    Performs spatial analysis by assigning substations to service territories.
    The script processes the inputs, standardizes them to a common CRS (EPSG:3857),
    performs a spatial join, assigns a territory name 
    (or labels it as "Lonely" when no territory is found), and exports each group as an 
    individual GeoJSON file and as layers in a single GeoPackage file. 
    Detailed logging at INFO, WARNING, and ERROR levels is used 
    for debugging and traceability.
"""

import os
import logging
import time
import pandas as pd
import geopandas as gpd

# Define a standard projected CRS for consistent spatial analysis
TARGET_CRS = "EPSG:3857"  # WGS 1984 Web Mercator (auxiliary sphere)

def log_section_timing(section_name, start_time, report_file):
    """
    Logs and writes to report the time taken for a given section.
    """
    duration = time.perf_counter() - start_time
    message = f"Section '{section_name}' completed in {duration:.2f} seconds."
    logging.info(message)
    with open(report_file, 'a') as f:
        f.write(message + "\n")

def load_data(substations_file, territories_file):
    """
    Loads the input GeoJSON files into GeoDataFrames.
    Raises errors if files are not found or other exceptions occur.
    """
    try:
        substations = gpd.read_file(substations_file)
        logging.info(f"Loaded substations from '{substations_file}'.")
    except FileNotFoundError:
        logging.error(f"Substations file '{substations_file}' not found.")
        raise
    except Exception as e:
        logging.error(f"Error loading substations file: {e}")
        raise

    try:
        territories = gpd.read_file(territories_file)
        logging.info(f"Loaded service territories from '{territories_file}'.")
    except FileNotFoundError:
        logging.error(f"Territories file '{territories_file}' not found.")
        raise
    except Exception as e:
        logging.error(f"Error loading territories file: {e}")
        raise

    # --- Best Practice: Validate input data schema ---
    required_territory_cols = ["ID", "STATE", "geometry"]
    for col in required_territory_cols:
        if col not in territories.columns:
            msg = f"Missing required column '{col}' in territories file. Aborting."
            logging.error(msg)
            raise ValueError(msg)
    
    if "geometry" not in substations.columns:
        msg = "Missing geometry column in substations file. Aborting."
        logging.error(msg)
        raise ValueError(msg)
    
    logging.info("Input data schema validated successfully.")
    
    return substations, territories

def prepare_data(substations, territories):
    """
    Prepares and aligns the datasets:
      - Renames fields in territories for clarity.
      - Reprojects both datasets to a standard CRS (TARGET_CRS).
    """
    # Rename columns to avoid collisions
    territories = territories.rename(columns={"ID": "territory_id", "STATE": "territory_state"})
    logging.info("Renamed columns in territories for clarity.")

    # --- Best Practice: Standardize CRS for all layers ---
    # Reproject substations to the target CRS
    if substations.crs != TARGET_CRS:
        logging.info(f"Reprojecting substations from {substations.crs} to {TARGET_CRS}.")
        substations = substations.to_crs(TARGET_CRS)
    else:
        logging.info(f"Substations CRS already matches target CRS ({TARGET_CRS}).")

    # Reproject territories to the target CRS
    if territories.crs != TARGET_CRS:
        logging.info(f"Reprojecting territories from {territories.crs} to {TARGET_CRS}.")
        territories = territories.to_crs(TARGET_CRS)
    else:
        logging.info(f"Territories CRS already matches target CRS ({TARGET_CRS}).")
        
    return substations, territories

def perform_spatial_join(substations, territories):
    """
    Performs a spatial join to assign each substation the territory it falls in.
    Uses a 'within' predicate. Raises an exception if the join fails.
    """
    try:
        substations_joined = gpd.sjoin(substations, territories, how="left", predicate="within")
        logging.info("Spatial join completed successfully.")
    except Exception as e:
        logging.error(f"Error during spatial join: {e}")
        raise
    return substations_joined

def assign_territory_names(gdf):
    """
    Creates a new column 'territory_name' for each substation.
    If within a territory, the name is a concatenation of territory_state and territory_id;
    otherwise, it's labeled as 'Lonely'.
    """
    def determine_territory_name(row):
        if pd.notnull(row.get("territory_id")) and pd.notnull(row.get("territory_state")):
            return f"{row['territory_state']}{row['territory_id']}"
        else:
            return "Lonely"
    
    gdf["territory_name"] = gdf.apply(determine_territory_name, axis=1)
    logging.info("Assigned territory names to substations.")
    return gdf

def export_geojson_by_group(gdf, output_folder):
    """
    Groups the GeoDataFrame by 'territory_name' and exports each group as an individual GeoJSON file.
    """
    grouped = gdf.groupby("territory_name")
    for territory_name, group in grouped:
        num_features = len(group)
        logging.info(f"Processing territory '{territory_name}' with {num_features} substation(s).")
        output_path = os.path.join(output_folder, f"{territory_name}.geojson")
        try:
            group.to_file(output_path, driver="GeoJSON")
            logging.info(f"Exported GeoJSON for '{territory_name}' to '{output_path}'.")
        except Exception as e:
            logging.error(f"Error exporting GeoJSON for '{territory_name}': {e}")

def export_gpkg_by_group(gdf, output_path):
    """
    Groups the GeoDataFrame by 'territory_name' and exports each group as a layer in a single GeoPackage file.
    """
    logging.info(f"Preparing to export layers to GeoPackage at '{output_path}'.")
    # Remove the file if it already exists to prevent errors
    if os.path.exists(output_path):
        os.remove(output_path)
        logging.info(f"Removed existing GeoPackage file: '{output_path}'.")
        
    grouped = gdf.groupby("territory_name")
    for territory_name, group in grouped:
        num_features = len(group)
        logging.info(f"Processing territory '{territory_name}' with {num_features} substation(s) for GeoPackage export.")
        
        # Sanitize layer name for GeoPackage (must be alphanumeric)
        layer_name = ''.join(e for e in territory_name if e.isalnum())
        if not layer_name:
            layer_name = "unnamed_layer" # Should not happen with current logic, but good practice

        try:
            # On first write, the file is created. Subsequent writes append layers.
            group.to_file(output_path, layer=layer_name, driver="GPKG")
            logging.info(f"Exported layer '{layer_name}' to GeoPackage '{output_path}'.")
        except Exception as e:
            logging.error(f"Error exporting GeoPackage layer for '{territory_name}': {e}")

def main():
    # Set up logging configuration
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

    # Define input and output file/folder names (bounded by 12 GB environment)
    substations_file = os.path.join("inputs", "cleaned_substations_parallel.geojson")
    territories_file = os.path.join("inputs", "retail_service_territories.geojson")
    output_folder_geojson = os.path.join("outputs", "GeoJSON")
    output_file_gpkg = os.path.join("outputs", "substations_by_territory.gpkg")
    report_file = os.path.join("outputs", "spatial_analysis_report.txt")

    # Clear previous report file if it exists for consistency in outputs
    if os.path.exists(report_file):
        os.remove(report_file)
        logging.info(f"Cleared previous report file: '{report_file}'.")

    # Create output folder in an OS-agnostic way
    os.makedirs(output_folder_geojson, exist_ok=True)
    logging.info(f"Output folder '{output_folder_geojson}' is ready.")

    overall_start = time.perf_counter()

    # -------------------------------------------------------------------------
    # Section 1: Load Data
    # -------------------------------------------------------------------------
    section_start = time.perf_counter()
    try:
        substations, territories = load_data(substations_file, territories_file)
    except Exception:
        logging.error("Failed to load input data. Exiting the script.")
        return
    log_section_timing("Data Loading", section_start, report_file)

    # -------------------------------------------------------------------------
    # Section 2: Data Preparation and CRS Check
    # -------------------------------------------------------------------------
    section_start = time.perf_counter()
    substations, territories = prepare_data(substations, territories)
    log_section_timing("Data Preparation and CRS Check", section_start, report_file)

    # -------------------------------------------------------------------------
    # Section 3: Spatial Join
    # -------------------------------------------------------------------------
    section_start = time.perf_counter()
    try:
        substations_joined = perform_spatial_join(substations, territories)
    except Exception:
        logging.error("Spatial join failed. Exiting the script.")
        return
    log_section_timing("Spatial Join", section_start, report_file)

    # -------------------------------------------------------------------------
    # Section 4: Assign Territory Names
    # -------------------------------------------------------------------------
    section_start = time.perf_counter()
    substations_joined = assign_territory_names(substations_joined)
    log_section_timing("Assign Territory Names", section_start, report_file)

    # -------------------------------------------------------------------------
    # Section 5: Group and Export GeoJSON Files
    # -------------------------------------------------------------------------
    section_start = time.perf_counter()
    export_geojson_by_group(substations_joined, output_folder_geojson)
    log_section_timing("Grouping and Exporting GeoJSON", section_start, report_file)

    # -------------------------------------------------------------------------
    # Section 6: Group and Export GeoPackage File
    # -------------------------------------------------------------------------
    section_start = time.perf_counter()
    export_gpkg_by_group(substations_joined, output_file_gpkg)
    log_section_timing("Grouping and Exporting GeoPackage", section_start, report_file)

    overall_duration = time.perf_counter() - overall_start
    overall_message = f"Overall processing completed in {overall_duration:.2f} seconds."
    logging.info(overall_message)
    with open(report_file, 'a') as f:
        f.write(overall_message + "\n")

if __name__ == "__main__":
    main()
