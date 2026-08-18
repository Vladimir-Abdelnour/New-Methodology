# Geospatial Assignment — Overview

Build **utility-clipped Voronoi polygons** around substations and map **census block centroids** into those polygons. Outputs feed Merging (`mappings/` and Voronoi GeoJSONs).

Designed for machines with roughly **12 GB RAM**; prefer one state at a time under memory pressure.

## Canonical script order

| # | Script | Purpose |
|---|--------|---------|
| 00 | `00_substation_divider.py` | Spatially assign substations to retail service territories; write per-territory point GeoJSONs |
| 01 | `01_prepare_centroids.py` | Split the national centroids file into per-state GeoJSONs (and related prep under `outputs/`) |
| 02 | `02_generate_voronoi.py` | Build one Voronoi polygon GeoJSON per territory (`*_voronoi.geojson`) with `Voronoi_ID` |
| 03 | `03_generate_intersections.py` | Map block GEOIDs → Voronoi IDs; write `outputs/mappings/{STATE}_mapping.csv` |
| 04 | `04_compare_voronoi_counts.py` | QA: compare expected vs written Voronoi polygon counts |
| 05 | `05_generate_per_tract_adoption_geojson.py` | Optional / stub export of per-tract adoption geometry (see [qa_and_exports.md](qa_and_exports.md)) |

> Older notes sometimes listed `02_generate_intersections.py` as step 2. The **current** filenames are `02_generate_voronoi.py` then `03_generate_intersections.py`.

## Environment

```bash
cd "Geospatial Assignment"
python -m venv .venv
# activate .venv
pip install --upgrade pip
pip install geopandas pandas numpy shapely
# GDAL/ogr may be required depending on how GeoJSONs are split
```

## Run commands

```bash
python 00_substation_divider.py
python 01_prepare_centroids.py
python 02_generate_voronoi.py
python 03_generate_intersections.py              # all states
python 03_generate_intersections.py --state CA   # one state
python 03_generate_intersections.py --overwrite
python 04_compare_voronoi_counts.py              # QA
```

## Key I/O

**Inputs** (see [inputs.md](inputs.md)):

- `inputs/cleaned_substations_parallel.geojson`
- `inputs/Retail_Service_Territories.geojson` (filename may appear as `retail_service_territories.geojson` in scripts)
- `inputs/centroids.geojson` (~5 GB block centroids)

**Primary outputs:**

- `outputs/GeoJSON/<STATE><territory_id>.geojson` — substations per territory  
- `outputs/voronoi_polygons/<STATE><territory_id>_voronoi.geojson`  
- `outputs/temp_centroids/<FIPS>.geojson`  
- `outputs/mappings/{STATE}_mapping.csv` — block GEOID ↔ Voronoi_ID (+ SERVICE, STATE)

CRS for processing: **EPSG:3857**.

## Downstream

Copy mappings (and cleaned Voronoi polygons if required) into `Merging/inputs/` — see [../04_merging/inputs.md](../04_merging/inputs.md).
