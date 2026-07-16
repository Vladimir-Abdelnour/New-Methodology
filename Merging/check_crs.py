import json
import os
from pathlib import Path

# Check Retail_Service_Territories.geojson
print("="*80)
print("CRS INFORMATION")
print("="*80)

retail_path = Path("inputs/Retail_Service_Territories.geojson")
print(f"\n1. {retail_path.name}")
print("-" * 80)

with open(retail_path, 'r', encoding='utf-8') as f:
    retail_data = json.load(f)
    
crs_retail = retail_data.get('crs')
if crs_retail:
    crs_name = crs_retail.get('properties', {}).get('name', 'Unknown')
    print(f"CRS: {crs_name}")
    
    # CRS84 is equivalent to EPSG:4326 (WGS84 lat/lon)
    if 'CRS84' in crs_name:
        print("Equivalent to: EPSG:4326 (WGS84 - Geographic, longitude/latitude)")
        print("Units: Degrees (longitude/latitude)")
    else:
        print(f"Full CRS definition: {crs_retail}")
else:
    print("No CRS specified (defaults to WGS84/EPSG:4326)")

# Get sample coordinates
if retail_data.get('features'):
    first_feature = retail_data['features'][0]
    if 'geometry' in first_feature and 'coordinates' in first_feature['geometry']:
        coords = first_feature['geometry']['coordinates']
        # Navigate through nested lists to find actual coordinate values
        def find_first_coord(c):
            if isinstance(c, (list, tuple)) and len(c) > 0:
                if isinstance(c[0], (int, float)):
                    return c
                else:
                    return find_first_coord(c[0])
            return None
        
        sample_coord = find_first_coord(coords)
        if sample_coord and len(sample_coord) >= 2:
            print(f"Sample coordinate: [{sample_coord[0]:.6f}, {sample_coord[1]:.6f}]")
            print("Coordinate range: Typical for longitude/latitude (-180 to 180, -90 to 90)")

# Check voronoi files
voronoi_dir = Path("inputs/GeoJSON (distance based)")
print(f"\n2. Files in {voronoi_dir.name}/")
print("-" * 80)

# Check a few sample files
sample_files = ['AK3522_voronoi.geojson', 'KS10000_voronoi.geojson', 'TX1015_voronoi.geojson']
all_same_crs = True
first_crs = None

for sample_file in sample_files:
    file_path = voronoi_dir / sample_file
    if file_path.exists():
        with open(file_path, 'r', encoding='utf-8') as f:
            voronoi_data = json.load(f)
        
        crs_voronoi = voronoi_data.get('crs')
        if crs_voronoi:
            crs_name = crs_voronoi.get('properties', {}).get('name', 'Unknown')
            if first_crs is None:
                first_crs = crs_name
            elif first_crs != crs_name:
                all_same_crs = False
            
            print(f"{sample_file}: {crs_name}")
            
            # EPSG:3857 is Web Mercator
            if '3857' in crs_name:
                print("  Equivalent to: EPSG:3857 (Web Mercator / Pseudo-Mercator)")
                print("  Units: Meters (projected coordinate system)")
            break

# Check if all files have the same CRS
print(f"\nChecking if all voronoi files use the same CRS...")
voronoi_files = list(voronoi_dir.glob("*_voronoi.geojson"))
if voronoi_files:
    sample_file = voronoi_files[0]
    with open(sample_file, 'r', encoding='utf-8') as f:
        sample_data = json.load(f)
    sample_crs = sample_data.get('crs', {}).get('properties', {}).get('name', 'None')
    print(f"Sample file ({sample_file.name}): {sample_crs}")
    
    # Check a few more randomly
    check_files = voronoi_files[1:min(6, len(voronoi_files))]
    for v_file in check_files:
        with open(v_file, 'r', encoding='utf-8') as f:
            v_data = json.load(f)
        v_crs = v_data.get('crs', {}).get('properties', {}).get('name', 'None')
        if v_crs != sample_crs:
            print(f"  {v_file.name}: {v_crs} (DIFFERENT!)")
            all_same_crs = False
            break
    
    if all_same_crs:
        print(f"All {len(voronoi_files)} voronoi files use: {sample_crs}")
    
    # Get sample coordinates from voronoi file
    def find_first_coord(data):
        if 'features' in data and data['features']:
            first_feature = data['features'][0]
            if 'geometry' in first_feature and 'coordinates' in first_feature['geometry']:
                coords = first_feature['geometry']['coordinates']
                def find_coord(x):
                    if isinstance(x, list) and x:
                        if isinstance(x[0], (int, float)):
                            return x[:2]
                        else:
                            return find_coord(x[0])
                    return None
                return find_coord(coords)
        return None
    
    sample_coord = find_first_coord(sample_data)
    if sample_coord:
        print(f"\nSample coordinate from {sample_file.name}: [{sample_coord[0]:.2f}, {sample_coord[1]:.2f}]")
        print("Coordinate range: Typical for Web Mercator (meters, large values like -20000000 to 20000000)")

print("\n" + "="*80)
print("SUMMARY")
print("="*80)
retail_crs_name = retail_data.get('crs', {}).get('properties', {}).get('name', 'None (defaults to WGS84)')
print(f"Retail_Service_Territories.geojson: {retail_crs_name}")

voronoi_crs_name = None
if voronoi_files:
    sample_file = voronoi_files[0]
    with open(sample_file, 'r', encoding='utf-8') as f:
        v_data = json.load(f)
    voronoi_crs_name = v_data.get('crs', {}).get('properties', {}).get('name', 'None')
    print(f"Voronoi files: {voronoi_crs_name}")
    
    if voronoi_crs_name and '3857' in voronoi_crs_name and 'CRS84' in retail_crs_name:
        print("\n*** WARNING: These files use DIFFERENT coordinate reference systems! ***")
        print("   - Retail uses CRS84 (WGS84 lat/lon) - EPSG:4326 equivalent")
        print("   - Voronoi files use EPSG:3857 (Web Mercator)")
        print("   - Transformation may be needed if combining these datasets")
