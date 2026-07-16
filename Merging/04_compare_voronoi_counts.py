#!/usr/bin/env python3
"""
===============================================================================
Script 4 of 4: Voronoi Polygon Count Comparison
===============================================================================
Description:
    This script compares the number of Voronoi polygons per utility between:
    1. The Voronoi GeoJSON files (inputs/GeoJSON (distance cleaned)/)
    2. The mapping CSV files (inputs/mappings/)

    For each utility (identified by SERVICE/territory_id only):
    - Counts polygons in the Voronoi GeoJSON files
    - Counts unique Voronoi_IDs referenced in the mapping CSV files
    - Reports discrepancies and generates a comprehensive comparison summary
    - Tracks which geographic states each SERVICE appears in (for multi-state utilities)

    This helps validate that all Voronoi polygons are properly referenced
    in the intersection mappings.
===============================================================================
"""

import os
import re
import logging
import argparse
from typing import Dict, Set, Tuple, Optional
from collections import defaultdict

import geopandas as gpd
import pandas as pd


# ---------------------------------------------------------------------------
# Setup logging.
# ---------------------------------------------------------------------------
def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )


# ---------------------------------------------------------------------------
# Parse utility identifier from filename.
# ---------------------------------------------------------------------------
def parse_utility_from_filename(filename: str) -> tuple[str, str, str]:
    """
    Extracts (territory_name, state_abbr, territory_id) from filename.
    Expected format: <STATE><territory_id>_voronoi.geojson or <STATE>_mapping.csv
    Returns (territory_name, state_abbr, territory_id) or (None, None, None) if invalid.
    """
    base_name = os.path.basename(filename)
    
    # Handle Voronoi GeoJSON files: AL17534_voronoi.geojson
    voronoi_match = re.match(r'([A-Z]{2})(\d+)_voronoi\.geojson', base_name)
    if voronoi_match:
        state_abbr = voronoi_match.group(1)
        territory_id = voronoi_match.group(2)
        territory_name = f"{state_abbr}{territory_id}"
        return territory_name, state_abbr, territory_id
    
    # Handle mapping CSV files: AL_mapping.csv (contains multiple utilities)
    mapping_match = re.match(r'([A-Z]{2})_mapping\.csv', base_name)
    if mapping_match:
        # For mapping files, we'll need to read the file to get SERVICE values
        return None, mapping_match.group(1), None
    
    return None, None, None


# ---------------------------------------------------------------------------
# Count Voronoi polygons from GeoJSON files.
# ---------------------------------------------------------------------------
def count_voronoi_polygons_from_geojson(voronoi_folder: str) -> Dict[str, int]:
    """
    Counts Voronoi polygons per utility from GeoJSON files.
    Returns: {SERVICE: count} (using SERVICE/territory_id as the utility key)
    """
    counts = defaultdict(int)
    utilities_found = set()
    
    if not os.path.isdir(voronoi_folder):
        logging.error(f"Voronoi folder not found: {voronoi_folder}")
        return counts
    
    logging.info(f"Scanning Voronoi GeoJSON files in: {voronoi_folder}")
    
    for root, _, files in os.walk(voronoi_folder):
        for file in files:
            if not file.endswith('_voronoi.geojson'):
                continue
            
            file_path = os.path.join(root, file)
            territory_name, state_abbr, territory_id = parse_utility_from_filename(file)
            
            if territory_id is None:
                logging.warning(f"Could not parse SERVICE/territory_id from filename: {file}")
                continue
            
            try:
                gdf = gpd.read_file(file_path)
                if gdf.empty:
                    logging.warning(f"Empty Voronoi file: {file}")
                    continue
                
                # Get SERVICE from file (prefer column, fallback to filename)
                if 'SERVICE' in gdf.columns:
                    service = str(gdf['SERVICE'].iloc[0])
                elif territory_id:
                    service = str(territory_id)
                else:
                    logging.warning(f"Could not determine SERVICE for {file}, skipping")
                    continue
                
                polygon_count = len(gdf)
                counts[service] = polygon_count
                utilities_found.add(service)
                
                logging.info(f"  {file}: {polygon_count} polygons for SERVICE {service}")
                
            except Exception as e:
                logging.error(f"Error reading Voronoi file {file_path}: {e}")
                continue
    
    logging.info(f"Found {len(utilities_found)} utilities (SERVICE IDs) in Voronoi GeoJSON files")
    return dict(counts)


