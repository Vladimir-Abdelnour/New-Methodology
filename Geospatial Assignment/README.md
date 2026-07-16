## Workflow Guide (12 GB RAM Environment)

Run the three scripts in this order. Each stage writes its outputs into the `outputs/` tree so downstream steps find what they need.

### 1) Create and activate a virtual environment
- `python -m venv .venv`
- Windows PowerShell: `.\.venv\Scripts\Activate`

### 2) Install dependencies
- `python -m pip install --upgrade pip`
- Core packages: `pip install geopandas pandas numpy`
- Requires GDAL/ogr2ogr for GeoJSON splitting: install the GDAL wheel matching your Python version (or use OSGeo4W/conda if easier).

### 3) Script purposes and run commands
- `00_substation_divider.py`  
  - Inputs: `inputs/cleaned_substations_parallel.geojson`, `inputs/retail_service_territories.geojson`  
  - Outputs: service-territory Voronoi/assignment GeoJSONs to `outputs/GeoJSON`, plus `outputs/substations_by_territory.gpkg` and a timing report.  
  - Run: `python 00_substation_divider.py`

- `01_prepare_centroids.py`  
  - Purpose: split the large census blocks centroids file into per-state GeoJSONs and generate charging/Voronoi aggregations.  
  - Inputs: `inputs/centroids.geojson`, charging profiles under `charging profiles per tract (Full Year)/`, Voronoi polygons from `outputs/GeoJSON`.  
  - Outputs: per-state centroid files in `outputs/temp_centroids`, Voronoi-block intersections (if needed) in `outputs/Voronoi-Block Intersection`, aggregated charging CSVs in `outputs/Voronoi Charging`, combined GeoJSONs in `outputs/GeoJSON`.  
  - Run (full): `python 01_prepare_centroids.py`  
  - Run (limited key years): set `limited_mode=True` in `main` or adjust the important years set inside the script.

- `02_generate_intersections.py`  
  - Purpose: map census block GEOIDs to Voronoi polygons per state.  
  - Inputs: per-state centroid files from `outputs/temp_centroids`, Voronoi polygons from `outputs/GeoJSON`.  
  - Output: per-state block-to-Voronoi CSVs in `outputs/mappings`.  
  - Run all states: `python 02_generate_intersections.py`  
  - Single state: `python 02_generate_intersections.py --state CA`  
  - Overwrite existing CSV: add `--overwrite`.

### 4) Resource notes
- Designed for machines with up to 12 GB RAM. Runs are sequential per state; avoid opening large extra apps while processing. If you hit memory pressure, run one state at a time with the `--state` flag.

### 5) Input/Output expectations
- Ensure all input GeoJSON/CSV files are present under `inputs/` and charging profiles are unzipped under `charging profiles per tract (Full Year)/`.  
- The scripts create required subfolders under `outputs/` automatically. Delete or move old outputs only if you intend to regenerate them.

