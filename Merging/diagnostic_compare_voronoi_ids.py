"""
Diagnostic script to compare Voronoi_IDs between:
1. Geometry files in inputs/GeoJSON (distance cleaned)/
2. Mapping files in inputs/mappings/ (which link tracts to Voronoi_IDs)

The Voronoi_ID format is: {territory_id}-{pt_key}
- territory_id comes from filename (e.g., AL17534.geojson → "17534")
- pt_key comes from ID column or DataFrame index
"""

from pathlib import Path
import geopandas as gpd
import pandas as pd
from collections import Counter
import re

# Paths
base_dir = Path(__file__).resolve().parent
voronoi_geojson_dir = base_dir / "inputs" / "GeoJSON (distance cleaned)"
mapping_dir = base_dir / "inputs" / "mappings"
summary_file = base_dir / "voronoi_generation_summary.txt"

print("=" * 80)
print("Voronoi_ID Comparison Diagnostic")
print("=" * 80)
print("\nComparing Voronoi_IDs between:")
print(f"  1. Geometry files: {voronoi_geojson_dir}")
print(f"  2. Mapping files: {mapping_dir}")
print(f"  3. Generation summary: {summary_file}")
print("=" * 80)

# ============================================================================
# 0. Load expected territories from generation summary
# ============================================================================
print("\n0. Loading expected territories from generation summary...")
print(f"   File: {summary_file}")

expected_territories = {}  # territory_id -> {state, expected_polygons, territory_name}