# ---------------------------------------------------------------------------
# Count unique Voronoi_IDs from mapping CSV files.
# ---------------------------------------------------------------------------
def count_voronoi_ids_from_mappings(mappings_folder: str) -> Dict[str, Dict[str, Set[str]]]:
    """
    Counts unique Voronoi_IDs per utility from mapping CSV files.
    Returns: {SERVICE: {'count': int, 'states': set of state abbreviations}}
    """
    counts = defaultdict(lambda: {'count': 0, 'states': set()})
    utilities_found = set()
    
    if not os.path.isdir(mappings_folder):
        logging.error(f"Mappings folder not found: {mappings_folder}")
        return counts
    
    logging.info(f"Scanning mapping CSV files in: {mappings_folder}")
    
    for root, _, files in os.walk(mappings_folder):
        for file in files:
            if not file.endswith('_mapping.csv'):
                continue
            
            file_path = os.path.join(root, file)
            _, state_abbr, _ = parse_utility_from_filename(file)
            
            if state_abbr is None:
                logging.warning(f"Could not parse state from filename: {file}")
                continue
            
            try:
                df = pd.read_csv(file_path)
                if df.empty:
                    logging.warning(f"Empty mapping file: {file}")
                    continue
                
                # Verify required columns
                if 'SERVICE' not in df.columns or 'Voronoi_ID' not in df.columns:
                    logging.error(f"Missing required columns in {file}. Need: SERVICE, Voronoi_ID")
                    continue
                
                # Group by SERVICE only, count unique Voronoi_IDs
                # Also track which states each SERVICE appears in
                grouped = df.groupby('SERVICE')['Voronoi_ID'].nunique()
                state_groups = df.groupby('SERVICE')['STATE'].apply(lambda x: set(x.astype(str)))
                
                for service in grouped.index:
                    service_str = str(service)
                    unique_count = grouped[service]
                    states_set = state_groups[service]
                    
                    # Accumulate counts (if same SERVICE appears in multiple states, sum them)
                    counts[service_str]['count'] += unique_count
                    counts[service_str]['states'].update(states_set)
                    utilities_found.add(service_str)
                    
                    logging.info(f"  {file}: {unique_count} unique Voronoi_IDs for SERVICE {service_str} (states: {sorted(states_set)})")
                
            except Exception as e:
                logging.error(f"Error reading mapping file {file_path}: {e}")
                continue
    
    logging.info(f"Found {len(utilities_found)} utilities (SERVICE IDs) in mapping CSV files")
    return dict(counts)


