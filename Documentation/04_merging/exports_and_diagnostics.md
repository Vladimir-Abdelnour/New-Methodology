# Merging — Exports and diagnostics

Utilities that convert analysis outputs to GIS formats or validate intermediate IDs/CRS.

## 05_convert_to_shp.py

Converts core-impact GeoJSONs to shapefiles for ArcGIS.

| | |
|--|--|
| **In** | `outputs/create_final_geojson/geojson_by_scenario/` (or the path documented in the script header / `04_create_final_geojson` outputs) |
| **Out** | `outputs/convert_to_shp/shapefiles_by_scenario/S{sc}/{profile}/…` |
| **CRS** | Reprojects to EPSG:4326 |
| **Notes** | Field names truncated to 10 characters; parallel workers with dynamic RAM measurement |

```bash
python 05_convert_to_shp.py
```

## 06_convert_to_gdb.py

Same GeoJSON sources → **file geodatabase** (`.gdb`) via **ArcPy** (ArcGIS Pro Python).

| | |
|--|--|
| **Out** | `outputs/convert_to_gdb/geodatabases_by_scenario/S{sc}/S{sc}.gdb` |
| **CRS** | EPSG:4326 |
| **Notes** | Keeps longer field names (up to 64 chars); no shapefile precision truncation |

```bash
python 06_convert_to_gdb.py
```

## 05_generate_per_tract_adoption_geojson.py

Joins adoption trajectories to tract boundaries (independent of CUPI / Voronoi load path).

| | |
|--|--|
| **In** | `inputs/adoption_trajectories/adoption_trajectories_S{sc}.csv`, `inputs/tract_boundaries.geojson` |
| **Out** | `outputs/adoption_per_tract/geojson/…` and `…/shapefiles/…` |
| **Scenarios** | S20, S40, S60, S80, S100 |
| **CRS** | EPSG:4326 |

```bash
python 05_generate_per_tract_adoption_geojson.py
```

## 04_compare_voronoi_counts.py

QA helper (also mirrored under Geospatial Assignment): counts Voronoi polygons in GeoJSON folders and compares to expected inventories.

```bash
python 04_compare_voronoi_counts.py
```

## diagnostic_compare_voronoi_ids.py

Checks consistency between Voronoi IDs present in geometry files and IDs expected from generation / territory summaries. Run when mappings or merges report missing IDs.

## check_crs.py

One-off CRS / sample-coordinate inspection for `Retail_Service_Territories.geojson` and sample Voronoi files. Useful after copying inputs from another machine.

## analyze_min_max.py

Scans a directory of CSVs for year-column min/max ranges (sanity check on load or adoption tables before long Merging runs).

```bash
python analyze_min_max.py
```

Adjust the directory / year-column pattern at the top of the script if your layout differs.