if summary_file.exists():
    with open(summary_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # Find the territory details section
    in_details = False
    for line in lines:
        line = line.strip()
        if line.startswith("Territory Details:"):
            in_details = True
            continue
        if in_details and line.startswith("Territory"):
            continue  # Skip header line
        if in_details and line.startswith("-"):
            continue  # Skip separator line
        if in_details and line:
            # Parse territory line: "AK11824         AK     21         0.03"
            parts = line.split()
            if len(parts) >= 3:
                territory_name = parts[0]  # e.g., "AK11824"
                state = parts[1]  # e.g., "AK"
                expected_polygons = int(parts[2])  # e.g., 21
                
                # Extract territory_id from territory_name (e.g., "AK11824" -> "11824")
                if len(territory_name) > 2:
                    territory_id = territory_name[2:]
                    expected_territories[territory_id] = {
                        'state': state,
                        'expected_polygons': expected_polygons,
                        'territory_name': territory_name
                    }
    
    print(f"   Found {len(expected_territories)} expected territories")
    print(f"   Total expected polygons: {sum(t['expected_polygons'] for t in expected_territories.values()):,}")
else:
    print(f"   WARNING: Summary file not found!")

# ============================================================================
# 1. Load all Voronoi_IDs from geometry files
# ============================================================================
print("\n1. Loading Voronoi_IDs from geometry files...")
print(f"   Directory: {voronoi_geojson_dir}")

geojson_files = sorted(voronoi_geojson_dir.glob("*.geojson"))
print(f"   Found {len(geojson_files)} GeoJSON files")

geometry_ids = set()
geometry_ids_by_file = {}
geometry_ids_by_territory = {}
geometry_total_rows = 0

# Pattern to extract territory_id from filename: STATE + ID + _voronoi.geojson
# Examples: AL17534_voronoi.geojson → territory_id = "17534"
filename_pattern = re.compile(r'^[A-Z]{2}(\d+)_voronoi\.geojson$')

for fp in geojson_files:
    try:
        # Extract territory_id from filename
        match = filename_pattern.match(fp.name)
        if match:
            territory_id = match.group(1)
        else:
            # Fallback: try to extract number after state code
            territory_id = None
            parts = fp.name.replace('_voronoi.geojson', '').split('_')
            if len(parts) >= 1 and len(parts[0]) > 2:
                potential_id = parts[0][2:]
                if potential_id.isdigit():
                    territory_id = potential_id
        
        gdf = gpd.read_file(fp, engine="pyogrio")
        if "Voronoi_ID" not in gdf.columns:
            print(f"   WARNING: {fp.name} missing Voronoi_ID column")
            continue
        
        # Standardize (same as in 04_create_final_geojson.py)
        gdf["Voronoi_ID"] = gdf["Voronoi_ID"].astype(str).str.strip()
        file_ids = set(gdf["Voronoi_ID"].unique())
        geometry_ids.update(file_ids)
        geometry_ids_by_file[fp.name] = file_ids
        
        # Group by territory_id
        if territory_id:
            if territory_id not in geometry_ids_by_territory:
                geometry_ids_by_territory[territory_id] = set()
            geometry_ids_by_territory[territory_id].update(file_ids)
        
        geometry_total_rows += len(gdf)
        
    except Exception as e:
        print(f"   ERROR loading {fp.name}: {e}")

print(f"   Total geometry rows: {geometry_total_rows:,}")
print(f"   Unique Voronoi_IDs in geometry: {len(geometry_ids):,}")
print(f"   Territories found: {len(geometry_ids_by_territory)}")

# ============================================================================
# 2. Load all Voronoi_IDs from mapping files
# ============================================================================
print("\n2. Loading Voronoi_IDs from mapping files...")
print(f"   Directory: {mapping_dir}")

mapping_files = sorted(mapping_dir.glob("*_mapping.csv"))
print(f"   Found {len(mapping_files)} mapping files")

mapping_ids = set()
mapping_ids_by_file = {}
mapping_ids_by_territory = {}
mapping_total_rows = 0

# Pattern to extract state from filename: STATE_mapping.csv
# Examples: AL_mapping.csv → state = "AL"
state_pattern = re.compile(r'^([A-Z]{2})_mapping\.csv$')

for fp in mapping_files:
    try:
        # Extract state from filename
        match = state_pattern.match(fp.name)
        state_abbr = match.group(1) if match else None
        
        df_map = pd.read_csv(fp, dtype=str, low_memory=False)
        if "Voronoi_ID" not in df_map.columns:
            print(f"   WARNING: {fp.name} missing Voronoi_ID column")
            continue
        
        # Standardize
        df_map["Voronoi_ID"] = df_map["Voronoi_ID"].astype(str).str.strip()
        file_ids = set(df_map["Voronoi_ID"].unique())
        mapping_ids.update(file_ids)
        mapping_ids_by_file[fp.name] = file_ids
        
        # Extract territory_id from Voronoi_IDs (format: territory_id-pt_key)
        territory_ids_in_file = set()
        for vid in file_ids:
            if "-" in vid:
                territory_id = vid.split("-")[0]
                territory_ids_in_file.add(territory_id)
                if territory_id not in mapping_ids_by_territory:
                    mapping_ids_by_territory[territory_id] = set()
                mapping_ids_by_territory[territory_id].add(vid)
        
        mapping_total_rows += len(df_map)
        
    except Exception as e:
        print(f"   ERROR loading {fp.name}: {e}")

print(f"   Total mapping rows: {mapping_total_rows:,}")
print(f"   Unique Voronoi_IDs in mappings: {len(mapping_ids):,}")
print(f"   Territories found: {len(mapping_ids_by_territory)}")

# ============================================================================
# 3. Compare IDs
# ============================================================================
print("\n3. Comparing Voronoi_IDs...")

# IDs in geometry but NOT in mappings
missing_in_mappings = geometry_ids - mapping_ids
print(f"   IDs in geometry but NOT in mappings: {len(missing_in_mappings):,}")

# IDs in mappings but NOT in geometry
missing_in_geometry = mapping_ids - geometry_ids
print(f"   IDs in mappings but NOT in geometry: {len(missing_in_geometry):,}")

# IDs in both
common_ids = geometry_ids & mapping_ids
print(f"   IDs in both: {len(common_ids):,}")

# ============================================================================
# 4. Sample missing IDs
# ============================================================================
print("\n4. Sample analysis...")

if missing_in_mappings:
    print(f"\n   Sample of {min(20, len(missing_in_mappings))} IDs in geometry but NOT in mappings:")
    for i, vid in enumerate(sorted(missing_in_mappings)[:20]):
        print(f"      {i+1:2d}. {vid}")
        # Find which file(s) contain this ID
        files_with_id = [fname for fname, ids in geometry_ids_by_file.items() if vid in ids]
        if files_with_id:
            print(f"          Found in: {files_with_id[0]}")
        # Extract territory_id
        if "-" in vid:
            territory_id = vid.split("-")[0]
            print(f"          Territory ID: {territory_id}")
    
    if len(missing_in_mappings) > 20:
        print(f"   ... and {len(missing_in_mappings) - 20} more")

if missing_in_geometry:
    print(f"\n   Sample of {min(20, len(missing_in_geometry))} IDs in mappings but NOT in geometry:")
    for i, vid in enumerate(sorted(missing_in_geometry)[:20]):
        print(f"      {i+1:2d}. {vid}")
        # Find which mapping file(s) contain this ID
        files_with_id = [fname for fname, ids in mapping_ids_by_file.items() if vid in ids]
        if files_with_id:
            print(f"          Found in: {files_with_id[0]}")
        # Extract territory_id
        if "-" in vid:
            territory_id = vid.split("-")[0]
            print(f"          Territory ID: {territory_id}")
    
    if len(missing_in_geometry) > 20:
        print(f"   ... and {len(missing_in_geometry) - 20} more")

# ============================================================================
# 5. Check for format issues
# ============================================================================
print("\n5. Format analysis...")

# Check for patterns in missing IDs
def extract_pattern(vid):
    """Extract pattern from Voronoi_ID"""
    if "-" in vid:
        parts = vid.split("-")
        if len(parts) == 2:
            return f"Territory {parts[0]}"
    return f"Pattern: {vid[:10]}..."

print("\n   Patterns in missing_in_mappings (first 20):")
pattern_counts = Counter([extract_pattern(vid) for vid in sorted(missing_in_mappings)[:20]])
for pattern, count in pattern_counts.most_common(10):
    print(f"      {pattern}: {count}")

print("\n   Patterns in missing_in_geometry (first 20):")
pattern_counts = Counter([extract_pattern(vid) for vid in sorted(missing_in_geometry)[:20]])
for pattern, count in pattern_counts.most_common(10):
    print(f"      {pattern}: {count}")

# Check for whitespace issues (should be handled by .strip())
geometry_with_whitespace = [vid for vid in geometry_ids if vid != vid.strip()]
mapping_with_whitespace = [vid for vid in mapping_ids if vid != vid.strip()]

if geometry_with_whitespace:
    print(f"\n   WARNING: Found {len(geometry_with_whitespace)} IDs with whitespace in geometry (should be stripped)")
if mapping_with_whitespace:
    print(f"\n   WARNING: Found {len(mapping_with_whitespace)} IDs with whitespace in mappings (should be stripped)")

# Check for empty IDs
geometry_empty = [vid for vid in geometry_ids if not vid or vid.strip() == ""]
mapping_empty = [vid for vid in mapping_ids if not vid or vid.strip() == ""]

if geometry_empty:
    print(f"\n   WARNING: Found {len(geometry_empty)} empty Voronoi_IDs in geometry")
if mapping_empty:
    print(f"\n   WARNING: Found {len(mapping_empty)} empty Voronoi_IDs in mappings")

# Check ID format consistency
def validate_id_format(vid):
    """Check if ID follows format: territory_id-pt_key"""
    if not vid or vid.strip() == "":
        return False, "empty"
    if "-" not in vid:
        return False, "no_dash"
    parts = vid.split("-")
    if len(parts) != 2:
        return False, "wrong_parts"
    if not parts[0] or not parts[1]:
        return False, "empty_part"
    return True, "valid"

geometry_format_issues = {}
mapping_format_issues = {}

for vid in geometry_ids:
    valid, issue = validate_id_format(vid)
    if not valid:
        geometry_format_issues[issue] = geometry_format_issues.get(issue, 0) + 1

for vid in mapping_ids:
    valid, issue = validate_id_format(vid)
    if not valid:
        mapping_format_issues[issue] = mapping_format_issues.get(issue, 0) + 1

if geometry_format_issues:
    print(f"\n   WARNING: Format issues in geometry IDs:")
    for issue, count in geometry_format_issues.items():
        print(f"      {issue}: {count}")

if mapping_format_issues:
    print(f"\n   WARNING: Format issues in mapping IDs:")
    for issue, count in mapping_format_issues.items():
        print(f"      {issue}: {count}")

# ============================================================================
# 6. Check for duplicates
# ============================================================================
print("\n6. Checking for duplicates...")

# Check for duplicate Voronoi_IDs within geometry (across files)
all_geometry_ids_list = []
for fname, ids in geometry_ids_by_file.items():
    all_geometry_ids_list.extend(ids)

geometry_id_counts = Counter(all_geometry_ids_list)
geometry_duplicates = {vid: count for vid, count in geometry_id_counts.items() if count > 1}

if geometry_duplicates:
    print(f"   WARNING: Found {len(geometry_duplicates)} duplicate Voronoi_IDs across geometry files")
    print(f"   Sample duplicates (first 10):")
    for vid, count in list(geometry_duplicates.items())[:10]:
        print(f"      {vid}: appears {count} times")
else:
    print(f"   No duplicates in geometry files (good)")

# Check for duplicates in mappings (within same file or across files)
all_mapping_ids_list = []
for fname, ids in mapping_ids_by_file.items():
    all_mapping_ids_list.extend(ids)

mapping_id_counts = Counter(all_mapping_ids_list)
mapping_duplicates = {vid: count for vid, count in mapping_id_counts.items() if count > 1}

if mapping_duplicates:
    print(
        f"\n   NOTE: Found {len(mapping_duplicates)} Voronoi_IDs appearing in multiple mapping files."
    )
    print(
        "   This is often EXPECTED for multi-state service territories: the same Voronoi_ID can be"
        " assigned blocks from multiple states, so it shows up in multiple {STATE}_mapping.csv files."
    )
    print(f"   Sample duplicates (first 10):")
    for vid, count in list(mapping_duplicates.items())[:10]:
        print(f"      {vid}: appears {count} times")
else:
    print(f"   No duplicates in mapping files (good)")

# ============================================================================
# 7. Territory-level comparison
# ============================================================================
print("\n7. Territory-level comparison...")

# Find territories that appear in both
common_territories = set(geometry_ids_by_territory.keys()) & set(mapping_ids_by_territory.keys())
geometry_only_territories = set(geometry_ids_by_territory.keys()) - set(mapping_ids_by_territory.keys())
mapping_only_territories = set(mapping_ids_by_territory.keys()) - set(geometry_ids_by_territory.keys())

print(f"   Territories in both: {len(common_territories)}")
print(f"   Territories only in geometry: {len(geometry_only_territories)}")
if geometry_only_territories:
    print(f"      Sample: {sorted(list(geometry_only_territories))[:10]}")
print(f"   Territories only in mappings: {len(mapping_only_territories)}")
if mapping_only_territories:
    print(f"      Sample: {sorted(list(mapping_only_territories))[:10]}")

# For common territories, check ID overlap
if common_territories:
    print(f"\n   Territory-level ID overlap (sample of 10 territories):")
    sample_territories = sorted(list(common_territories))[:10]
    for territory_id in sample_territories:
        geom_ids = geometry_ids_by_territory[territory_id]
        map_ids = mapping_ids_by_territory[territory_id]
        common = geom_ids & map_ids
        geom_only = geom_ids - map_ids
        map_only = map_ids - geom_ids
        print(f"      Territory {territory_id}:")
        print(f"         Geometry IDs: {len(geom_ids)}, Mapping IDs: {len(map_ids)}")
        print(f"         Common: {len(common)}, Geometry-only: {len(geom_only)}, Mapping-only: {len(map_only)}")

# ============================================================================
# 8. Compare with expected territories from generation summary
# ============================================================================
print("\n8. Comparing with expected territories from generation summary...")

if expected_territories:
    # Territories expected but missing from geometry
    expected_territory_ids = set(expected_territories.keys())
    geometry_territory_ids = set(geometry_ids_by_territory.keys())
    mapping_territory_ids = set(mapping_ids_by_territory.keys())
    
    missing_from_geometry = expected_territory_ids - geometry_territory_ids
    missing_from_mappings = expected_territory_ids - mapping_territory_ids
    missing_from_both = missing_from_geometry & missing_from_mappings
    missing_from_geometry_only = missing_from_geometry - missing_from_mappings
    missing_from_mappings_only = missing_from_mappings - missing_from_geometry
    
    print(f"\n   Expected territories: {len(expected_territory_ids)}")
    print(f"   Found in geometry:    {len(geometry_territory_ids)}")
    print(f"   Found in mappings:    {len(mapping_territory_ids)}")
    
    print(f"\n   Missing territories:")
    print(f"      Missing from BOTH geometry and mappings: {len(missing_from_both)}")
    if missing_from_both:
        print(f"      Territories missing from both:")
        for tid in sorted(missing_from_both)[:20]:
            info = expected_territories[tid]
            geom_file = f"{info['territory_name']}_voronoi.geojson"
            map_file = f"{info['state']}_mapping.csv"
            print(f"         {info['territory_name']} ({info['state']}) - Expected {info['expected_polygons']} polygons")
            print(f"            Geometry file: {geom_file} ({'EXISTS' if (voronoi_geojson_dir / geom_file).exists() else 'MISSING'})")
            print(f"            Mapping file:   {map_file} ({'EXISTS' if (mapping_dir / map_file).exists() else 'MISSING'})")
        if len(missing_from_both) > 20:
            print(f"         ... and {len(missing_from_both) - 20} more")
    
    print(f"\n      Missing from geometry only: {len(missing_from_geometry_only)}")
    if missing_from_geometry_only:
        print(f"      Territories missing from geometry files:")
        for tid in sorted(missing_from_geometry_only)[:20]:
            info = expected_territories[tid]
            expected_file = f"{info['territory_name']}_voronoi.geojson"
            print(f"         {info['territory_name']} ({info['state']}) - Expected {info['expected_polygons']} polygons")
            print(f"            Expected file: {expected_file}")
            # Check if file exists but has no Voronoi_IDs
            expected_path = voronoi_geojson_dir / expected_file
            if expected_path.exists():
                print(f"            WARNING: File exists but territory not found in loaded data!")
            else:
                print(f"            File missing: {expected_file}")
        if len(missing_from_geometry_only) > 20:
            print(f"         ... and {len(missing_from_geometry_only) - 20} more")
    
    print(f"\n      Missing from mappings only: {len(missing_from_mappings_only)}")
    if missing_from_mappings_only:
        print(f"      Territories missing from mapping files:")
        for tid in sorted(missing_from_mappings_only)[:20]:
            info = expected_territories[tid]
            expected_file = f"{info['state']}_mapping.csv"
            print(f"         {info['territory_name']} ({info['state']}) - Expected {info['expected_polygons']} polygons")
            print(f"            Expected mapping file: {expected_file}")
            # Check if mapping file exists
            expected_path = mapping_dir / expected_file
            if expected_path.exists():
                print(f"            WARNING: Mapping file exists but territory not found in loaded data!")
            else:
                print(f"            Mapping file missing: {expected_file}")
        if len(missing_from_mappings_only) > 20:
            print(f"         ... and {len(missing_from_mappings_only) - 20} more")
    
    # Check polygon counts for territories that exist
    print(f"\n   Polygon count comparison (territories in all three sources):")
    all_three = expected_territory_ids & geometry_territory_ids & mapping_territory_ids
    if all_three:
        mismatches = []
        for tid in sorted(list(all_three))[:20]:
            expected = expected_territories[tid]['expected_polygons']
            geom_count = len(geometry_ids_by_territory[tid])
            map_count = len(mapping_ids_by_territory[tid])
            
            if expected != geom_count or expected != map_count or geom_count != map_count:
                info = expected_territories[tid]
                mismatches.append({
                    'territory': info['territory_name'],
                    'state': info['state'],
                    'expected': expected,
                    'geometry': geom_count,
                    'mapping': map_count
                })
        
        if mismatches:
            print(f"      Found {len(mismatches)} territories with count mismatches (showing first 20):")
            for m in mismatches[:20]:
                print(f"         {m['territory']} ({m['state']}):")
                print(f"            Expected: {m['expected']}, Geometry: {m['geometry']}, Mapping: {m['mapping']}")
        else:
            print(f"      All {len(all_three)} territories have matching polygon counts!")
    
    # Territories in geometry/mappings but not in expected
    unexpected_in_geometry = geometry_territory_ids - expected_territory_ids
    unexpected_in_mappings = mapping_territory_ids - expected_territory_ids
    
    if unexpected_in_geometry:
        print(f"\n   WARNING: {len(unexpected_in_geometry)} territories in geometry but NOT in generation summary:")
        for tid in sorted(list(unexpected_in_geometry))[:10]:
            geom_count = len(geometry_ids_by_territory[tid])
            print(f"      Territory {tid}: {geom_count} polygons")
        if len(unexpected_in_geometry) > 10:
            print(f"      ... and {len(unexpected_in_geometry) - 10} more")
    
    if unexpected_in_mappings:
        print(f"\n   WARNING: {len(unexpected_in_mappings)} territories in mappings but NOT in generation summary:")
        for tid in sorted(list(unexpected_in_mappings))[:10]:
            map_count = len(mapping_ids_by_territory[tid])
            print(f"      Territory {tid}: {map_count} polygons")
        if len(unexpected_in_mappings) > 10:
            print(f"      ... and {len(unexpected_in_mappings) - 10} more")

# ============================================================================
# 9. Summary
# ============================================================================
print("\n" + "=" * 80)
print("SUMMARY")
print("=" * 80)
print(f"Geometry Voronoi_IDs: {len(geometry_ids):,}")
print(f"Mapping Voronoi_IDs:  {len(mapping_ids):,}")
print(f"Common IDs:           {len(common_ids):,}")
print(f"Missing in mappings:  {len(missing_in_mappings):,} ({100*len(missing_in_mappings)/len(geometry_ids):.1f}% of geometry)")
print(f"Missing in geometry:  {len(missing_in_geometry):,} ({100*len(missing_in_geometry)/len(mapping_ids):.1f}% of mappings)")

print(f"\nTerritories:")
print(f"  Expected (from summary): {len(expected_territories) if expected_territories else 'N/A'}")
print(f"  In geometry:             {len(geometry_ids_by_territory)}")
print(f"  In mappings:             {len(mapping_ids_by_territory)}")
print(f"  Common:                  {len(common_territories)}")

if expected_territories:
    expected_territory_ids = set(expected_territories.keys())
    geometry_territory_ids = set(geometry_ids_by_territory.keys())
    mapping_territory_ids = set(mapping_ids_by_territory.keys())
    
    print(f"\nMissing territories:")
    print(f"  Missing from geometry: {len(expected_territory_ids - geometry_territory_ids)}")
    print(f"  Missing from mappings: {len(expected_territory_ids - mapping_territory_ids)}")
    print(f"  Missing from both:     {len((expected_territory_ids - geometry_territory_ids) & (expected_territory_ids - mapping_territory_ids))}")

print("\n" + "=" * 80)
print("Diagnostic complete!")
print("=" * 80)