# ---------------------------------------------------------------------------
# Parse expected territories from generation summary (script 02 output).
# ---------------------------------------------------------------------------
def load_expected_territories_from_generation_summary(summary_file: str) -> Optional[Set[str]]:
    """
    Loads expected territory_ids from outputs/voronoi_generation_summary.txt (if present).

    Returns:
        - set of expected territory_id strings, or
        - None if the file is missing/unparseable.
    """
    if not os.path.isfile(summary_file):
        return None

    expected_territories: Set[str] = set()
    try:
        with open(summary_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        in_details = False
        for raw in lines:
            line = raw.strip()
            if line.startswith("Territory Details:"):
                in_details = True
                continue
            if not in_details:
                continue
            if not line:
                continue
            if line.startswith("Territory") or line.startswith("-"):
                continue

            # Expected format: "AK11824         AK     21         0.03"
            parts = line.split()
            if len(parts) < 1:
                continue
            territory_name = parts[0]
            if len(territory_name) > 2:
                territory_id = territory_name[2:]
                if territory_id.isdigit():
                    expected_territories.add(territory_id)

        return expected_territories
    except Exception as e:
        logging.warning(f"Could not parse generation summary file {summary_file}: {e}")
        return None


# ---------------------------------------------------------------------------
# Collect global Voronoi_ID sets for a diagnostic-style summary.
# ---------------------------------------------------------------------------
def collect_geometry_voronoi_ids(voronoi_folder: str) -> Tuple[Set[str], Set[str]]:
    """
    Returns:
        (geometry_ids, geometry_territory_ids)
    """
    geometry_ids: Set[str] = set()
    geometry_territory_ids: Set[str] = set()

    if not os.path.isdir(voronoi_folder):
        logging.error(f"Voronoi folder not found: {voronoi_folder}")
        return geometry_ids, geometry_territory_ids

    for root, _, files in os.walk(voronoi_folder):
        for file in files:
            if not file.endswith('_voronoi.geojson'):
                continue

            file_path = os.path.join(root, file)
            _, _, territory_id = parse_utility_from_filename(file)
            if territory_id:
                geometry_territory_ids.add(str(territory_id))

            try:
                gdf = gpd.read_file(file_path)
            except Exception as e:
                logging.error(f"Error reading Voronoi file {file_path}: {e}")
                continue

            if gdf.empty:
                continue

            if 'Voronoi_ID' not in gdf.columns:
                logging.warning(f"Voronoi_ID column missing in geometry file: {file}")
                continue

            ids = (
                gdf['Voronoi_ID']
                .astype(str)
                .str.strip()
            )
            # Drop empty strings (and 'nan' strings from astype(str))
            ids = ids[(ids != "") & (ids.str.lower() != "nan")]
            geometry_ids.update(set(ids.unique()))

    return geometry_ids, geometry_territory_ids


def collect_mapping_voronoi_ids(mappings_folder: str) -> Tuple[Set[str], Set[str]]:
    """
    Returns:
        (mapping_ids, mapping_territory_ids)
    Territory IDs are extracted from Voronoi_ID prefix before '-'.
    """
    mapping_ids: Set[str] = set()
    mapping_territory_ids: Set[str] = set()

    if not os.path.isdir(mappings_folder):
        logging.error(f"Mappings folder not found: {mappings_folder}")
        return mapping_ids, mapping_territory_ids

    for root, _, files in os.walk(mappings_folder):
        for file in files:
            if not file.endswith('_mapping.csv'):
                continue

            file_path = os.path.join(root, file)
            try:
                df = pd.read_csv(file_path, dtype=str, low_memory=False)
            except Exception as e:
                logging.error(f"Error reading mapping file {file_path}: {e}")
                continue

            if df.empty:
                continue

            if 'Voronoi_ID' not in df.columns:
                logging.warning(f"Voronoi_ID column missing in mapping file: {file}")
                continue

            ids = (
                df['Voronoi_ID']
                .astype(str)
                .str.strip()
            )
            ids = ids[(ids != "") & (ids.str.lower() != "nan")]
            file_ids = set(ids.unique())
            mapping_ids.update(file_ids)

            for vid in file_ids:
                # Expected format: territory_id-pt_key
                if "-" in vid:
                    territory_id = vid.split("-", 1)[0].strip()
                    if territory_id:
                        mapping_territory_ids.add(territory_id)

    return mapping_ids, mapping_territory_ids


def write_voronoi_id_summary_block(
    f,
    geometry_ids: Set[str],
    mapping_ids: Set[str],
    geometry_territory_ids: Set[str],
    mapping_territory_ids: Set[str],
    expected_territory_ids: Optional[Set[str]],
) -> None:
    common_ids = geometry_ids & mapping_ids
    missing_in_mappings = geometry_ids - mapping_ids
    missing_in_geometry = mapping_ids - geometry_ids

    common_territories = geometry_territory_ids & mapping_territory_ids

    geom_count = len(geometry_ids)
    map_count = len(mapping_ids)

    pct_missing_in_mappings = (100 * len(missing_in_mappings) / geom_count) if geom_count else 0.0
    pct_missing_in_geometry = (100 * len(missing_in_geometry) / map_count) if map_count else 0.0

    f.write("SUMMARY\n")
    f.write("=" * 80 + "\n")
    f.write(f"Geometry Voronoi_IDs: {geom_count:,}\n")
    f.write(f"Mapping Voronoi_IDs:  {map_count:,}\n")
    f.write(f"Common IDs:           {len(common_ids):,}\n")
    f.write(
        f"Missing in mappings:  {len(missing_in_mappings):,} ({pct_missing_in_mappings:.1f}% of geometry)\n"
    )
    f.write(
        f"Missing in geometry:  {len(missing_in_geometry):,} ({pct_missing_in_geometry:.1f}% of mappings)\n"
    )
    f.write("\nTerritories:\n")
    f.write(f"  Expected (from summary): {len(expected_territory_ids) if expected_territory_ids is not None else 'N/A'}\n")
    f.write(f"  In geometry:             {len(geometry_territory_ids)}\n")
    f.write(f"  In mappings:             {len(mapping_territory_ids)}\n")
    f.write(f"  Common:                  {len(common_territories)}\n")
    f.write("\n" + "=" * 80 + "\n")
    f.write("Diagnostic complete!\n")
    f.write("=" * 80 + "\n\n")


# ---------------------------------------------------------------------------
# Compare counts and generate report.
# ---------------------------------------------------------------------------
def compare_counts(geojson_counts: Dict[str, int],
                   mapping_counts: Dict[str, Dict[str, Set[str]]],
                   output_file: str,
                   voronoi_folder: Optional[str] = None,
                   mappings_folder: Optional[str] = None) -> None:
    """
    Compares counts and writes a detailed report.
    Uses SERVICE (territory_id) as the utility key, not (STATE, SERVICE).
    """
    # Extract simple count dict from mapping_counts
    mapping_count_dict = {service: info['count'] for service, info in mapping_counts.items()}
    mapping_states_dict = {service: info['states'] for service, info in mapping_counts.items()}
    
    all_utilities = set(geojson_counts.keys()) | set(mapping_count_dict.keys())
    
    if not all_utilities:
        logging.warning("No utilities found to compare.")
        return
    
    # Prepare comparison data
    comparison_data = []
    exact_matches = 0
    discrepancies = 0
    missing_in_mappings = 0
    missing_in_geojson = 0
    
    for service in sorted(all_utilities, key=lambda x: int(x) if x.isdigit() else 999999):
        geojson_count = geojson_counts.get(service, 0)
        mapping_count = mapping_count_dict.get(service, 0)
        states_in_mappings = sorted(mapping_states_dict.get(service, set()))
        states_str = ', '.join(states_in_mappings) if states_in_mappings else 'None'
        
        status = "Match"
        if service not in mapping_count_dict:
            status = "Missing in Mappings"
            missing_in_mappings += 1
        elif service not in geojson_counts:
            status = "Missing in GeoJSON"
            missing_in_geojson += 1
        elif geojson_count != mapping_count:
            status = "Mismatch"
            discrepancies += 1
        else:
            exact_matches += 1
        
        diff = mapping_count - geojson_count
        
        comparison_data.append({
            'Service': service,
            'GeoJSON_Polygons': geojson_count,
            'Mapped_VoronoiIDs': mapping_count,
            'Difference': diff,
            'StatesWithMappings': states_str,
            'Status': status
        })
    
    # Calculate additional statistics
    total_polygons_geojson = sum(geojson_counts.values())
    total_polygons_mapped = sum(mapping_count_dict.values())
    match_percentage = (exact_matches / len(all_utilities) * 100) if all_utilities else 0
    
    # Analyze mismatches
    mismatch_data = [row for row in comparison_data if row['Status'] == 'Mismatch']
    if mismatch_data:
        avg_diff = sum(abs(row['Difference']) for row in mismatch_data) / len(mismatch_data)
        max_diff = max(abs(row['Difference']) for row in mismatch_data)
        under_mapped = sum(1 for row in mismatch_data if row['Difference'] < 0)
        over_mapped = sum(1 for row in mismatch_data if row['Difference'] > 0)
    else:
        avg_diff = max_diff = under_mapped = over_mapped = 0
    
    # Group by status for better organization
    matches = [row for row in comparison_data if row['Status'] == 'Match']
    mismatches = [row for row in comparison_data if row['Status'] == 'Mismatch']
    missing_mappings = [row for row in comparison_data if row['Status'] == 'Missing in Mappings']
    missing_geojson = [row for row in comparison_data if row['Status'] == 'Missing in GeoJSON']
    
    # Ensure output directory exists
    output_dir = os.path.dirname(output_file)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
    
    # Write comprehensive report
    with open(output_file, 'w', encoding='utf-8') as f:
        # Diagnostic-style global Voronoi_ID summary (to catch issues hidden by per-SERVICE counts)
        try:
            # Use provided folders or default to new directory structure
            if voronoi_folder is None:
                voronoi_folder = os.path.join("inputs", "GeoJSON (distance cleaned)")
            if mappings_folder is None:
                mappings_folder = os.path.join("inputs", "mappings")
            summary_file = os.path.join("outputs", "voronoi_generation_summary.txt")

            expected_territory_ids = load_expected_territories_from_generation_summary(summary_file)
            geometry_ids, geometry_territory_ids = collect_geometry_voronoi_ids(voronoi_folder)
            mapping_ids, mapping_territory_ids = collect_mapping_voronoi_ids(mappings_folder)
            write_voronoi_id_summary_block(
                f=f,
                geometry_ids=geometry_ids,
                mapping_ids=mapping_ids,
                geometry_territory_ids=geometry_territory_ids,
                mapping_territory_ids=mapping_territory_ids,
                expected_territory_ids=expected_territory_ids,
            )
        except Exception as e:
            f.write("SUMMARY\n")
            f.write("=" * 80 + "\n")
            f.write(f"WARNING: Could not generate Voronoi_ID diagnostic summary: {e}\n")
            f.write("=" * 80 + "\n\n")

        f.write("=" * 90 + "\n")
        f.write("VORONOI POLYGON COUNT COMPARISON REPORT\n")
        f.write("=" * 90 + "\n\n")
        
        f.write("OVERVIEW\n")
        f.write("-" * 90 + "\n")
        f.write("This report compares Voronoi polygon counts between:\n")
        f.write("  1. GeoJSON files (inputs/GeoJSON (distance cleaned)/)\n")
        f.write("  2. Mapping CSV files (inputs/mappings/)\n\n")
        f.write("IMPORTANT: Utilities are identified by SERVICE (territory_id) only,\n")
        f.write("           not by (STATE, SERVICE), since STATE labels in Voronoi files\n")
        f.write("           may reflect company HQ state rather than geographic location.\n\n")
        
        f.write("=" * 90 + "\n\n")
        
        f.write("EXECUTIVE SUMMARY\n")
        f.write("-" * 90 + "\n")
        f.write(f"Total utilities (SERVICE IDs) analyzed: {len(all_utilities):,}\n")
        f.write(f"Total Voronoi polygons in GeoJSON files: {total_polygons_geojson:,}\n")
        f.write(f"Total unique Voronoi_IDs in mapping files: {total_polygons_mapped:,}\n")
        f.write(f"Overall polygon coverage: {(total_polygons_mapped/total_polygons_geojson*100) if total_polygons_geojson > 0 else 0:.1f}%\n\n")
        
        f.write("Status Breakdown:\n")
        f.write(f"  ✓ Exact matches: {exact_matches:,} ({match_percentage:.1f}%)\n")
        f.write(f"  ⚠ Count mismatches: {discrepancies:,}\n")
        f.write(f"  ✗ Missing in mappings: {missing_in_mappings:,}\n")
        f.write(f"  ✗ Missing in GeoJSON: {missing_in_geojson:,}\n\n")
        
        if exact_matches == len(all_utilities):
            f.write("✓ SUCCESS: All utilities match perfectly!\n\n")
        else:
            f.write("⚠ ATTENTION: Some discrepancies were found. See detailed analysis below.\n\n")
        
        if mismatch_data:
            f.write("Mismatch Analysis:\n")
            f.write(f"  Average absolute difference: {avg_diff:.1f} polygons\n")
            f.write(f"  Maximum absolute difference: {max_diff:,} polygons\n")
            f.write(f"  Utilities with fewer mapped IDs than polygons: {under_mapped}\n")
            f.write(f"  Utilities with more mapped IDs than polygons: {over_mapped}\n\n")
        
        f.write("=" * 90 + "\n\n")
        
        # Detailed comparison table
        f.write("DETAILED COMPARISON BY SERVICE (territory_id)\n")
        f.write("-" * 90 + "\n")
        f.write(f"{'Service':<12} {'GeoJSON':<12} {'Mapped IDs':<12} {'Diff':<10} {'Coverage':<10} {'States':<20} {'Status':<15}\n")
        f.write("-" * 90 + "\n")
        
        for row in comparison_data:
            coverage_pct = (row['Mapped_VoronoiIDs'] / row['GeoJSON_Polygons'] * 100) if row['GeoJSON_Polygons'] > 0 else 0.0
            coverage_str = f"{coverage_pct:.1f}%" if row['GeoJSON_Polygons'] > 0 else "N/A"
            
            # Truncate states if too long
            states_display = row['StatesWithMappings']
            if len(states_display) > 18:
                states_display = states_display[:15] + "..."
            
            f.write(f"{row['Service']:<12} {row['GeoJSON_Polygons']:<12,} {row['Mapped_VoronoiIDs']:<12,} "
                   f"{row['Difference']:<10,} {coverage_str:<10} {states_display:<20} {row['Status']:<15}\n")
        
        # Detailed discrepancy sections
        if missing_mappings:
            f.write("\n" + "=" * 90 + "\n\n")
            f.write("MISSING IN MAPPINGS (Utilities with Voronoi polygons but no mapped centroids)\n")
            f.write("-" * 90 + "\n")
            f.write(f"Total: {len(missing_mappings)} utilities\n\n")
            f.write(f"{'Service':<12} {'Polygons':<12} {'States in GeoJSON':<30}\n")
            f.write("-" * 90 + "\n")
            for row in sorted(missing_mappings, key=lambda x: x['GeoJSON_Polygons'], reverse=True)[:20]:
                f.write(f"{row['Service']:<12} {row['GeoJSON_Polygons']:<12,} {'(from filename)':<30}\n")
            if len(missing_mappings) > 20:
                f.write(f"\n... and {len(missing_mappings) - 20} more utilities missing in mappings.\n")
        
        if missing_geojson:
            f.write("\n" + "=" * 90 + "\n\n")
            f.write("MISSING IN GEOJSON (Utilities in mappings but no Voronoi file found)\n")
            f.write("-" * 90 + "\n")
            f.write(f"Total: {len(missing_geojson)} utilities\n\n")
            f.write(f"{'Service':<12} {'Mapped IDs':<12} {'States':<30}\n")
            f.write("-" * 90 + "\n")
            for row in sorted(missing_geojson, key=lambda x: x['Mapped_VoronoiIDs'], reverse=True)[:20]:
                f.write(f"{row['Service']:<12} {row['Mapped_VoronoiIDs']:<12,} {row['StatesWithMappings']:<30}\n")
            if len(missing_geojson) > 20:
                f.write(f"\n... and {len(missing_geojson) - 20} more utilities missing in GeoJSON.\n")
        
        if mismatches:
            f.write("\n" + "=" * 90 + "\n\n")
            f.write("COUNT MISMATCHES (Polygon count differs from mapped Voronoi_ID count)\n")
            f.write("-" * 90 + "\n")
            f.write(f"Total: {len(mismatches)} utilities\n\n")
            f.write("NOTE: Some difference is expected due to centroid-based assignment.\n")
            f.write("      Voronoi polygons may not contain any census block centroids.\n\n")
            f.write(f"{'Service':<12} {'GeoJSON':<12} {'Mapped':<12} {'Diff':<10} {'Coverage':<10} {'States':<20}\n")
            f.write("-" * 90 + "\n")
            
            # Sort by absolute difference (largest first)
            for row in sorted(mismatches, key=lambda x: abs(x['Difference']), reverse=True)[:30]:
                coverage_pct = (row['Mapped_VoronoiIDs'] / row['GeoJSON_Polygons'] * 100) if row['GeoJSON_Polygons'] > 0 else 0.0
                coverage_str = f"{coverage_pct:.1f}%"
                
                states_display = row['StatesWithMappings']
                if len(states_display) > 18:
                    states_display = states_display[:15] + "..."
                
                f.write(f"{row['Service']:<12} {row['GeoJSON_Polygons']:<12,} {row['Mapped_VoronoiIDs']:<12,} "
                       f"{row['Difference']:<10,} {coverage_str:<10} {states_display:<20}\n")
            
            if len(mismatches) > 30:
                f.write(f"\n... and {len(mismatches) - 30} more utilities with mismatches.\n")
        
        # Summary by state (for utilities that appear in multiple states)
        multi_state_utilities = [row for row in comparison_data if row['StatesWithMappings'] != 'None' and ',' in row['StatesWithMappings']]
        if multi_state_utilities:
            f.write("\n" + "=" * 90 + "\n\n")
            f.write("MULTI-STATE UTILITIES (SERVICE IDs that appear in multiple geographic states)\n")
            f.write("-" * 90 + "\n")
            f.write(f"Total: {len(multi_state_utilities)} utilities span multiple states\n\n")
            f.write("This indicates utilities whose service territories cross state boundaries.\n\n")
            f.write(f"{'Service':<12} {'States':<40} {'Status':<15}\n")
            f.write("-" * 90 + "\n")
            for row in sorted(multi_state_utilities, key=lambda x: len(x['StatesWithMappings'].split(',')), reverse=True)[:15]:
                f.write(f"{row['Service']:<12} {row['StatesWithMappings']:<40} {row['Status']:<15}\n")
            if len(multi_state_utilities) > 15:
                f.write(f"\n... and {len(multi_state_utilities) - 15} more multi-state utilities.\n")
        
        f.write("\n" + "=" * 90 + "\n")
        f.write("END OF REPORT\n")
        f.write("=" * 90 + "\n")
    
    logging.info(f"Comparison report written to: {output_file}")
    
    # Also create a CSV summary
    csv_file = output_file.replace('.txt', '.csv')
    df_comparison = pd.DataFrame(comparison_data)
    df_comparison.to_csv(csv_file, index=False)
    logging.info(f"Comparison CSV written to: {csv_file}")


# ---------------------------------------------------------------------------
# Main function.
# ---------------------------------------------------------------------------
def main(args):
    setup_logging()
    logging.info("--- Script 4: Voronoi Polygon Count Comparison ---")
    
    voronoi_folder = os.path.join("inputs", "GeoJSON (distance cleaned)")
    mappings_folder = os.path.join("inputs", "mappings")
    output_file = os.path.join("outputs", "voronoi_count_comparison.txt")
    
    # Count polygons from GeoJSON files
    logging.info("\n[Step 1] Counting Voronoi polygons from GeoJSON files...")
    geojson_counts = count_voronoi_polygons_from_geojson(voronoi_folder)
    
    # Count unique Voronoi_IDs from mapping CSV files
    logging.info("\n[Step 2] Counting unique Voronoi_IDs from mapping CSV files...")
    mapping_counts = count_voronoi_ids_from_mappings(mappings_folder)
    
    # Compare and generate report
    logging.info("\n[Step 3] Comparing counts and generating report...")
    compare_counts(geojson_counts, mapping_counts, output_file, voronoi_folder, mappings_folder)
    
    logging.info("\n--- Comparison complete ---")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Compare Voronoi polygon counts between GeoJSON and mapping CSV files."
    )
    args = parser.parse_args()
    main(args)
